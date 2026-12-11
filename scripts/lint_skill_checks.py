#!/usr/bin/env python3
"""Validate active HSK graph, preprocessing governance, semantic governance, result contracts, code quality and generated files."""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_VERSION = str((yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8-sig")) or {})["skill_version"])
REQUIRED = [
    "SKILL.md", "README.md", "REPOSITORY_INDEX.md", "SKILL_CHANGE_GOVERNANCE.md", "CHANGELOG.md",
    "PROJECT_INSTRUCTIONS.md", "RUNTIME_ROUTER.md", "SKILL_FILE_INDEX.md", "TEMPLATE_INDEX.md",
    "core/bootstrap.yaml", "core/hsk_core_policy.md", "core/task_taxonomy.yaml",
    "core/workflow_router.yaml", "core/module_manifest.yaml", "core/output_contract.yaml",
    "core/global_preprocessing_contract.yaml", "core/workbook_schema.yaml",
    "core/project_state.schema.yaml", "core/compile_profiles.yaml", "core/runtime_assurance_contract.yaml",
    "core/model_approval_contract.yaml", "core/user_execution_contract.yaml", "core/code_quality_contract.yaml",
    "core/numerical_verification_contract.yaml", "core/writing_reasoning_contract.yaml",
    "core/writing_runtime_contract.yaml", "modules/05_writing/paper_writing_protocol.md",
    "modules/01_problem_audit.md", "modules/02_model_design.md", "modules/03_data_preprocessing.md",
    "modules/03_solve_validate.md", "modules/03_result_analysis.md", "modules/04_figure_evidence.md",
    "modules/05_latex_compile_quality.md", "modules/05_writing/docx.md", "modules/05_writing/latex.md",
    "modules/05_writing/ai_cleanup.md", "modules/06_review_delivery.md",
    "modules/06_review/content_review.md", "modules/06_review/final_delivery.md",
    "packs/task/classifier.md", "packs/task/advanced_method_gate.md",
    "packs/artifact/proposition_proof.md", "packs/artifact/algorithm_flow.md", "templates/model/model_paper_framework.md",
    "templates/review/final_review_matrix.yaml",
    "templates/code/hsk_pipeline/result_io.py", "templates/code/hsk_pipeline/workbook_validation.py",
    "templates/code/hsk_pipeline/main_pipeline.py", "templates/matlab/q1_plot.m",
    "templates/figure/mechanism_drawio_spec.yaml", "templates/figure/mechanism_drawio_patterns.md",
    "templates/matlab/data_process.m", "templates/latex/cumcm/hsk/hsk_main.tex",
    "scripts/instantiate_latex_project.py", "templates/writing/caption_explanation.md",
    "scripts/resolve_runtime.py", "scripts/runtime_assurance.py", "scripts/workflow_plan.py", "scripts/project_solver_backend.py", "scripts/validate_semantic_governance.py", "scripts/validate_model_approval.py", "scripts/sync_project.py",
    "scripts/validate_code_delivery.py", "scripts/validate_user_execution.py", "scripts/validate_numerical_evidence.py", "scripts/audit_latex_project.py",
    "scripts/audit_paper_prose.py", "scripts/audit_v8_writing_surface.py", "scripts/validate_template_manifest.py", "scripts/latex_delivery.py",
    "scripts/generate_mechanism_drawio.py", "scripts/validate_drawio_figure.py",
    "scripts/validate_model_paper_framework.py", "scripts/validate_project_state.py",
    "scripts/score_submission.py", ".github/pull_request_template.md",
    ".github/workflows/ci.yml", ".github/workflows/refresh-generated.yml",
    "LICENSE", "THIRD_PARTY_NOTICES.md",
]
ACTIVE_DIRS = ["core", "modules", "packs", "templates", "scripts", "config", "knowledge", "state", "assets", "agents", "skills", ".codex-plugin", ".github"]
TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".json", ".py", ".m", ".tex", ".bib"}
REPO_PATH_PREFIXES = ("core/", "modules/", "packs/", "templates/", "scripts/", "config/", "knowledge/", "state/", "assets/", "agents/", "skills/", ".github/", ".codex-plugin/")
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
VERSION_DOCS = ["SKILL.md", "README.md", "CHANGELOG.md", "core/hsk_core_policy.md"]
VERSION_CONTRACTS = [
    "core/bootstrap.yaml", "core/workflow_router.yaml", "core/module_manifest.yaml",
    "core/output_contract.yaml", "core/writing_runtime_contract.yaml", "config/prose_audit_patterns.yaml",
]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="strict")


def load_structured(path: Path) -> Any:
    return json.loads(read_text(path)) if path.suffix == ".json" else yaml.safe_load(read_text(path))


def markdown_frontmatter(text: str) -> dict | None:
    match = re.match(r"\A---\n(.*?)\n---(?:\n|$)", text, flags=re.DOTALL)
    try:
        data = yaml.safe_load(match.group(1)) if match else None
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def review_source_text() -> str:
    """Inspect the declared canonical review closure, not compatibility stubs."""
    manifest = load_structured(ROOT / "core/module_manifest.yaml") or {}
    sources = manifest.get("modules", {}).get("review_delivery", {}).get("reading_sources")
    if not isinstance(sources, dict):
        raise ValueError("review reading_sources declaration is missing")
    stages = sources.get("stages") or {}
    if (stages.get("draft_semantic_review") != ["entry", "content"]
            or stages.get("final_review_and_delivery") != ["entry", "content", "final"]):
        raise ValueError("review stages must preserve their canonical source closure")
    paths = [sources.get(role) for role in ("entry", "content", "final")]
    if any(not isinstance(path, str) for path in paths) or len(set(paths)) != 3:
        raise ValueError("review canonical source paths must be three unique files")
    texts = []
    for relative in paths:
        path = (ROOT / relative).resolve()
        if Path(relative).is_absolute() or not path.is_relative_to(ROOT.resolve()):
            raise ValueError("review canonical source escapes repository")
        texts.append(read_text(path))
    return "\n".join(texts)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def active_files() -> Iterable[Path]:
    for top in ACTIVE_DIRS:
        base = ROOT / top
        if base.exists():
            yield from (path for path in base.rglob("*") if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES)


def authored_markdown() -> Iterable[Path]:
    # Each generated volume preserves relative links verbatim. Check those
    # links at the original authoring path; the generator checks the copies.
    for path in active_files():
        if path.suffix.lower() != ".md":
            continue
        if path.parent == ROOT / "core/full_reading/volumes" and re.fullmatch(r"[0-9]{3}\.md", path.name):
            continue
        yield path


def check_required(errors: list[str]) -> None:
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            errors.append(f"missing required: {relative}")


def _check_repo_reference(errors: list[str], value: object, origin: str, *, base: Path | None = None) -> None:
    if not isinstance(value, str):
        return
    token = value.strip().strip("`<>")
    if not token or token.startswith(("http://", "https://", "mailto:", "#", "plugin://")):
        return
    token = token.split("#", 1)[0].strip()
    if not token or any(marker in token for marker in ("{", "}", "<", ">", "*")):
        return
    candidate = (base / token).resolve() if base is not None and not token.startswith(REPO_PATH_PREFIXES) else (ROOT / token)
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        return
    if not candidate.exists():
        errors.append(f"repository reference missing: {origin} -> {token}")


def check_skill_entrypoint_parity(errors: list[str]) -> None:
    """Keep repository and packaged Skill entrypoints on one runtime authority chain."""
    root_skill_path = ROOT / "SKILL.md"
    packaged_skill_path = ROOT / "skills/mathmodel-skill/SKILL.md"
    plugin_path = ROOT / ".codex-plugin/plugin.json"
    bootstrap = load_structured(ROOT / "core/bootstrap.yaml") or {}
    current = str(bootstrap.get("skill_version", ""))
    start = "<!-- HSK_RUNTIME_ENTRY_CONTRACT_START -->"
    end = "<!-- HSK_RUNTIME_ENTRY_CONTRACT_END -->"

    def frontmatter_version(text: str, origin: str) -> str | None:
        data = markdown_frontmatter(text)
        if data is None:
            errors.append(f"skill entrypoint frontmatter invalid: {origin}")
            return None
        description = data.get("description")
        if (not isinstance(description, str) or not description.strip()
                or len(description.strip()) > 1024 or re.search(r"[<>]|\[TODO:", description)):
            errors.append(f"skill entrypoint description invalid or missing: {origin}")
        metadata = data.get("metadata", {})
        version = metadata.get("version", data.get("version")) if isinstance(metadata, dict) else data.get("version")
        if version is None:
            errors.append(f"skill entrypoint version missing: {origin}")
            return None
        return str(version)

    def contract_block(text: str, origin: str) -> str | None:
        if text.count(start) != 1 or text.count(end) != 1:
            errors.append(f"skill entrypoint runtime contract markers invalid: {origin}")
            return None
        return text.split(start, 1)[1].split(end, 1)[0].strip()

    texts = {
        "SKILL.md": read_text(root_skill_path),
        "skills/mathmodel-skill/SKILL.md": read_text(packaged_skill_path),
    }
    blocks: dict[str, str | None] = {}
    startup = bootstrap.get("startup_contract", {}) or {}
    runtime_resolver = str(startup.get("resolver", "")).strip()
    if not runtime_resolver:
        errors.append("bootstrap startup_contract.resolver is required")
    required_tokens = (
        "core/bootstrap.yaml#startup_contract", "core/workflow_router.yaml", "core/hsk_core_policy.md",
        runtime_resolver, "PROJECT_INSTRUCTIONS.md#web-app-start", "模型论文框架.md", "pre_delivery_gates",
    )
    for origin, text_value in texts.items():
        version = frontmatter_version(text_value, origin)
        if version is not None and version != current:
            errors.append(f"skill entrypoint version mismatch: {origin} -> {version}, bootstrap -> {current}")
        block = contract_block(text_value, origin)
        blocks[origin] = block
        if block is None:
            continue
        for token in required_tokens:
            if token not in block:
                errors.append(f"skill entrypoint authority token missing: {origin} -> {token}")

    root_block = blocks.get("SKILL.md")
    packaged_block = blocks.get("skills/mathmodel-skill/SKILL.md")
    if root_block is not None and packaged_block is not None and root_block != packaged_block:
        errors.append("root and packaged SKILL runtime-entry contracts drifted")
    if texts["SKILL.md"] != texts["skills/mathmodel-skill/SKILL.md"]:
        errors.append("root and packaged SKILL files drifted")

    plugin = load_structured(plugin_path) or {}
    if plugin.get("version") != current:
        errors.append(f"plugin/bootstrap version mismatch: plugin -> {plugin.get('version')}, bootstrap -> {current}")
    if plugin.get("skills") != "./skills/":
        errors.append("plugin skill discovery path must remain ./skills/")

    profiles = startup.get("profiles") or {}
    events = startup.get("events")
    if not isinstance(profiles, dict) or not isinstance(events, dict) or not events:
        errors.append("bootstrap startup profiles and events must be mappings")
        return
    if any(not isinstance(name, str) or name not in profiles for name in events.values()):
        errors.append("bootstrap startup event must resolve to a declared profile")

    web_entry = read_text(ROOT / "PROJECT_INSTRUCTIONS.md")
    index = startup.get("volume_index")
    if not isinstance(index, str) or not index or index not in web_entry:
        errors.append("web/App instructions must reference the formal volume index")
    if "PROJECT_INSTRUCTIONS.md#web-app-start" not in MARKDOWN_LINK_RE.findall(read_text(ROOT / "README.md")):
        errors.append("README must link directly to PROJECT_INSTRUCTIONS.md#web-app-start")


def check_repository_references(errors: list[str]) -> None:
    bootstrap = load_structured(ROOT / "core/bootstrap.yaml") or {}
    for key, value in (bootstrap.get("authoritative_sources") or {}).items():
        _check_repo_reference(errors, value, f"bootstrap.authoritative_sources.{key}")
    for key, command in (bootstrap.get("entrypoints") or {}).items():
        if isinstance(command, str):
            parts = command.split()
            if len(parts) >= 2 and parts[0].lower().startswith("python"):
                _check_repo_reference(errors, parts[1], f"bootstrap.entrypoints.{key}")
    maintenance = bootstrap.get("repository_maintenance") or {}
    _check_repo_reference(errors, maintenance.get("governance"), "bootstrap.repository_maintenance.governance")

    router = load_structured(ROOT / "core/workflow_router.yaml") or {}
    _check_repo_reference(errors, router.get("bootstrap"), "router.bootstrap")
    global_policy = (bootstrap.get("authoritative_sources") or {}).get("global_policy")
    default_policy = (bootstrap.get("startup_contract") or {}).get("default_policy_source")
    if not global_policy or default_policy != global_policy or router.get("default_load") != [global_policy]:
        errors.append("bootstrap and router must load the same registered global policy")
    for index, value in enumerate(router.get("default_load", [])):
        _check_repo_reference(errors, value, f"router.default_load[{index}]")
    for route_name, route in (router.get("routing") or {}).items():
        for field in ("load", "then"):
            for index, value in enumerate(route.get(field, [])):
                _check_repo_reference(errors, value, f"router.{route_name}.{field}[{index}]")
    for segment_name, segment in (router.get("runtime_segments") or {}).items():
        for field in ("required_load", "final_load"):
            for index, value in enumerate(segment.get(field, [])):
                _check_repo_reference(errors, value, f"router.runtime_segments.{segment_name}.{field}[{index}]")

    manifest = load_structured(ROOT / "core/module_manifest.yaml") or {}
    _check_repo_reference(errors, manifest.get("routing_authority"), "manifest.routing_authority")
    for key, value in (manifest.get("contracts") or {}).items():
        _check_repo_reference(errors, value, f"manifest.contracts.{key}")
    for name, spec in (manifest.get("modules") or {}).items():
        _check_repo_reference(errors, spec.get("path"), f"manifest.modules.{name}.path")
    for name, spec in (manifest.get("utility_gates") or {}).items():
        _check_repo_reference(errors, spec.get("path"), f"manifest.utility_gates.{name}.path")

    taxonomy = load_structured(ROOT / "core/task_taxonomy.yaml") or {}
    for objective, spec in (taxonomy.get("objectives") or {}).items():
        pack = spec.get("legacy_pack")
        if pack:
            _check_repo_reference(errors, f"packs/task/{pack}.md", f"taxonomy.objectives.{objective}.legacy_pack")
    for structure, spec in (taxonomy.get("structures") or {}).items():
        pack = spec.get("supplemental_pack")
        if pack:
            _check_repo_reference(errors, f"packs/task/{pack}.md", f"taxonomy.structures.{structure}.supplemental_pack")

    competitions = load_structured(ROOT / "config/competition_profiles.yaml") or {}
    compile_profiles = load_structured(ROOT / "core/compile_profiles.yaml") or {}
    known_compile_profiles = set((compile_profiles.get("profiles") or {}).keys())
    for name, spec in (competitions.get("profiles") or {}).items():
        stable = spec.get("stable") or {}
        _check_repo_reference(errors, stable.get("competition_pack"), f"competition.{name}.competition_pack")
    shared = competitions.get("default_latex_template") or {}
    if shared.get("compile_profile") not in known_compile_profiles:
        errors.append("shared starter compile profile is missing")
    for name, spec in (compile_profiles.get("profiles") or {}).items():
        directory = spec.get("template_directory")
        _check_repo_reference(errors, directory, f"compile_profiles.{name}.template_directory")
        if directory and spec.get("template_main"):
            _check_repo_reference(errors, f"{str(directory).rstrip('/')}/{spec['template_main']}", f"compile_profiles.{name}.template_main")

    root_docs = [
        ROOT / "SKILL.md", ROOT / "README.md", ROOT / "PROJECT_INSTRUCTIONS.md",
        ROOT / "RUNTIME_ROUTER.md", ROOT / "REPOSITORY_INDEX.md", ROOT / "SKILL_CHANGE_GOVERNANCE.md",
    ]
    markdown_files = set(authored_markdown()) | set(root_docs)
    for path in sorted(markdown_files):
        if not path.is_file():
            continue
        for match in MARKDOWN_LINK_RE.finditer(read_text(path)):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#", "plugin://")):
                continue
            target = target.split()[0].strip("<>")
            _check_repo_reference(errors, target, f"markdown:{path.relative_to(ROOT)}", base=path.parent)


def check_resolver_smoke(errors: list[str]) -> None:
    resolver = load_module("lint_planner_smoke", ROOT / "scripts/workflow_plan.py")
    router = load_structured(ROOT / "core/workflow_router.yaml") or {}
    manifest = load_structured(ROOT / "core/module_manifest.yaml") or {}
    available = set(manifest.get("external_artifacts", [])) | set(manifest.get("artifact_catalog", {}))
    for gate in (manifest.get("utility_gates") or {}).values():
        available.update(gate.get("outputs", []))

    def validate_plan(label: str, plan: dict[str, Any]) -> None:
        for field in ("modules", "packs", "templates", "contracts", "load_order"):
            for value in plan.get(field, []):
                if isinstance(value, str) and value.startswith(REPO_PATH_PREFIXES):
                    _check_repo_reference(errors, value, f"resolver:{label}:{field}")
        for gate in plan.get("pre_delivery_gates", []):
            _check_repo_reference(errors, gate.get("path"), f"resolver:{label}:gate:{gate.get('name')}")
        if plan.get("missing_prerequisites"):
            errors.append(f"resolver smoke has missing prerequisites for {label}: {plan['missing_prerequisites']}")

    for route_name in (router.get("routing") or {}):
        decision = "project_level" if route_name == "data_preprocessing" else "not_needed"
        try:
            plan = resolver.build_plan(
                route_name,
                objective="optimization",
                structures=["stochastic"],
                available_artifacts=sorted(available),
                preprocessing_decision=decision,
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"resolver route failed: {route_name}: {exc}")
            continue
        validate_plan(route_name, plan)

    competitions = load_structured(ROOT / "config/competition_profiles.yaml") or {}
    for name in (competitions.get("profiles") or {}):
        try:
            plan = resolver.build_plan(
                "model_selection",
                objective="optimization",
                competition=name,
                available_artifacts=sorted(available),
                preprocessing_decision="not_needed",
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"resolver competition failed: {name}: {exc}")
            continue
        validate_plan(f"competition:{name}", plan)


def check_root_release_note_hygiene(errors: list[str]) -> None:
    stale = sorted(path.name for path in ROOT.glob("CHANGELOG_V*.md") if path.is_file())
    if stale:
        errors.append(
            "versioned root changelogs are forbidden; keep active release history in CHANGELOG.md "
            f"and use Git history/legacy for archival material: {', '.join(stale)}"
        )


def check_versions(errors: list[str]) -> None:
    for relative in VERSION_DOCS:
        if PACKAGE_VERSION not in read_text(ROOT / relative):
            errors.append(f"version marker missing: {relative}")
    for relative in VERSION_CONTRACTS:
        payload = load_structured(ROOT / relative) or {}
        value = payload.get("skill_version", payload.get("version"))
        if str(value) != PACKAGE_VERSION:
            errors.append(f"version mismatch: {relative} -> {value}")
    plugin = load_structured(ROOT / ".codex-plugin/plugin.json") or {}
    if plugin.get("version") != PACKAGE_VERSION:
        errors.append("plugin version mismatch")
    if read_text(ROOT / "core/hsk_core_policy.md").splitlines()[0].strip() != f"# HSK Core Policy v{PACKAGE_VERSION}":
        errors.append("core policy current-version header mismatch")
    packaged = read_text(ROOT / "skills/mathmodel-skill/SKILL.md")
    if f"version: {PACKAGE_VERSION}" not in packaged:
        errors.append("packaged skill version mismatch")
    workbook = load_structured(ROOT / "core/workbook_schema.yaml") or {}
    if workbook.get("schema_version") != "3.0.0":
        errors.append("workbook schema version must be 3.0.0")
    compatibility = str(workbook.get("skill_compatibility", ""))
    if compatibility != ">=6.3.2,<12.0.0":
        errors.append("workbook schema compatibility must cover 6.3.2 through v11")


def check_governance_metadata(errors: list[str], text: str, skill_version: str) -> None:
    metadata = markdown_frontmatter(text)
    if metadata is None:
        errors.append("governance must declare YAML frontmatter")
        return
    release = r"[0-9]+(?:\.[0-9]+){2}"
    if metadata.get("status") != "active" or not re.fullmatch(release, str(metadata.get("governance_version"))):
        errors.append("governance must be active and declare its own release version")
    bounds = re.fullmatch(rf">=({release}),\s*<({release})", str(metadata.get("applies_to_skill")))
    if not bounds or not re.fullmatch(release, skill_version):
        errors.append("governance applicability requires a bounded skill release range and a valid release")
        return
    lower, upper = (tuple(map(int, bound.split("."))) for bound in bounds.groups())
    if not lower <= tuple(map(int, skill_version.split("."))) < upper:
        errors.append(f"governance does not cover Skill {skill_version}")


def check_bootstrap_and_governance(errors: list[str]) -> None:
    data = load_structured(ROOT / "core/bootstrap.yaml") or {}
    for key, path in (data.get("authoritative_sources", {}) or {}).items():
        if not path or not (ROOT / path).is_file():
            errors.append(f"bootstrap authoritative source missing: {key} -> {path}")
    if data.get("authoritative_sources", {}).get("code_quality") != "core/code_quality_contract.yaml":
        errors.append("bootstrap must declare code-quality authority")
    if data.get("authoritative_sources", {}).get("preprocessing") != "core/global_preprocessing_contract.yaml":
        errors.append("bootstrap must declare conditional preprocessing authority")
    if data.get("authoritative_sources", {}).get("numerical_verification") != "core/numerical_verification_contract.yaml":
        errors.append("bootstrap must declare primary numerical-verification authority")
    if data.get("authoritative_sources", {}).get("semantic_governance") != "scripts/validate_semantic_governance.py":
        errors.append("bootstrap must declare semantic-governance authority")
    if data.get("entrypoints", {}).get("semantic_governance") != "python scripts/validate_semantic_governance.py":
        errors.append("bootstrap must expose validate_semantic_governance.py")
    if data.get("entrypoints", {}).get("validate_numerical_evidence") != "python scripts/validate_numerical_evidence.py":
        errors.append("bootstrap must expose validate_numerical_evidence.py")
    if data.get("entrypoints", {}).get("sync") != "python scripts/sync_project.py":
        errors.append("bootstrap must expose sync_project.py")
    if data.get("entrypoints", {}).get("project_solver_backend") != "python scripts/project_solver_backend.py":
        errors.append("bootstrap must expose the sole project_solver_backend.py coordination entrypoint")
    if data.get("entrypoints", {}).get("audit_paper_prose") != "python scripts/audit_paper_prose.py":
        errors.append("bootstrap must expose audit_paper_prose.py")
    maintenance = data.get("repository_maintenance", {})
    expected = {
        "governance": "SKILL_CHANGE_GOVERNANCE.md",
        "mandatory_before_write": True,
        "read_from_ref": "main",
        "branch_required": True,
        "pull_request_required": True,
        "direct_main_write_allowed": False,
    }
    for key, value in expected.items():
        if maintenance.get(key) != value:
            errors.append(f"repository maintenance mismatch: {key}")
    governance = read_text(ROOT / "SKILL_CHANGE_GOVERNANCE.md")
    check_governance_metadata(errors, governance, str(data.get("skill_version", "")))
    for relative, lower in (
        ("core/global_preprocessing_contract.yaml", "7.4.2"),
        ("core/code_quality_contract.yaml", "7.4.2"),
        ("core/numerical_verification_contract.yaml", "7.14.0"),
    ):
        contract = load_structured(ROOT / relative) or {}
        if "skill_version" in contract:
            errors.append(f"subordinate contract must not declare current-release skill_version: {relative}")
        if not contract.get("introduced_in_skill_version"):
            errors.append(f"subordinate contract introduction version missing: {relative}")
        compatibility = str(contract.get("skill_compatibility", ""))
        if compatibility != f">={lower},<12.0.0":
            errors.append(f"subordinate contract compatibility must retain its lower bound and cover v11: {relative}")
    execution = load_structured(ROOT / "core/user_execution_contract.yaml") or {}
    if execution.get("version") != "4.0.0":
        errors.append("A2 execution contract must declare its independent 4.0.0 version")
    if str(execution.get("skill_compatibility")) != ">=10.0.0,<12.0.0":
        errors.append("user execution compatibility must retain its v10 lower bound and cover v11")


def check_taxonomy(errors: list[str]) -> None:
    data = load_structured(ROOT / "core/task_taxonomy.yaml") or {}
    required_objectives = {"explanation", "inference", "prediction", "evaluation", "optimization", "simulation"}
    if required_objectives - set(data.get("objectives", {})):
        errors.append("task taxonomy lacks required objectives")
    required_capabilities = {"requires_out_of_sample_validation", "requires_uncertainty_quantification", "requires_leakage_check", "requires_calibration_check", "requires_identifiability_check"}
    if required_capabilities - set(data.get("capabilities", {})):
        errors.append("task taxonomy lacks required validation capabilities")
    if data.get("classification_contract", {}).get("authoritative_locations", {}).get("capabilities") != "subproblem.capabilities":
        errors.append("taxonomy must declare top-level capabilities as authoritative")
    compatibility = str(data.get("skill_compatibility", ""))
    if compatibility != ">=6.3.1,<12.0.0":
        errors.append("task taxonomy compatibility must retain its lower bound and cover v11")


def check_router(errors: list[str]) -> None:
    router = load_structured(ROOT / "core/workflow_router.yaml") or {}
    routes = router.get("routing", {})
    execution = router.get("execution_contract", {})
    planner = load_module("lint_route_gates", ROOT / "scripts/workflow_plan.py")

    def effective_gates(name: str) -> list[str]:
        try:
            return planner.route_pre_delivery_gates(routes.get(name, {}), router)
        except ValueError as exc:
            errors.append(f"router gates invalid for {name}: {exc}")
            return []

    order = execution.get("workflow_order", [])
    for name in ("data_preprocessing", "solve_validate", "result_analysis", "figure_evidence"):
        if name not in order:
            errors.append(f"workflow order lacks: {name}")
    if all(name in order for name in ("solve_validate", "result_analysis", "figure_evidence")):
        if not order.index("solve_validate") < order.index("result_analysis") < order.index("figure_evidence"):
            errors.append("workflow must place result_analysis between solve and figures")
    if "data_preprocessing" not in execution.get("conditional_modules", []):
        errors.append("data_preprocessing must be declared conditional")
    if execution.get("formal_delivery_gates") != ["semantic_governance", "project_sync"]:
        errors.append("formal delivery must declare semantic_governance then project_sync")
    if execution.get("code_delivery_gates") != ["semantic_governance", "model_approval", "code_delivery"]:
        errors.append("code delivery must declare semantic governance, model approval and code delivery in order")
    if execution.get("task_code_execution_allowed") is not False:
        errors.append("router must forbid assistant task-code execution")
    segments = router.get("runtime_segments", {}) or {}
    for name in ("model_approval_pending", "preprocessing", "primary_execution", "analysis_execution", "full_workflow_resume"):
        if name not in segments:
            errors.append(f"router runtime segment missing: {name}")
    expected_roles = {
        "new_problem_design": {"model_approval"},
        "model_selection": {"model_approval"},
        "advanced_method": {"model_approval"},
        "data_preprocessing": {"model_approval", "preprocessing"},
        "full_solution": {"model_approval", "preprocessing", "primary_execution"},
        "full_workflow": {"model_approval", "preprocessing", "primary_execution", "full_workflow_resume"},
        "code_and_solution": {"model_approval", "preprocessing", "primary_execution"},
        "result_analysis": {"model_approval", "analysis_execution"},
        "validation": {"model_approval", "analysis_execution"},
    }
    for route_name, expected in expected_roles.items():
        if set((routes.get(route_name, {}) or {}).get("boundary_roles", [])) != expected:
            errors.append(f"router boundary roles drifted: {route_name}")
    for segment_name in ("preprocessing", "primary_execution", "analysis_execution"):
        canonical = (segments.get(segment_name, {}) or {}).get("canonical_route")
        if canonical not in routes:
            errors.append(f"runtime segment canonical route missing: {segment_name} -> {canonical}")
    full = routes.get("full_workflow", {})
    loaded = list(full.get("load", [])) + list(full.get("then", []))
    if full.get("pause_for_user_execution") is not True:
        errors.append("full_workflow must pause at the user execution gate")
    if full.get("delivery_scope") != "code" or effective_gates("full_workflow") != ["semantic_governance", "model_approval", "code_delivery"]:
        errors.append("full_workflow initial segment must use semantic and code-delivery gates")
    if "modules/03_solve_validate.md" not in loaded:
        errors.append("full_workflow initial segment must load primary solve code generation")
    if "modules/03_data_preprocessing.md" in loaded:
        errors.append("full_workflow must not unconditionally load project-level preprocessing")
    if (segments.get("preprocessing") or {}).get("preprocessing_decision") != "project_level":
        errors.append("preprocessing segment must declare the project_level decision")
    if any(item in loaded for item in ("modules/03_result_analysis.md", "modules/04_figure_evidence.md", "modules/05_writing/latex.md")):
        errors.append("full_workflow must not cross a user execution gate in its initial segment")
    if "modules/05_writing/docx.md" in loaded:
        errors.append("default full_workflow must not load DOCX")
    analysis_route = routes.get("result_analysis", {})
    if "modules/03_result_analysis.md" not in analysis_route.get("load", []):
        errors.append("result_analysis route must load the dedicated module")
    if "result_analysis_code" not in analysis_route.get("terminal_outputs", []):
        errors.append("result_analysis route must deliver independent result_analysis_code")
    if effective_gates("result_analysis") != ["semantic_governance", "model_approval", "code_delivery"]:
        errors.append("result_analysis must pass semantic governance before code delivery")
    returned = routes.get("returned_workbook_validation", {})
    if returned.get("pre_delivery_gates") != ["semantic_governance", "user_execution_receipt"]:
        errors.append("returned workbook validation must run semantic governance first")
    validation_route = routes.get("validation", {})
    if "modules/03_result_analysis.md" not in validation_route.get("load", []):
        errors.append("validation route must use result-analysis module")
    algorithm_route = routes.get("algorithm_presentation", {})
    algorithm_keywords = algorithm_route.get("infer_keywords", algorithm_route.get("triggers", []))
    if "packs/artifact/algorithm_flow.md" not in algorithm_route.get("load", []):
        errors.append("algorithm_presentation route must load the dedicated algorithm-flow pack")
    if "算法" in algorithm_keywords:
        errors.append("algorithm_presentation inference must use precise paper-algorithm triggers, not plain 算法")
    if not {"算法流程", "伪代码", "论文算法"}.issubset(set(algorithm_keywords)):
        errors.append("algorithm_presentation route lacks precise pseudocode/algorithm-flow triggers")
    for route_name in ("full_workflow", "docx", "latex", "review", "full_submission"):
        if "packs/artifact/algorithm_flow.md" not in (routes.get(route_name, {}) or {}).get("load", []):
            errors.append(f"{route_name} route must make algorithm-flow presentation rules directly available")
    for route_name in ("review", "full_submission"):
        if "core/writing_reasoning_contract.yaml" not in (routes.get(route_name, {}) or {}).get("load", []):
            errors.append(f"{route_name} route must directly load writing-reasoning authority")
    explicit_docx = routes.get("docx", {})
    if explicit_docx.get("delivery_scope") != "docx" or "modules/05_writing/docx.md" not in explicit_docx.get("load", []):
        errors.append("explicit DOCX route must remain available")
    resolver = read_text(ROOT / "scripts/workflow_plan.py")
    for token in ("pre_delivery_gates", "available_after_modules", "available_after_plan", "gate_plan", "runtime_segment", "route_boundary_roles", "apply_preprocessing_boundary", "preprocessing_decision"):
        if token not in resolver:
            errors.append(f"resolver lacks declarative gate-closure token: {token}")
    for forbidden in (
        "PRIMARY_CODE_GATES", "ANALYSIS_CODE_GATES", "SEMANTIC_CODE_GATES", "SEMANTIC_SYNC_GATES",
        "SUBMISSION_GATES", "MODEL_APPROVAL_OUTPUTS", "PREPROCESSING_OUTPUTS", "PRIMARY_CODE_OUTPUTS",
        "ANALYSIS_CODE_OUTPUTS", "FINAL_WORKFLOW_OUTPUTS", "DOWNSTREAM_MODULES", "MODEL_APPROVAL_REQUIRED_INTENTS",
    ):
        if forbidden in resolver:
            errors.append(f"resolver must not embed workflow policy constant: {forbidden}")
    if "ordered HSK execution plan" not in resolver:
        errors.append("resolver must expose the versionless execution-plan docstring")
    if re.search(r"HSK v\d+\.\d+\.\d+ execution plan", resolver):
        errors.append("resolver execution-plan docstring must remain versionless")


def check_manifest(errors: list[str]) -> None:
    manifest = load_structured(ROOT / "core/module_manifest.yaml") or {}
    catalog = set(manifest.get("artifact_catalog", {}))
    external = set(manifest.get("external_artifacts", []))
    known = catalog | external
    if manifest.get("contracts", {}).get("code_quality") != "core/code_quality_contract.yaml":
        errors.append("manifest must register code-quality contract")
    if manifest.get("contracts", {}).get("preprocessing") != "core/global_preprocessing_contract.yaml":
        errors.append("manifest must register preprocessing contract")
    if manifest.get("contracts", {}).get("numerical_verification") != "core/numerical_verification_contract.yaml":
        errors.append("manifest must register primary numerical-verification contract")
    for token in ("problem_contract", "preprocessing_decision", "semantic_closure", "complexity_sanity_check", "semantic_governance_report"):
        if token not in catalog:
            errors.append(f"manifest lacks semantic artifact: {token}")
    modules = manifest.get("modules", {})
    router = load_structured(ROOT / "core/workflow_router.yaml") or {}
    order = (router.get("execution_contract") or {}).get("workflow_order", [])
    rank = {name: index for index, name in enumerate(order)}
    if "workflow_order" in manifest or "workflow_profiles" in manifest:
        errors.append("manifest must not duplicate router workflow order/profile semantics")
    if manifest.get("routing_authority") != "core/workflow_router.yaml":
        errors.append("manifest must reference the current routing authority")
    if "workflow_profile_compatibility" in manifest:
        errors.append("manifest must not retain retired workflow-profile aliases")
    producers: dict[str, list[str]] = {}
    for name, spec in modules.items():
        path = spec.get("path")
        if not path or not (ROOT / path).is_file():
            errors.append(f"module path missing: {name} -> {path}")
        for field in ("inputs", "outputs"):
            unknown = set(spec.get(field, [])) - known
            if unknown:
                errors.append(f"module {name} has uncatalogued {field}: {sorted(unknown)}")
        for output in spec.get("outputs", []):
            producers.setdefault(output, []).append(name)
    for gate_name, gate in (manifest.get("utility_gates") or {}).items():
        for output in gate.get("outputs", []):
            producers.setdefault(output, []).append(f"gate:{gate_name}")
    for name, spec in modules.items():
        for artifact in spec.get("inputs", []):
            if artifact in external:
                continue
            upstream = [
                producer for producer in producers.get(artifact, [])
                if producer.startswith("gate:") or rank.get(producer, 999) < rank.get(name, 999)
            ]
            if not upstream:
                errors.append(f"module input lacks upstream producer: {name}:{artifact}")
    preprocessing = modules.get("data_preprocessing", {})
    if preprocessing.get("conditional") is not True or preprocessing.get("activation") != "preprocessing_decision == project_level":
        errors.append("manifest data_preprocessing must be conditional on project_level")
    if "result_analysis" not in modules:
        errors.append("manifest lacks dedicated result_analysis module")
    else:
        inputs = set(modules["result_analysis"].get("inputs", []))
        outputs = set(modules["result_analysis"].get("outputs", []))
        if not {"accepted_solution_workbook", "result_quality_report", "code_quality_contract"}.issubset(inputs):
            errors.append("result_analysis must depend on accepted primary evidence and code-quality contract")
        if "result_analysis_code" not in outputs:
            errors.append("result_analysis must produce independent result_analysis_code")
    solve_inputs = set(modules.get("solve_validate", {}).get("inputs", []))
    if not {"code_quality_contract", "semantic_closure", "complexity_sanity_check", "preprocessing_decision"}.issubset(solve_inputs):
        errors.append("solve_validate must consume code quality, semantic governance and preprocessing decision outputs")
    if "preprocessing_workbook" in solve_inputs:
        errors.append("solve_validate must not unconditionally require preprocessing_workbook")
    solve_conditional = modules.get("solve_validate", {}).get("conditional_inputs", {}) or {}
    if (solve_conditional.get("preprocessing_workbook") or {}).get("when") != "preprocessing_decision == project_level":
        errors.append("solve_validate must condition preprocessing_workbook on project_level")
    if "problem_contract" not in set(modules.get("model_design", {}).get("inputs", [])):
        errors.append("model_design must require frozen problem_contract")
    if "preprocessing_decision" not in set(modules.get("model_design", {}).get("outputs", [])):
        errors.append("model_design must produce preprocessing_decision")
    if "Algorithm Trace" not in str(manifest.get("artifact_catalog", {}).get("model_paper_framework", "")):
        errors.append("model-paper framework artifact description must expose Algorithm Trace project memory")
    semantic_gate = manifest.get("utility_gates", {}).get("semantic_governance", {})
    if semantic_gate.get("path") != "scripts/validate_semantic_governance.py":
        errors.append("manifest must register semantic governance gate")
    gate = manifest.get("utility_gates", {}).get("project_sync", {})
    if gate.get("stage_requirements_source") != "core/output_contract.yaml#project_sync.stage_requirements":
        errors.append("project_sync must reference output-contract stage requirements")
    code_gate = manifest.get("utility_gates", {}).get("code_delivery", {})
    if "code_quality_contract" not in code_gate.get("inputs", []):
        errors.append("code-delivery gate must consume code-quality contract")
    receipt_gate = manifest.get("utility_gates", {}).get("user_execution_receipt", {})
    if "numerical_verification" not in str(receipt_gate.get("rules", [])):
        errors.append("user-execution receipt must declare numerical-verification recheck delegation")


def current_output_layout_errors(output: Mapping[str, object]) -> list[str]:
    """Check current solver, Figure and conditional workbook roles."""
    errors: list[str] = []
    per_question = output.get("per_question") or {}
    solver_scripts = per_question.get("solver_scripts") or {}
    plot_scripts = per_question.get("plot_scripts") or {}
    expected_solver_scripts = {
        "python": {"primary": "问题{中文序号}求解.py", "result_analysis": "问题{中文序号}结果深化分析.py"},
        "matlab": {"primary": "q{阿拉伯序号}_solver.m", "result_analysis": "q{阿拉伯序号}_analysis.m"},
    }
    if solver_scripts != expected_solver_scripts:
        errors.append("current solver_scripts must declare the Python and MATLAB primary/analysis filenames")
    if plot_scripts != {"python": "q{阿拉伯序号}_plot.py", "matlab": "q{阿拉伯序号}_plot.m"}:
        errors.append("current plot_scripts must declare the Python and MATLAB question Figure filenames")
    solution = (per_question.get("mandatory_workbooks") or {}).get("solution")
    analysis = (per_question.get("conditional_workbooks") or {}).get("result_analysis") or {}
    if analysis.get("when") != "result_analysis_status == passed":
        errors.append("analysis workbook must remain conditional on passed result analysis")
    if isinstance(solver_scripts, Mapping) and isinstance(plot_scripts, Mapping):
        for solver, stages in solver_scripts.items():
            if not isinstance(stages, Mapping):
                continue
            for plotting, filename in plot_scripts.items():
                names = [stages.get("primary"), solution, stages.get("result_analysis"), analysis.get("path"), filename]
                if (any(not isinstance(name, str) or not name for name in names)
                        or len(set(names)) != len(names)):
                    errors.append(f"{solver}/{plotting} numerical and Figure roles must use distinct filenames")
    stage_policy = per_question.get("stage_policy") or {}
    if set(stage_policy) != {"primary", "result_analysis", "not_required", "no_backwrite", "raw_shared_data_read"}:
        errors.append("stage_policy must retain primary, conditional analysis and data-source rules")
    retired = {"python_scripts", "matlab_script", "base_default_files", "analysis_required_additional_files",
               "two_python_stage_policy", "legacy_compatibility", "single_python_update_policy"}
    if retired.intersection(per_question):
        errors.append("per-question output must use current solver, Figure and stage authorities")

    preprocessing = output.get("global_preprocessing") or {}
    if preprocessing.get("plot_scripts") != {"python": "data_process.py", "matlab": "data_process.m"}:
        errors.append("global_preprocessing.plot_scripts must declare both selected Figure filenames")
    if {"matlab_script", "python_plot_script", "exact_default_files"}.intersection(preprocessing):
        errors.append("global preprocessing must use selected plot_scripts without a fixed backend file list")
    if {"python_scripts", "matlab_scripts", "preprocessing_matlab_script"}.intersection(output.get("filenames") or {}):
        errors.append("filename guidance must delegate to current solver and Figure mappings")

    sync = output.get("project_sync") or {}
    plotting = sync.get("plotting_backend_contract") or {}
    if plotting.get("stage_roles") != {
        "figure_scripts": {"python": "plot_scripts", "matlab": "matlab_scripts"},
        "preprocessing_plot_script": {"python": "preprocessing_python_plot_script", "matlab": "preprocessing_matlab_script"},
    }:
        errors.append("Figure stage_roles must map neutral roles to both current backends")
    if plotting.get("project_level_only_outputs") != ["preprocessing_plot_script", "preprocessing_figures"]:
        errors.append("preprocessing Figure outputs must remain conditional on project_level")
    if {"legacy_stage_names", "python_stage_names"}.intersection(plotting):
        errors.append("Figure roles must use stage_roles without legacy backend projections")
    figures = (sync.get("stage_requirements") or {}).get("figures") or []
    if "figure_scripts" not in figures or {"plot_scripts", "matlab_scripts"}.intersection(figures):
        errors.append("Figure stage requirements must resolve scripts through the selected backend")
    conditional = (sync.get("conditional_stage_requirements") or {}).get("preprocessing_decision_project_level") or {}
    for scope in ("figures", "docx", "latex", "submission"):
        if conditional.get(scope) != ["preprocessing_workbook", "preprocessing_plot_script"]:
            errors.append(f"{scope} must resolve the conditional preprocessing Figure role")
    return errors


def check_contracts(errors: list[str]) -> None:
    output = load_structured(ROOT / "core/output_contract.yaml") or {}
    quality = load_structured(ROOT / "core/code_quality_contract.yaml") or {}
    user_execution = load_structured(ROOT / "core/user_execution_contract.yaml") or {}
    preprocessing = load_structured(ROOT / "core/global_preprocessing_contract.yaml") or {}
    numerical = load_structured(ROOT / "core/numerical_verification_contract.yaml") or {}
    decision_values = ((preprocessing.get("decision_gate") or {}).get("decision_values") or [])
    if decision_values != ["not_needed", "question_local", "project_level"]:
        errors.append("preprocessing contract must expose the three-state decision")
    insufficient = (preprocessing.get("activation") or {}).get("never_sufficient_alone", []) or []
    if not any("共享同一原始数据源" in str(item) for item in insufficient):
        errors.append("shared raw data must be explicitly insufficient to require project-level preprocessing")
    audit_dimensions = ((preprocessing.get("judgment_framework") or {}).get("audit_dimensions") or {})
    required_audits = {
        "completeness", "consistency", "validity", "identity_and_duplicates",
        "sampling_and_coverage", "measurement_quality", "model_readiness",
        "temporal_causality_and_leakage", "target_and_label_integrity",
    }
    if required_audits - set(audit_dimensions):
        errors.append("generic preprocessing judgment lacks required cross-competition audit dimensions")
    missing_policy = preprocessing.get("missing_data_policy") or {}
    if "有缺失就插值" not in str(missing_policy.get("principle", "")):
        errors.append("missing-data policy must explicitly reject missing=>interpolation defaults")
    prediction_boundary = preprocessing.get("prediction_boundary") or {}
    if "核心建模" not in str(prediction_boundary.get("principle", "")):
        errors.append("prediction boundary must separate predictive imputation from task prediction")
    if not any("赛题直接要求预测未来值" in str(item) for item in prediction_boundary.get("not_preprocessing_when", [])):
        errors.append("task-requested forecasting must be explicitly excluded from preprocessing")
    paper = preprocessing.get("paper_evidence_contract") or {}
    paper_text = "\n".join(str(item) for item in paper.get("required_paper_elements", []))
    for token in ("数学公式", "参数", "合理性验证", "预处理图"):
        if token not in paper_text:
            errors.append(f"preprocessing paper evidence contract lacks: {token}")
    if "不得编造数学证明" not in str(paper.get("formal_proof_boundary", "")):
        errors.append("preprocessing paper evidence must reject fabricated formal proofs")
    figure_contract = preprocessing.get("preprocessing_figure_contract") or {}
    if figure_contract.get("plot_scripts_authority") != "core/output_contract.yaml#global_preprocessing.plot_scripts":
        errors.append("preprocessing Figure scripts must delegate to Output Authority")
    if {"project_level_script", "project_level_python_plot_script"}.intersection(figure_contract):
        errors.append("preprocessing Figure contract must not duplicate backend filenames")
    if figure_contract.get("export_stem") != "data_process":
        errors.append("preprocessing figure export stem must be data_process")
    directory = preprocessing.get("project_directory") or {}
    if directory.get("selected_files_authority") != "core/output_contract.yaml#global_preprocessing":
        errors.append("preprocessing directory must delegate selected files to Output Authority")
    if "exact_default_files" in directory:
        errors.append("preprocessing directory must not restore a fixed backend file list")
    downstream = preprocessing.get("downstream_contract") or {}
    if (downstream.get("plot_scripts") != "core/output_contract.yaml#per_question.plot_scripts"
            or downstream.get("preprocessing_plot_scripts") != "core/output_contract.yaml#global_preprocessing.plot_scripts"
            or "matlab_scripts" in downstream):
        errors.append("downstream Figure paths must delegate to current Output Authority mappings")
    pre_sheets = set(((preprocessing.get("workbook") or {}).get("common_required_sheets") or {}))
    if not {"预处理方法证据", "处理前后对比", "绘图数据索引"}.issubset(pre_sheets):
        errors.append("preprocessing workbook lacks paper/figure evidence sheets")
    data_process = read_text(ROOT / "templates/matlab/data_process.m")
    for token in ("数据预处理结果.xlsx", "处理前", "处理后"):
        if token not in data_process:
            errors.append(f"data_process MATLAB template lacks: {token}")
    if "exportgraphics(" in data_process:
        errors.append("data_process MATLAB template must not auto-export")
    sync_runtime = read_text(ROOT / "scripts/sync_project.py")
    for token in (
        "MATLAB_PREPROCESSING_FORBIDDEN_FUNCTIONS", "interp2", "normalize", "detrend",
        "filter", "movmean", "movmedian", "predict",
    ):
        if token not in sync_runtime:
            errors.append(f"sync_project preprocessing MATLAB runtime gate lacks: {token}")
    line_policy = quality.get("line_count", {})
    if (line_policy.get("target_max"), line_policy.get("hard_max"), line_policy.get("exemption_max")) != (500, 700, 900):
        errors.append("code-quality line thresholds must be 500/700/900")
    if quality.get("function_size", {}).get("hard_max") != 120:
        errors.append("code-quality function hard limit must be 120")
    if quality.get("parameter_count", {}).get("hard_max") != 12:
        errors.append("code-quality parameter hard limit must be 12")
    scopes = quality.get("scope", [])
    if not isinstance(scopes, list) or "问题X求解/问题X结果深化分析.py" not in scopes:
        errors.append("code-quality contract must cover independent analysis script")
    if "数据预处理/数据预处理.py" not in scopes:
        errors.append("code-quality contract must cover conditional preprocessing script")
    if output.get("code_quality_contract") != "core/code_quality_contract.yaml":
        errors.append("output contract must reference code-quality contract")
    if output.get("preprocessing_contract") != "core/global_preprocessing_contract.yaml":
        errors.append("output contract must reference preprocessing contract")
    if output.get("numerical_verification_contract") != "core/numerical_verification_contract.yaml":
        errors.append("output contract must reference numerical-verification contract")
    if output.get("writing_reasoning_contract") != "core/writing_reasoning_contract.yaml":
        errors.append("output contract must reference writing-reasoning contract")
    semantic = output.get("semantic_governance", {})
    if semantic.get("authority") != "scripts/validate_semantic_governance.py":
        errors.append("output contract must delegate semantic governance to its authority")
    if semantic.get("dependency_kind_authority") != "core/project_state.schema.yaml#/$defs/dependency_kind":
        errors.append("output contract must point dependency kinds to project-state schema")
    execution = output.get("execution_policy", {})
    expected_execution_authorities = {
        "user_execution_authority": "core/user_execution_contract.yaml",
        "preprocessing_authority": "core/global_preprocessing_contract.yaml",
        "model_approval_authority": "core/model_approval_contract.yaml",
        "semantic_governance_authority": "scripts/validate_semantic_governance.py",
        "code_quality_authority": "core/code_quality_contract.yaml",
        "numerical_verification_authority": "core/numerical_verification_contract.yaml",
    }
    for key, expected in expected_execution_authorities.items():
        if execution.get(key) != expected:
            errors.append(f"execution policy authority mismatch: {key}")

    primary_rule = str((numerical.get("authority_boundary") or {}).get("primary_rule", ""))
    for token in ("alternative algorithms", "result analysis after the primary workbook is accepted"):
        if token not in primary_rule:
            errors.append(f"numerical verification authority lacks primary/result-analysis boundary token: {token}")
    forbidden_primary = set((numerical.get("scope") or {}).get("forbidden_as_primary_quality", []))
    for token in ("parameter_sensitivity", "scenario_stress_testing", "alternative_algorithm_comparison", "heterogeneity_analysis"):
        if token not in forbidden_primary:
            errors.append(f"numerical verification authority must keep post-acceptance work out of primary: {token}")

    policy = output.get("writing_policy", {})
    expected_pointers = {
        "reasoning_contract": "core/writing_reasoning_contract.yaml",
        "template_authority": "templates/latex/cumcm/hsk/template_manifest.yaml",
        "expression_authority": "modules/05_writing/paper_writing_protocol.md",
        "latex_adapter": "modules/05_writing/latex.md",
        "compact_runtime_contract": "core/writing_runtime_contract.yaml",
        "rule_governance": "core/writing_reasoning_contract.yaml#rule_governance",
        "terminology_contract": "core/writing_reasoning_contract.yaml#terminology_governance",
        "numeric_style_contract": "core/writing_reasoning_contract.yaml#numeric_style_contract",
        "title_claim_contract": "core/writing_reasoning_contract.yaml#title_claim_gate",
        "analysis_evidence_disposition_contract": "core/writing_reasoning_contract.yaml#analysis_evidence_disposition",
        "paragraph_necessity_contract": "core/writing_reasoning_contract.yaml#paragraph_necessity",
        "paper_fragment_stale_contract": "core/writing_reasoning_contract.yaml#paper_fragment_stale_governance",
        "citation_evidence_contract": "core/writing_reasoning_contract.yaml#citation_evidence",
        "proposition_governance": "core/writing_reasoning_contract.yaml#proposition_governance",
        "algorithm_presentation_contract": "core/writing_reasoning_contract.yaml#algorithm_presentation",
        "core_model_summary_contract": "core/writing_reasoning_contract.yaml#adaptive_core_model_summary",
        "core_model_summary_rendering_authority": "templates/latex/cumcm/hsk/template_manifest.yaml#core_model_summary_rendering",
        "per_question_writing_preflight_contract": "core/writing_runtime_contract.yaml#per_question_writing_capability_preflight",
        "prose_audit_script": "scripts/audit_paper_prose.py",
    }
    for key, expected in expected_pointers.items():
        if policy.get(key) != expected:
            errors.append(f"writing policy authority mismatch: {key} -> {policy.get(key)!r}")
    if policy.get("default_mode") != "latex_first":
        errors.append("default writing mode must be latex_first")
    if policy.get("docx_mode") != "explicit_only_independent" or policy.get("docx_is_latex_prerequisite") is not False:
        errors.append("DOCX must remain explicit-only and not be a LaTeX prerequisite")
    if policy.get("prose_audit_strict_blocks_on") != ["blocking", "review_required"]:
        errors.append("prose audit strict mode must block deterministic Hard failures and unresolved Default review")
    if "Authority" not in str(policy.get("consumer_rule", "")):
        errors.append("writing policy must declare Authority/consumer single-source boundary")

    proposition = output.get("proposition_contract", {})
    if proposition.get("authority") != "core/writing_reasoning_contract.yaml#proposition_governance":
        errors.append("proposition contract must delegate governance to writing reasoning authority")
    if proposition.get("default_budget") != [0, 4]:
        errors.append("proposition body limit must retain the 0--4 range")
    if proposition.get("automatic_rejection_over_budget") is not True or proposition.get("count_scope") != "full_paper_body":
        errors.append("proposition contract must reject more than four full-paper body propositions")
    if proposition.get("over_budget_action") != "revise_body_plan_required":
        errors.append("proposition over-limit plans must be revised, not justified")
    if proposition.get("display_numbering") != "arabic_section_dot_arabic_proposition":
        errors.append("proposition contract must use Arabic section.proposition numbering")
    algorithm = output.get("algorithm_presentation_contract", {})
    if algorithm.get("authority") != "core/writing_reasoning_contract.yaml#algorithm_presentation":
        errors.append("algorithm presentation must delegate governance to writing reasoning authority")
    if algorithm.get("modes") != ["not_needed", "stepwise", "pseudocode"]:
        errors.append("algorithm presentation must expose adaptive not_needed/stepwise/pseudocode modes")
    if algorithm.get("detail_pack") != "packs/artifact/algorithm_flow.md":
        errors.append("algorithm presentation must use the on-demand algorithm-flow pack")
    if algorithm.get("no_new_project_state_field_required") is not True:
        errors.append("v7.8 algorithm presentation must not add a mandatory project-state field")

    result_policy = output.get("result_policy", {})
    if result_policy.get("primary_quality_gate_required") is not True:
        errors.append("primary result quality gate must be required")
    if result_policy.get("primary_numerical_validity_authority") != "core/numerical_verification_contract.yaml":
        errors.append("result policy must delegate primary numerical validity to numerical-verification authority")
    if result_policy.get("primary_numerical_recheck_required_for_v714_trace") is not True:
        errors.append("v7.14 result policy must require independent numerical recheck for strict trace")
    if result_policy.get("fixed_perturbation_forbidden") is not True:
        errors.append("fixed perturbation must be forbidden")
    if result_policy.get("result_analysis_dispositions") != ["support", "modify", "reject"]:
        errors.append("result-analysis paper evidence must expose support/modify/reject")
    if result_policy.get("result_analysis_disposition_authority") != "core/writing_reasoning_contract.yaml#analysis_evidence_disposition":
        errors.append("result-analysis dispositions must delegate to writing-reasoning authority")
    errors.extend(current_output_layout_errors(output))
    delivery = user_execution.get("code_delivery") or {}
    if delivery.get("stage_scripts_authority") != "core/output_contract.yaml#per_question.solver_scripts":
        errors.append("current stage scripts must delegate to the two-language solver_scripts authority")
    if (delivery.get("preprocessing_authority") != "core/output_contract.yaml#global_preprocessing"
            or delivery.get("preprocessing_plot_scripts_authority") != "core/output_contract.yaml#global_preprocessing.plot_scripts"):
        errors.append("user execution preprocessing paths must delegate to Output Authority")
    if {"stage_scripts", "preprocessing_script", "preprocessing_matlab_script_after_workbook_acceptance"}.intersection(delivery):
        errors.append("user execution must not duplicate backend filename projections")
    filename_authorities = user_execution.get("filenames") or {}
    if (filename_authorities.get("global_preprocessing_authority") != "core/output_contract.yaml#global_preprocessing"
            or filename_authorities.get("per_question_authority") != "core/output_contract.yaml#per_question"):
        errors.append("user execution filenames must delegate to current Output Authority layouts")
    if delivery.get("semantic_governance_required") is not True:
        errors.append("user execution code delivery must require semantic governance")
    if (delivery.get("run_receipt_protocol") or {}).get("supported_versions") != ["2.0.0"]:
        errors.append("numerical delivery requires the current receipt format")
    forbidden = set(delivery.get("standalone_files_forbidden_by_default") or [])
    if "问题X结果深化分析.py" in forbidden:
        errors.append("analysis script must not be forbidden")
    acceptance_rules = "\n".join((user_execution.get("returned_workbook") or {}).get("acceptance_rules", []))
    for token in ("实际路径", "标准文件名", "problem_name", "stage", "current_receipt"):
        if token not in acceptance_rules:
            errors.append(f"returned-workbook contract lacks identity/protocol binding token: {token}")
    sync = output.get("project_sync", {})
    expected_scopes = {"design", "mechanism", "code", "results", "figures", "docx", "latex", "submission"}
    requirements = sync.get("stage_requirements", {}) or {}
    if set(requirements) != expected_scopes or any(not isinstance(value, list) or not value for value in requirements.values()):
        errors.append("output contract must define every exact delivery scope")
    result_requirements = requirements.get("results", [])
    if "result_analysis_code" in result_requirements:
        errors.append("results base scope must not unconditionally require result-analysis code")
    if "result_analysis_report" not in result_requirements:
        errors.append("results scope must retain auditable result-analysis gate/report state")
    formal = sync.get("formal_state_requirements", {}) or {}
    if formal.get("result_analysis_status") != ["passed", "not_required"]:
        errors.append("formal delivery must accept only passed or reasoned not_required result-analysis status")
    if "preprocessing_workbook" in result_requirements:
        errors.append("base results scope must not unconditionally require preprocessing_workbook")
    conditional = (sync.get("conditional_stage_requirements") or {}).get("preprocessing_decision_project_level", {})
    if "preprocessing_workbook" not in conditional.get("results", []):
        errors.append("project_level results scope must conditionally require preprocessing_workbook")
    if sync.get("stage_requirements_semantics") != "exact_scope":
        errors.append("project_sync must preserve the existing exact_scope stage requirements interface")
    if sync.get("conditional_stage_requirements_semantics") != "additive_when_condition_true_without_changing_base_exact_scope":
        errors.append("project_sync must define additive conditional preprocessing semantics separately")
    expected_layers = {
        "raw_data", "preprocessing_decision", "preprocessing_code", "preprocessing_workbook",
        "preprocessing_matlab_script", "preprocessing_python_plot_script", "primary_code", "analysis_code", "solution_workbook", "result_analysis_workbook", "matlab_script", "plot_script", "figure_bundle", "framework",
    }
    if set(sync.get("artifact_hash_layers", [])) != expected_layers:
        errors.append("project_sync artifact hash layers are incomplete")
    sync_text = read_text(ROOT / "scripts/sync_project.py")
    for token in ("stage_requirements(", "contract_preflight_issues", "_code_hash_mismatches", "analysis_code_sha256", "result_analysis_code", "active_data_hash", "preprocessing_decision", "mark_paper_fragments_stale"):
        if token not in sync_text:
            errors.append(f"sync_project lacks conditional/two-stage/paper-fragment gate token: {token}")
    workbook = load_structured(ROOT / "core/workbook_schema.yaml") or {}
    runtime = workbook.get("runtime_enforcement", {}) or {}
    if "artifact_checker" in runtime:
        errors.append("workbook schema still references removed artifact_checker")
    for key in ("code_delivery_checker", "returned_workbook_checker", "numerical_evidence_checker", "numerical_evidence_authority", "project_sync", "shared_validator"):
        value = runtime.get(key)
        if not value or not (ROOT / value).is_file():
            errors.append(f"workbook runtime checker/authority missing: {key} -> {value}")
    handoff = workbook.get("matlab_handoff", {}).get("evidence_chain", {}) or {}
    if handoff.get("declared_export_must_exist") is not False:
        errors.append("workbook MATLAB handoff must not require exported figures by default")
    if handoff.get("independent_evidence_file_default") is not False:
        errors.append("workbook MATLAB handoff must not default to an independent evidence file")
    if "figure_evidence.yaml" in str(handoff.get("provenance_record", "")):
        errors.append("workbook MATLAB handoff must not default to figure_evidence.yaml")
    if workbook.get("global_rules", {}).get("empty_worksheet_allowed") is not False:
        errors.append("workbook schema must forbid empty worksheets")
    if "主结果质量门" not in workbook.get("solution_workbook", {}).get("common_required_sheets", {}):
        errors.append("solution workbook must persist the quality gate")
    quality_spec = workbook.get("solution_workbook", {}).get("common_required_sheets", {}).get("主结果质量门", {}) or {}
    if not {"Verification ID", "判定关系", "证据工作表", "阈值来源"}.issubset(set(quality_spec.get("required_columns", []))):
        errors.append("primary quality gate schema must require the current trace fields")
    analysis = workbook.get("result_analysis_workbook", {})
    if not {"分析设计", "结论稳定性汇总"}.issubset(analysis.get("common_required_sheets", {})):
        errors.append("result-analysis workbook lacks required plan/report sheets")
    if "适用性说明" in analysis.get("sheet_schemas", {}):
        errors.append("result-analysis workbook must not use applicability placeholders")


def check_project_state_and_framework(errors: list[str]) -> None:
    schema = load_structured(ROOT / "core/project_state.schema.yaml")
    Draft202012Validator.check_schema(schema)
    if schema.get("version") != "9.0.0":
        errors.append("current project fields require State schema 9.0.0")
    policy = schema.get("$defs", {}).get("claim_consumption_policy", {})
    policy_fields = policy.get("properties", {})
    if policy_fields.get("protocol_version") != {"const": "2.0.0"}:
        errors.append("paper policy must use current record format 2.0.0")
    if "mode" in policy_fields or "oneOf" in policy or policy.get("additionalProperties") is not False:
        errors.append("paper policy must reject legacy modes and version dispatch")
    if not {"protocol_version", "paper_source", "required_consumptions"}.issubset(policy.get("required", [])):
        errors.append("current paper policy must select one manuscript and its claim obligations")
    figure_binding = policy_fields.get("figure_bindings", {}).get("items", {})
    if not {"carrier_locator", "source_bindings"}.issubset(figure_binding.get("required", [])):
        errors.append("current result Figure bindings require carrier and workbook sources")
    if "latex_label" in figure_binding.get("properties", {}):
        errors.append("result Figure identity must use carrier_locator")
    execution_fields = (schema.get("properties", {}).get("execution", {}).get("properties") or {})
    stage_fields = (schema.get("$defs", {}).get("solver_stage_execution", {}).get("properties") or {})
    if not {"solver_backend", "solver_backend_selection_reason"}.issubset(execution_fields):
        errors.append("current project backend and reason must be root execution fields")
    if {"backend", "selection_reason"} & set(stage_fields):
        errors.append("current stage execution must not own a second backend selection")
    example = load_structured(ROOT / "state/project_state.example.yaml")
    for violation in Draft202012Validator(schema).iter_errors(example):
        location = "/".join(map(str, violation.path)) or "<root>"
        errors.append(f"project state example violates schema at {location}: {violation.message}")
    if example.get("semantic_governance_version") != "1.0.0":
        errors.append("project state example must enable semantic governance v1.0.0")
    subproblem = schema["properties"]["subproblems"]["additionalProperties"]
    required = set(subproblem.get("required", []))
    if not {"classification", "capabilities", "result_quality_status", "result_analysis_status"}.issubset(required):
        errors.append("project state must require current classification and split quality/analysis statuses")
    fields = subproblem.get("properties", {})
    semantic_fields = {
        "depends_on", "problem_contract_status", "semantic_closure_status", "complexity_sanity_status",
        "semantic_revision", "semantic_change_categories", "semantic_identity_schema_version",
        "semantic_identity_hash", "validated_semantic_identity_hash", "semantic_text_hash",
    }
    if semantic_fields - set(fields):
        errors.append(f"project state lacks semantic fields: {sorted(semantic_fields - set(fields))}")
    if not {"code", "result_analysis_code", "primary_code_sha256", "analysis_code_sha256", "analysis_evidence_dispositions"}.issubset(fields):
        errors.append("project state must expose both stage-specific code paths/hashes and analysis_evidence_dispositions")
    if "primary_quality_protocol_version" in fields:
        errors.append("v7.14 protocol binding must not add a long-lived project-state schema field")
    phases = set(schema["properties"]["project"]["properties"]["current_phase"]["enum"])
    if "result_analysis" not in phases or "data_preprocessing" not in phases:
        errors.append("project state phases must include data_preprocessing and result_analysis")
    if "preprocessing" not in schema["properties"]:
        errors.append("project state must expose preprocessing decision/execution state")
    decision_enum = set(schema["$defs"]["preprocessing_decision"]["enum"])
    if decision_enum != {"not_needed", "question_local", "project_level"}:
        errors.append("project state preprocessing decision enum mismatch")
    if "algorithm" not in set(schema["$defs"]["semantic_change_category"]["enum"]):
        errors.append("project state must preserve algorithm as an existing semantic-change category")
    proposition_id = schema["$defs"]["proposition_entry"]["properties"]["id"].get("pattern")
    if proposition_id != "^P[1-9][0-9]*$":
        errors.append("project state must retain stable historical proposition IDs (including P5+)")
    proposition_count = schema["properties"]["paper_framework"]["properties"]["proposition_count"]
    if proposition_count.get("maximum") != 4:
        errors.append("project state proposition_count must enforce the four-proposition body limit")
    framework_props = schema["properties"]["paper_framework"]["properties"]
    if framework_props["propositions"].get("maxItems") != 4:
        errors.append("project state proposition entries must respect the body limit")
    if {"proposition_limit", "proposition_budget_status", "proposition_budget_reason"} & framework_props.keys():
        errors.append("project state must use the current proposition body limit")
    if framework_props.get("version") != {"const": "v0.8-project-memory"}:
        errors.append("project state must declare the current framework version")
    if {"problem_types", "semantic_hash", "validated_semantic_hash", "approved_semantic_hash", "validation_status"} & fields.keys():
        errors.append("project state must not expose retired question fields")
    for field in ("terminology_registry", "numeric_profile", "title_claims", "paper_fragments"):
        if field not in framework_props:
            errors.append(f"project state must expose optional v0.8 paper-framework field: {field}")
    if "algorithm_trace" in framework_props:
        errors.append("v7.8 Algorithm Trace must stay in project memory without introducing a mandatory project-state schema field")
    if "analysis_evidence_entry" not in schema.get("$defs", {}):
        errors.append("project state must define support/modify/reject analysis evidence")

    state_validator = load_module("lint_state_validator", ROOT / "scripts/validate_project_state.py")
    for issue in state_validator.validate_state_payload(example, project_root=ROOT):
        errors.append(f"project state semantic violation: {issue}")
    framework_validator = load_module("lint_framework_validator", ROOT / "scripts/validate_model_paper_framework.py")
    compact = "# 模型论文框架\n只保留当前有效版本\n## 当前有效口径\n## 各问模型与结果\n## 图表证据链\n## 待办与缺口\n"
    full_text = compact + (
        "## 论文整体框架\n"
        "### 命题与证明规划\n"
        "当前计划命题数：0\n"
        "## 综合检验与跨问判断\n"
        "## 同步检查\n"
    )
    if framework_validator.validate_framework_text(compact, mode="compact"):
        errors.append("minimal compact framework must pass")
    if framework_validator.validate_framework_text(full_text, mode="full"):
        errors.append("minimal versionless full prose must pass without State")


def check_competition_writing_runtime(errors: list[str]) -> None:
    payload = load_structured(ROOT / "config/competition_profiles.yaml") or {}
    shared = payload.get("default_latex_template") or {}
    directory = ROOT / str(shared.get("directory", ""))
    for field in ("manifest", "entrypoint"):
        path = ROOT / str(shared.get(field, ""))
        if not path.is_file() or path.parent != directory:
            errors.append(f"shared writing template {field} must exist inside its declared directory")
    supported = shared.get("supported_intents") or []
    compact = shared.get("compact_intents") or []
    if "latex" not in supported or not set(compact) <= set(supported):
        errors.append("shared writing template intents must include latex and all compact intents")
    for name, profile in (payload.get("profiles") or {}).items():
        stable = profile.get("stable") or {}
        if {"latex_template", "compile_profile", "writing_runtime"} & stable.keys():
            errors.append(f"competition {name} redeclares the shared template or toolchain")
        if not stable.get("language") or not stable.get("competition_pack"):
            errors.append(f"competition {name} lacks language or competition pack")
    resolver = read_text(ROOT / "scripts/resolve_runtime.py")
    for forbidden in ("COMPACT_WRITING_COMPETITIONS", "CUMCM_WRITING_PACKAGE_INTENTS"):
        if forbidden in resolver:
            errors.append(f"runtime resolver must not retain competition-specific writing constant: {forbidden}")
    for required in ("COMPETITION_PROFILES_PATH", "_apply_profile_writing_runtime", "full_reasoning_fallback"):
        if required not in resolver:
            errors.append(f"runtime resolver lacks profile-driven writing-runtime token: {required}")


def check_templates(errors: list[str]) -> None:
    pipeline = read_text(ROOT / "templates/code/hsk_pipeline/main_pipeline.py")
    for token in ("def run_primary_pipeline(", "run.write(", "主结果质量门"):
        if token not in pipeline:
            errors.append(f"main pipeline lacks token: {token}")
    reader = read_text(ROOT / "templates/matlab/hsk_read_result_workbooks.m")
    for token in ("结果深化分析.xlsx", "books.analysis", "exact_header_column", "numel(matches) == 1", "spec.expected_columns"):
        if token not in reader:
            errors.append(f"MATLAB reader lacks token: {token}")
    plot = read_text(ROOT / "templates/matlab/q1_plot.m")
    for token in ("exact_header_column", "headers ==", "warn_position_drift"):
        if token not in plot:
            errors.append(f"q1_plot.m lacks required token: {token}")
    semantic = read_text(ROOT / "scripts/validate_semantic_governance.py")
    for token in ("problem_contract_status", "semantic_closure_status", "complexity_sanity_status", "semantic_revision", "dependency_edges", "STATE_TRANSITIONS", "STATE_TRANSITION_CONTRACT", "mark_paper_fragments_stale"):
        if token not in semantic:
            errors.append(f"semantic governance validator lacks token: {token}")
    transition_engine = read_text(ROOT / "scripts/state_transitions.py")
    for token in ("apply_transition", "apply_local_event", "dependency_cycles", "dependency_edges", "mark_paper_fragments_stale"):
        if token not in transition_engine:
            errors.append(f"state transition engine lacks token: {token}")
    transition_contract = load_structured(ROOT / "core/state_transition_contract.yaml") or {}
    if transition_contract.get("status") != "active":
        errors.append("state transition contract must be active")
    dependency_rules = transition_contract.get("dependency_rules", {}) or {}
    for kind in ("data", "parameter", "model", "result"):
        if kind not in dependency_rules:
            errors.append(f"state transition contract lacks dependency rule: {kind}")
    if "legacy_untyped" in dependency_rules:
        errors.append("state transition contract still accepts untyped dependencies")
    validator = read_text(ROOT / "scripts/validate_code_delivery.py")
    for token in ("QUALITY_CONTRACT", "code_quality_findings", "nonblank_lines", "forbidden_import_roots", "stage_code", "result_analysis_code", "unchanged_accepted", "preprocessing", "数据预处理.py", "current_format_issues"):
        if token not in validator:
            errors.append(f"code delivery validator lacks quality/conditional-stage token: {token}")
    receipt = read_text(ROOT / "scripts/validate_user_execution.py")
    for token in ("workbook_identity", "工作簿文件名对应", "problem_name与工作簿目录/文件名不一致", "预处理质量门", "project_level", "validate_primary_numerical_evidence", "delivered_stage_config"):
        if token not in receipt:
            errors.append(f"returned-workbook validator lacks conditional identity/numerical-binding token: {token}")
    numerical_validator = read_text(ROOT / "scripts/validate_numerical_evidence.py")
    for token in ("Verification ID", "阈值来源", "marked_relative_change", "marked_boolean", "task_code_executed"):
        if token not in numerical_validator:
            errors.append(f"numerical evidence validator lacks strict v7.14 token: {token}")
    audit = read_text(ROOT / "modules/01_problem_audit.md")
    design = read_text(ROOT / "modules/02_model_design.md")
    preprocessing = read_text(ROOT / "modules/03_data_preprocessing.md")
    solve = read_text(ROOT / "modules/03_solve_validate.md")
    analysis = read_text(ROOT / "modules/03_result_analysis.md")
    for token in ("`problem_contract`", "`problem_contract_status=frozen`", "禁止假设",
                  "`data`", "`parameter`", "`model`", "`result`"):
        if token not in audit:
            errors.append(f"problem audit lacks semantic freeze token: {token}")
    for token in ("Qn-REQ-xx", "返回值", "工作簿位置", "论文交付位置", "复核模型复杂度",
                  "semantic_revision", "review_required", "preprocessing_decision", "Citation Evidence",
                  "Algorithm Trace", "core/numerical_verification_contract.yaml"):
        if token not in design:
            errors.append(f"model design lacks a required decision or handoff: {token}")
    if re.search(r"3\s*(?:--|[-–—至到])\s*5\s*个关键假设", design):
        errors.append("model design must not restore a fixed assumption quota")
    for token in ("实质改变模型的假设", "共享假设", "局部假设"):
        if token not in design:
            errors.append(f"model design lacks scoped assumption guidance: {token}")
    for token in ("not_needed", "question_local", "project_level", "core/global_preprocessing_contract.yaml", "数据预处理结果.xlsx", "covered_raw_sources"):
        if token not in preprocessing:
            errors.append(f"preprocessing module lacks generic decision/necessity token: {token}")
    for authority in ("core/model_approval_contract.yaml#human_approval", "core/user_execution_contract.yaml#result_handoff"):
        if authority not in solve:
            errors.append(f"solve module must consume its workflow authority: {authority}")
    for authority in ("core/numerical_verification_contract.yaml", "modules/03_result_analysis.md"):
        if authority not in solve:
            errors.append(f"primary solve lacks its quality or analysis handoff: {authority}")
    for token in ("core/user_execution_contract.yaml#result_handoff", "result_analysis_plan",
                  "问题X结果深化分析.xlsx", "support", "modify", "reject"):
        if token not in analysis:
            errors.append(f"result analysis lacks a required input, output or disposition: {token}")
    framework = read_text(ROOT / "templates/model/model_paper_framework.md")
    for token in (
        "题意口径（Problem Contract）", "核心公式 Trace", "Algorithm Trace", "Citation Evidence", "Terminology Registry",
        "Numeric Profile", "Title Claim Gate", "Paper Fragment Dependency Map", "深化证据处置",
        "核心模型收束", "算法流程呈现", "semantic revision", "正文引用位置",
    ):
        if token not in framework:
            errors.append(f"model framework lacks current project-memory token: {token}")

    reasoning = load_structured(ROOT / "core/writing_reasoning_contract.yaml") or {}
    if set((reasoning.get("rule_governance") or {}).get("levels", {})) != {"hard", "default", "recommendation"}:
        errors.append("writing reasoning contract must expose Hard/Default/Recommendation levels")
    prop_rule = reasoning.get("proposition_governance") or {}
    if (prop_rule.get("automatic_rejection_over_budget") is not True
            or prop_rule.get("maximum_body_propositions") != 4
            or prop_rule.get("governance_level") != "hard"
            or prop_rule.get("count_scope") != "full_paper_body"):
        errors.append("writing reasoning contract must enforce the four-proposition body limit without exceptions")
    for key in (
        "citation_evidence", "terminology_governance", "numeric_style_contract", "title_claim_gate",
        "analysis_evidence_disposition", "paragraph_necessity", "paper_fragment_stale_governance", "algorithm_presentation",
    ):
        if key not in reasoning:
            errors.append(f"writing reasoning contract lacks current governance authority: {key}")
    algorithm_reasoning = reasoning.get("algorithm_presentation") or {}
    if algorithm_reasoning.get("modes") != ["not_needed", "stepwise", "pseudocode"]:
        errors.append("writing reasoning contract must expose adaptive algorithm-presentation modes")
    if algorithm_reasoning.get("governance_level") != "default":
        errors.append("algorithm presentation must remain Default, not a universal Hard requirement")
    closure = algorithm_reasoning.get("closure_chain") or []
    if closure != ["model_structure", "algorithm_trace", "paper_algorithm_presentation", "code_implementation", "workbook_result_or_validation"]:
        errors.append("Algorithm Trace closure must connect model, paper algorithm, code implementation and workbook evidence")
    numeric_style = reasoning.get("numeric_style_contract") or {}
    ordinary = numeric_style.get("ordinary_display_default") or {}
    if (ordinary.get("decimal_places") != 2
            or ordinary.get("governance_level") != "default"
            or "no_explicit_prompt_or_verified_official_precision" not in ordinary.get("applies_when_all", [])
            or "prompt_or_verified_official_precision" not in ordinary.get("exceptions", [])
            or "high_precision_default" in numeric_style):
        errors.append("numeric style must default paper displays to two decimals unless prompt/verified official precision overrides")
    latex_adapter = read_text(ROOT / "modules/05_writing/latex.md")
    cleanup = read_text(ROOT / "modules/05_writing/ai_cleanup.md")
    proposition_pack = read_text(ROOT / "packs/artifact/proposition_proof.md")
    algorithm_pack = read_text(ROOT / "packs/artifact/algorithm_flow.md")
    full_submission = read_text(ROOT / "packs/artifact/full_submission.md")
    caption_contract = read_text(ROOT / "templates/writing/caption_explanation.md")
    cumcm = read_text(ROOT / "templates/latex/cumcm/hsk/hsk_main.tex")
    prose_audit = read_text(ROOT / "scripts/audit_paper_prose.py")
    for token in ("LaTeX Adapter", "template_manifest.yaml", "paper_writing_protocol.md", "目标函数单列，约束按需要合并", "audit_latex_project.py"):
        if token not in latex_adapter:
            errors.append(f"LaTeX adapter lacks current rendering token: {token}")
    for token in ("not_needed", "stepwise", "pseudocode", "按真实实现排列判定、更新与返回", "每一步写明输入、数学操作和新对象", "工作簿位置"):
        if token not in algorithm_pack:
            errors.append(f"algorithm-flow pack lacks adaptive presentation token: {token}")
    if (("全文正文正式命题最多 4 个" not in full_submission)
            or ("无超额豁免" not in full_submission)
            or ("P5+ 稳定 ID" not in full_submission)
            or ("核心证明仍须完整可恢复" not in full_submission)):
        errors.append("final submission must enforce the W3 body proposition cap and preserve core proofs")
    for token in (
        "本阶段数学与事实只读", "公式与中文推导",
        "不舍入、不重写、不改变显示格式", "交还原阶段",
        "章标题、小节名称及层级", "LaTeX 源码有真实文字变更时",
    ):
        if token not in cleanup:
            errors.append(f"AI cleanup prose-only invariant missing: {token}")
    for token in (
        "再决定 Keep / Compress / Re-locate / Delete",
        "routine_algebra`：优先压缩或删除",
        "执行 **Core Derivation Body Closure Test** 后才能 Compress",
        "只调整问题章节内部二级/三级标题",
        "过宽表优先拆分真实比较维度",
    ):
        if token in cleanup:
            errors.append(f"AI cleanup retains unauthorized mathematical/structural edit: {token}")
    if "证明以自然段连接定义、推理与公式" not in proposition_pack:
        errors.append("proposition pack must be paragraph-first and number steps only when needed")
    if "显式编号引用" not in caption_contract:
        errors.append("caption contract must require explicit numbered body references")
    for token in (
        "blocking", "review_required", "missing_bib_key", "unused_bib_entries", "standalone_conclusion",
        "missing_ref_label", "discouraged_terminology_alias", "numeric_precision_drift",
    ):
        if token not in prose_audit:
            errors.append(f"paper prose audit lacks v7.7 structural/semantic token: {token}")
    if "\n\\section{结论}\n" in cumcm or "\\subsection{问题要求}" in cumcm:
        errors.append("shared template contains obsolete standalone conclusion or question heading")
    for heading in ("问题提出", "模型求解结果与分析"):
        if "\\subsection{" + heading + "}" not in cumcm:
            errors.append(f"shared template lacks expected result heading {heading}")
    if "\\renewcommand{\\theproposition}{\\arabic{section}.\\arabic{proposition}}" not in cumcm:
        errors.append("CUMCM HSK template must force Arabic proposition numbering")
    for relative in ("SKILL.md", "README.md", "skills/mathmodel-skill/SKILL.md"):
        text = read_text(ROOT / relative)
        if "└─ 图表/" in text or "输出完整版代码、运行配置和说明" in text:
            errors.append(f"active entry still contains obsolete output wording: {relative}")
    removed_checker = "hsk_check_" + "artifact.py"
    lint_path = ROOT / "scripts/lint_skill.py"
    for path in active_files():
        if path == lint_path:
            continue
        if removed_checker in read_text(path):
            errors.append(f"active file references removed artifact checker: {path.relative_to(ROOT)}")


def check_final_review_compliance(errors: list[str]) -> None:
    """Keep the v8.2 final-review matrix on one authority chain."""
    families = {
        "edition_compliance",
        "anonymity_and_metadata",
        "ai_disclosure",
        "citation_entity_integrity",
        "rendered_page_surface",
        "figure_table_information_value",
        "reproducibility_and_package",
        "cross_question_dynamic_coverage",
    }
    module = review_source_text()
    pack = read_text(ROOT / "packs/artifact/review.md")
    template_path = ROOT / "templates/review/final_review_matrix.yaml"
    template_text = read_text(template_path)
    template = load_structured(template_path) or {}
    scorer = read_text(ROOT / "scripts/score_submission.py")

    review_template_path = "templates/review/final_review_matrix.yaml"
    for owner, source in (("review guide", module), ("review pack", pack)):
        if review_template_path not in source:
            errors.append(f"{owner} must point reviewers to the current final review matrix")
    if "modules/06_review/final_delivery.md#记录覆盖与交付结论" not in pack:
        errors.append("review pack must point to the final delivery decision")

    if str(template.get("review_schema_version")) != "1.0.0":
        errors.append("final review matrix must use review_schema_version 1.0.0")
    coverage = template.get("coverage") or []
    template_families = [entry.get("check_family") for entry in coverage if isinstance(entry, Mapping)]
    if set(template_families) != families or len(template_families) != len(families):
        errors.append("final review matrix must contain each stable check family exactly once")
    for forbidden in ("287", "扣 1", "扣 2", "问题五", "5 问"):
        if forbidden in template_text:
            errors.append(f"final review matrix contains fixed-checklist residue: {forbidden}")

    weights = load_structured(ROOT / "config/review_weights.json") or {}
    if "verified_official_rule_violation" not in set(weights.get("hard_fail", [])):
        errors.append("review weights must allow verified_official_rule_violation")
    if abs(sum(float(item.get("weight", 0)) for item in (weights.get("dimensions") or {}).values()) - 1.0) > 1e-9:
        errors.append("review dimension weights must remain normalized")
    for token in ("REVIEW_SCHEMA_VERSION", "CHECK_FAMILIES", "review_status", "missing dimension evidence"):
        if token not in scorer:
            errors.append(f"score_submission lacks v8.2 matrix validation token: {token}")

    router = load_structured(ROOT / "core/workflow_router.yaml") or {}
    review_load = ((router.get("routing") or {}).get("review") or {}).get("load", [])
    if "templates/review/final_review_matrix.yaml" not in review_load:
        errors.append("review route must load the final review matrix template")
    runtime = read_text(ROOT / "core/writing_runtime_contract.yaml")
    if "templates/review/final_review_matrix.yaml" not in runtime:
        errors.append("writing runtime final review must read the final review matrix template")

    for relative in (
        "modules/05_writing/ai_cleanup.md",
        "modules/05_writing/paper_writing_protocol.md",
        "core/writing_reasoning_contract.yaml",
    ):
        text = read_text(ROOT / relative)
        for forbidden in ("final_review_matrix.yaml", "verified_official_rule_violation"):
            if forbidden in text:
                errors.append(f"final-review contract leaked into writing authority: {relative} -> {forbidden}")

    competitions = load_structured(ROOT / "config/competition_profiles.yaml") or {}
    for name, profile in (competitions.get("profiles") or {}).items():
        submission_files = ((profile.get("edition_rules") or {}).get("submission_files") or [])
        serialized = "\n".join(str(item).lower() for item in submission_files)
        if "final_review_matrix" in serialized or "review_report" in serialized:
            errors.append(f"internal final-review artifact leaked into official allowlist: {name}")


def check_editable_mechanism_diagrams(errors: list[str]) -> None:
    """Keep the v8.3 editable-mechanism path on the Figure Authority chain."""
    module = read_text(ROOT / "modules/04_figure_evidence.md")
    pack = read_text(ROOT / "packs/artifact/figure.md")
    patterns = read_text(ROOT / "templates/figure/mechanism_drawio_patterns.md")
    spec = load_structured(ROOT / "templates/figure/mechanism_drawio_spec.yaml") or {}
    generator = read_text(ROOT / "scripts/generate_mechanism_drawio.py")
    validator = read_text(ROOT / "scripts/validate_drawio_figure.py")

    for token in ("## 绘制机理和推导图", "已批准", "精确", "可编辑源", "人工看过的最新预览"):
        if token not in module:
            errors.append(f"figure authority lacks mechanism-review guidance: {token}")
    for path in ("modules/04_figure_evidence.md#绘制机理和推导图",
                 "templates/figure/mechanism_drawio_spec.yaml",
                 "templates/figure/mechanism_drawio_patterns.md"):
        if path not in pack:
            errors.append(f"figure pack lacks mechanism reference: {path}")
    if "modules/04_figure_evidence.md#绘制机理和推导图" not in patterns:
        errors.append("mechanism patterns must refer to the current design and backend guidance")

    if str(spec.get("spec_version")) != "1.0.0" or spec.get("backend") != "drawio":
        errors.append("mechanism draw.io template must use v1 drawio spec")
    serialized_spec = json.dumps(spec, ensure_ascii=False).lower()
    for placeholder in ("输入", "输出", '"label": "模型"'):
        if placeholder.lower() in serialized_spec:
            errors.append(f"mechanism draw.io template contains generic placeholder: {placeholder}")

    router = load_structured(ROOT / "core/workflow_router.yaml") or {}
    routes = router.get("routing") or {}
    general_load = ((routes.get("figures") or {}).get("load") or [])
    precise = routes.get("editable_mechanism_diagram") or {}
    if "templates/figure/mechanism_drawio_patterns.md" in general_load:
        errors.append("ordinary figure route must not preload draw.io implementation patterns")
    for token in ("draw.io", "drawio", "可编辑机理图"):
        if token not in set(precise.get("triggers") or []):
            errors.append(f"editable mechanism route lacks precise trigger: {token}")
    for relative in (
        "modules/04_figure_evidence.md",
        "templates/figure/mechanism_drawio_spec.yaml",
        "templates/figure/mechanism_drawio_patterns.md",
    ):
        if relative not in set(precise.get("load") or []):
            errors.append(f"editable mechanism route lacks load pointer: {relative}")

    manifest = load_structured(ROOT / "core/module_manifest.yaml") or {}
    catalog = manifest.get("artifact_catalog") or {}
    figure_outputs = set((((manifest.get("modules") or {}).get("figure_evidence") or {}).get("outputs") or []))
    for artifact in ("mechanism_diagram_spec", "editable_mechanism_source", "mechanism_preview", "mechanism_exports"):
        if artifact not in catalog or artifact not in figure_outputs:
            errors.append(f"manifest lacks optional mechanism artifact: {artifact}")

    output = load_structured(ROOT / "core/output_contract.yaml") or {}
    mechanism = output.get("mechanism_drawio_contract") or {}
    if mechanism.get("authority") != "modules/04_figure_evidence.md#绘制机理和推导图":
        errors.append("output contract must delegate mechanism decisions to Module 04")
    expected_order = ["spec_draft", "drawio_generated", "structure_checked", "preview_rendered",
                      "visual_reviewed", "approved_for_paper"]
    if mechanism.get("approval_sequence") != expected_order:
        errors.append("mechanism approval must follow structure validation, preview and visual review")
    if mechanism.get("preview_required_for_approved_figures") is not True:
        errors.append("output contract must require preview before figure approval")
    if mechanism.get("per_question_five_file_layout_unchanged") is not False:
        errors.append("draw.io integration must acknowledge conditional rather than fixed five-file layout")
    # Data-driven Figures belong to the single project-selected Python/MATLAB
    # renderer, never to the mechanism-only draw.io backend. The historical
    # MATLAB-only wording is no longer the v10.24 Output Contract.
    figure_owner = str((output.get("ownership") or {}).get("other_figure_tools", ""))
    plot_contract = (output.get("project_sync") or {}).get("plotting_backend_contract") or {}
    if not (
        plot_contract.get("source") == "state/project_state.yaml#plotting.backend"
        and plot_contract.get("one_backend_per_project") is True
        and plot_contract.get("numerical_solver_independent") is True
        and set(plot_contract.get("allowed") or []) == {"python", "matlab"}
    ):
        errors.append("draw.io integration must preserve the single project-selected Python/MATLAB Figure backend")
    if not all(part in figure_owner for part in (
        "非数据驱动机理图", "draw.io", "mechanism_drawio_contract",
        "工作簿驱动结果图", "项目根", "Python", "MATLAB",
    )):
        errors.append("draw.io integration must keep mechanism diagrams separate from project-selected data Figures")

    for origin, text in (("generator", generator), ("validator", validator)):
        for forbidden in ("matplotlib", "pandas", "read_excel", "read_csv", "requests", "selenium"):
            if forbidden in text.lower():
                errors.append(f"mechanism {origin} contains forbidden data/network dependency: {forbidden}")
    for path in active_files():
        if path == ROOT / "scripts/lint_skill_checks.py":
            continue
        lowered = read_text(path).lower()
        for forbidden in ("sci-box", "scibox", "jihe520"):
            if forbidden in lowered:
                errors.append(f"external mechanism implementation leaked into active files: {path.relative_to(ROOT)} -> {forbidden}")
    for token in ("semantic validation: not performed", "structure_and_geometry_only"):
        if token not in validator:
            errors.append(f"draw.io validator lacks machine/manual boundary token: {token}")


def check_syntax(errors: list[str]) -> None:
    for path in active_files():
        try:
            if path.suffix.lower() in {".yaml", ".yml", ".json"}:
                load_structured(path)
            elif path.suffix.lower() == ".py":
                compile(read_text(path), str(path), "exec")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"cannot parse {path.relative_to(ROOT)}: {exc}")


def check_generated(errors: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/generate_indexes.py"), "--check"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if result.returncode:
        errors.append(f"generated indexes or MANIFEST are stale: {(result.stdout + result.stderr).strip()}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-generated", action="store_true")
    args = parser.parse_args()
    errors: list[str] = []
    checks = (
        check_required, check_skill_entrypoint_parity, check_root_release_note_hygiene, check_versions, check_bootstrap_and_governance,
        check_taxonomy, check_repository_references, check_router, check_manifest, check_resolver_smoke,
        check_contracts, check_project_state_and_framework, check_competition_writing_runtime, check_templates, check_final_review_compliance, check_editable_mechanism_diagrams, check_syntax,
    )
    for check in checks:
        try:
            check(errors)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{check.__name__} failed: {exc}")
    if not args.skip_generated:
        check_generated(errors)
    if errors:
        print("HSK skill lint failed:")
        for item in sorted(set(errors)):
            print("-", item)
        return 1
    print("HSK skill lint passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
