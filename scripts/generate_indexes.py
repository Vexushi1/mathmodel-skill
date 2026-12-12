#!/usr/bin/env python3
"""Generate active-package indexes and a cross-platform MANIFEST.sha256."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from pprint import pformat

import yaml

ROOT = Path(__file__).resolve().parent.parent
BOOTSTRAP = ROOT / "core" / "bootstrap.yaml"
SKILL_INDEX = ROOT / "SKILL_FILE_INDEX.md"
TEMPLATE_INDEX = ROOT / "TEMPLATE_INDEX.md"
MANIFEST = ROOT / "MANIFEST.sha256"
STAGE_GUIDE_RELATIVE = Path("core") / "stage_reading_guide.md"
STAGE_GUIDE = ROOT / STAGE_GUIDE_RELATIVE
FULL_READING = Path("core/full_reading")
WORKBOOK_SCHEMA_RELATIVE = Path("core/workbook_schema.yaml")
RESULT_IO_RELATIVE = Path("templates/code/hsk_pipeline/result_io.py")
WORKBOOK_SCHEMA_BEGIN = "# BEGIN GENERATED WORKBOOK SCHEMA"
WORKBOOK_SCHEMA_END = "# END GENERATED WORKBOOK SCHEMA"
EXCLUDED_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "venv"}
EXCLUDED_FILE_SUFFIXES = {".log"}
ACTIVE_ARCHIVE_POINTERS = {Path("legacy/README.md")}
BINARY_SUFFIXES = {
    ".7z", ".doc", ".docx", ".gif", ".gz", ".ico", ".jpeg", ".jpg", ".mat", ".npy",
    ".npz", ".otf", ".pdf", ".pickle", ".pkl", ".png", ".rar", ".tif", ".tiff",
    ".ttf", ".woff", ".woff2", ".xls", ".xlsx", ".zip",
}
# This fragment is part of the active CUMCM assembly and remains in the Active
# Skill Index / MANIFEST. It is intentionally omitted only from the template
# discovery index so it is not advertised as a standalone reusable template.
TEMPLATE_INDEX_EXCLUDED_PATHS = {
    Path("templates/latex/cumcm/hsk/sections/10_ai_tool_statement.tex"),
}
GENERATED_RELATIVE = {
    SKILL_INDEX.relative_to(ROOT),
    TEMPLATE_INDEX.relative_to(ROOT),
    MANIFEST.relative_to(ROOT),
    STAGE_GUIDE_RELATIVE,
}

CURRENT_REFERENCE_DOCS = {
    Path("docs/v871_writing_reasoning_schema_version_policy.md"),
    Path("docs/v900_migration_contract.md"),
}
CURRENT_MAINTENANCE_DOCS = {
    Path("docs/v11_rule_preservation_map.md"),
    Path("docs/skill_optimization_status.md"),
    Path("docs/v931_branch_cleanup_manifest.md"),
    Path("docs/v931_postrelease_health_remediation_plan.md"),
    Path("docs/v931_repository_hygiene_inventory.md"),
}
SKILL_INDEX_SECTION_ORDER = (
    ("active_runtime_reference", "Active Runtime & Reference"),
    ("repository_maintenance", "Repository Tests & Maintenance"),
    ("current_maintenance", "Current Maintenance Records"),
    ("migration_compatibility", "Migration / Compatibility Records"),
    ("historical_provenance", "Historical Maintenance Provenance"),
    ("legacy_navigation", "Legacy Navigation"),
)


def current_skill_version() -> str:
    """Read the active Skill version from the bootstrap single source of truth."""
    if not BOOTSTRAP.is_file():
        raise FileNotFoundError(f"bootstrap missing: {BOOTSTRAP}")
    for raw_line in BOOTSTRAP.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line.startswith("skill_version:"):
            continue
        value = line.split(":", 1)[1].strip().strip('"\'')
        if value:
            return value
    raise ValueError("core/bootstrap.yaml must declare a non-empty skill_version")


def is_active_path(relative: Path) -> bool:
    # Runtime/test logs are ignored delivery artifacts and must not make an
    # index depend on a maintainer's local execution history.
    if relative.suffix.lower() in EXCLUDED_FILE_SUFFIXES:
        return False
    if relative.parts and relative.parts[0] == "legacy":
        return relative in ACTIVE_ARCHIVE_POINTERS
    return True


def iter_files() -> list[Path]:
    files: set[Path] = set(GENERATED_RELATIVE)
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if not is_active_path(relative):
            continue
        files.add(relative)
    return sorted(files, key=lambda item: item.as_posix())


def template_index_files(files: list[Path]) -> list[Path]:
    """Return active template-discovery entries, excluding internal fragments."""
    return [
        path
        for path in files
        if path.parts
        and path.parts[0] == "templates"
        and path not in TEMPLATE_INDEX_EXCLUDED_PATHS
    ]


def index_text(title: str, files: list[Path], version: str) -> str:
    lines = [
        f"# {title}",
        "",
        f"当前 Skill 版本：{version}",
        "",
        "本索引仅覆盖活动 Skill；历史文件通过 `legacy/README.md` 追溯。",
        "",
    ]
    lines.extend(f"- `{path.as_posix()}`" for path in files)
    return "\n".join(lines) + "\n"


def skill_index_section(relative: Path) -> str:
    """Classify active-package files for navigation without changing manifest coverage."""
    if relative == Path("legacy/README.md"):
        return "legacy_navigation"
    if relative.parts and relative.parts[0] in {"tests", ".github"}:
        return "repository_maintenance"
    if not relative.parts or relative.parts[0] != "docs":
        return "active_runtime_reference"
    if relative in CURRENT_REFERENCE_DOCS:
        return "active_runtime_reference"
    if relative in CURRENT_MAINTENANCE_DOCS:
        return "current_maintenance"
    name = relative.name.lower()
    if (
        name.startswith("phase_")
        or "migration" in name
        or name == "semantic_state_runtime_refactor_plan.md"
    ):
        return "migration_compatibility"
    return "historical_provenance"


def skill_index_text(files: list[Path], version: str) -> str:
    """Render the Skill index as semantic navigation sections.

    Classification changes only index presentation. iter_files()/MANIFEST continue
    to retain every active-package file, including maintenance and historical
    provenance kept outside legacy/.
    """
    grouped = {key: [] for key, _ in SKILL_INDEX_SECTION_ORDER}
    for relative in files:
        grouped[skill_index_section(relative)].append(relative)

    lines = [
        "# HSK Active Skill File Index",
        "",
        f"当前 Skill 版本：{version}",
        "",
    ]
    if FULL_READING / "README.md" in files:
        lines.extend(["正式开场读[公共读本](core/full_reading/README.md)。各来源的用途见[来源登记](core/rule_corpus_sources.yaml)。", ""])
    for key, title in SKILL_INDEX_SECTION_ORDER:
        members = grouped[key]
        if not members:
            continue
        lines.extend([f"## {title}", ""])
        for path in members:
            lines.append(f"- `{path.as_posix()}`")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalized_manifest_bytes(path: Path, data: bytes) -> bytes:
    """Normalize line endings for UTF-8 text while preserving binary bytes exactly."""
    if path.suffix.lower() in BINARY_SUFFIXES:
        return data
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def digest_file(path: Path) -> str:
    return digest_bytes(normalized_manifest_bytes(path, path.read_bytes()))


def manifest_text(files: list[Path], overrides: dict[Path, str]) -> str:
    lines: list[str] = []
    for relative in files:
        if relative == MANIFEST.relative_to(ROOT):
            continue
        if relative in overrides:
            digest = digest_bytes(normalized_manifest_bytes(relative, overrides[relative].encode("utf-8")))
        else:
            absolute = ROOT / relative
            if not absolute.is_file():
                raise FileNotFoundError(f"manifest source missing: {relative.as_posix()}")
            digest = digest_file(absolute)
        lines.append(f"{digest}  {relative.as_posix()}")
    return "\n".join(lines) + "\n"




def _navigation_registrations() -> tuple[bool, bool]:
    """Read existing bootstrap pointers, without a new feature or version marker."""
    bootstrap = ROOT / "core/bootstrap.yaml"
    if not bootstrap.exists():
        return False, False  # Standalone old/fake roots need not have bootstrap.
    if not bootstrap.is_file():
        raise ValueError("navigation bootstrap must be a file")
    declaration = yaml.safe_load(bootstrap.read_text(encoding="utf-8-sig"))
    if not isinstance(declaration, dict):
        raise ValueError("navigation bootstrap must be a mapping")
    registrations = []
    for section, key in (("authoritative_sources", "routing"), ("entrypoints", "read_stage")):
        owner = declaration.get(section, {})
        if not isinstance(owner, dict):
            raise ValueError(f"navigation bootstrap {section} must be a mapping")
        if key in owner:
            pointer = owner[key]
            if not isinstance(pointer, str) or not pointer.strip():
                raise ValueError(f"navigation bootstrap {section}.{key} must be non-empty")
        registrations.append(key in owner)
    return registrations[0], registrations[1]


def lifecycle_navigation(router: dict, *, registered: bool = False) -> list[str]:
    """Project existing lifecycle pointers without selecting a route or a phase."""
    def mapping(owner: dict, key: str) -> dict | None:
        if key not in owner:
            return None  # Isolated roots may predate the lifecycle authorities.
        value = owner[key]
        if not isinstance(value, dict):
            raise ValueError(f"navigation source {key} must be a mapping")
        return value

    def text(value: object, source: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"navigation source {source} must be a non-empty string")
        return value.replace("`", "&#96;").replace("|", "\\|").replace("\n", " ")

    def string_list(owner: dict, key: str, source: str) -> list[str]:
        value = owner.get(key, [])
        if not isinstance(value, list):
            raise ValueError(f"navigation source {source}.{key} must be a list")
        return [text(item, f"{source}.{key}") for item in value]

    def scalar_parts(owner: dict, keys: tuple[str, ...], source: str) -> list[str]:
        return [f"{key}=`{text(owner[key], f'{source}.{key}')}`" for key in keys if key in owner]

    def boolean_part(owner: dict, key: str, source: str) -> list[str]:
        if key not in owner:
            return []
        if not isinstance(owner[key], bool):
            raise ValueError(f"navigation source {source}.{key} must be boolean")
        return [f"{key}=`{str(owner[key]).lower()}`"]

    routes = mapping(router, "routing")
    segments = mapping(router, "runtime_segments")
    memory = mapping(router, "project_memory_contract")
    if registered:
        for name, section in (("routing", routes), ("runtime_segments", segments),
                              ("project_memory_contract", memory)):
            if not section:
                raise ValueError(f"registered routing requires non-empty {name}")
    if routes is None and segments is None and memory is None:
        return []
    lines = [
        "## Whole-workflow navigation (original router owns selection and boundaries)",
        "",
        "Derived from the original `core/workflow_router.yaml` sections below.",
        "Route `load` / `then` and segment resource lists are raw availability inventories,",
        "not the effective `read_now`. Current evidence, boundary truncation, conditional packs,",
        "backend/template adaptation and dependency closure still belong to the existing resolver.",
        "Use its current `reading_plan.read_now`, `conditional`, `reasons`, `pause_state` and",
        "ordered `pre_delivery_gates`; this table does not compute a profile or a gate list.",
        "With GitHub-only access, read the original route, applicable boundaries and project facts;",
        "do not invent resolver output, accepted evidence or a completed gate.",
        "Default inventory and loading boundaries: `core/workflow_router.yaml#default_load` and",
        "`core/workflow_router.yaml#load_policy`. Full-fallback reasons come from the actual",
        "`reading_plan.reasons`; an unlisted or unresolved narrow scope remains conservative.",
        "",
    ]
    if routes is not None:
        lines += [
            "### Route authority pointers", "",
            "Read each route's original `load` / `then`; conditional flags below point back to",
            "that route and do not preload their resources or establish qualification.", "",
            "| Route | Original source | Declared roles / conditions / delegation |",
            "|---|---|---|",
        ]
        for name, route in routes.items():
            name = text(name, "routing key")
            if not isinstance(route, dict):
                raise ValueError(f"navigation source routing.{name} must be a mapping")
            source = f"routing.{name}"
            for key in ("load", "then"):
                string_list(route, key, source)
            roles = string_list(route, "boundary_roles", source)
            details = [f"roles=`{', '.join(roles)}`"] if roles else []
            for key in ("pause_for_user_execution", "load_classified_task_packs",
                        "load_competition_pack", "load_proposition_pack"):
                details.extend(boolean_part(route, key, source))
            details.extend(scalar_parts(route, ("execution_sequence", "writing_execution_sequence"), source))
            lines.append(f"| `{name}` | `core/workflow_router.yaml#{source}` | {'; '.join(details) or '—'} |")
        lines.append("")
    if segments is not None:
        lines += [
            "### Runtime-boundary authority pointers", "",
            "These are declarations, not the current phase. Read each original `satisfied_when`,",
            "`required_load` / `final_load` and canonical route against current verified evidence.",
            "A declared condition or pause does not prove it was satisfied or that approval occurred.", "",
            "| Segment | Original source | Declared stage / stop / pause |",
            "|---|---|---|",
        ]
        for name, segment in segments.items():
            name = text(name, "runtime_segments key")
            if not isinstance(segment, dict):
                raise ValueError(f"navigation source runtime_segments.{name} must be a mapping")
            source = f"runtime_segments.{name}"
            if name == "preprocessing" or "preprocessing_decision" in segment:
                decision = segment.get("preprocessing_decision")
                if not isinstance(decision, str) or decision != "project_level":
                    raise ValueError(f"navigation source {source}.preprocessing_decision must be project_level")
            for key in ("required_load", "final_load"):
                string_list(segment, key, source)
            condition = mapping(segment, "satisfied_when")
            if condition is not None:
                string_list(condition, "any", f"{source}.satisfied_when")
                groups = condition.get("all_groups", [])
                if not isinstance(groups, list):
                    raise ValueError(f"navigation source {source}.satisfied_when.all_groups must be a list")
                for group in groups:
                    string_list({"group": group}, "group", f"{source}.satisfied_when.all_groups")
            details = scalar_parts(segment, ("role", "preprocessing_decision", "canonical_route", "stage_module", "stop_before_module",
                                             "reset_from_module", "pause_state"), source)
            details.extend(boolean_part(segment, "pause_for_user_execution", source))
            lines.append(f"| `{name}` | `core/workflow_router.yaml#{source}` | {'; '.join(details) or '—'} |")
        lines.append("")
    if memory is not None:
        source = "project_memory_contract"
        lines += ["### Project-memory and recovery authority pointers", "",
                  "Source: `core/workflow_router.yaml#project_memory_contract`; its rules own recovery.", ""]
        for key in ("project_file", "numeric_fact_source", "machine_state_source"):
            lines.append(f"- {key}: `{text(memory.get(key), f'{source}.{key}')}`")
        for key in ("read_before_modules", "targeted_read_sections", "full_read_when"):
            if key == "full_read_when" and key not in memory:
                raise ValueError("navigation source project_memory_contract.full_read_when is missing")
            values = string_list(memory, key, source)
            lines.append(f"- {key}: {', '.join(f'`{value}`' for value in values) or '—'}")
        lines += [
            "", "Apply the original full-read events to the current complete framework; ordinary",
            "targeted reads retain their original scope. Recovering source text does not recover",
            "approval, numeric acceptance or gate PASS from a chat summary. This navigation does",
            "not detect context compression or substitute for checking current project evidence.", "",
        ]
    return lines


def stage_reading_guide_text(*, include_full_reading: bool | None = None) -> str:
    """Generate navigation from existing routing/writing authorities, never copied rules."""
    router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
    writing = yaml.safe_load((ROOT / "core/writing_runtime_contract.yaml").read_text(encoding="utf-8"))
    if not isinstance(router, dict) or not isinstance(writing, dict):
        raise ValueError("stage navigation authorities must be mappings")
    reading = router["reading_policy"]
    stages = writing["template_first_progressive_authoring"]["stages"]
    # A registered lifecycle cannot silently downgrade to a pre-lifecycle root.
    registered, _ = _navigation_registrations()
    lifecycle = lifecycle_navigation(router, registered=registered)
    router_source = "core/workflow_router.yaml" if lifecycle else "core/workflow_router.yaml#reading_policy"
    lines = [
        "# Stage Reading Guide (generated navigation)",
        "",
        f"Generated from `{router_source}` and",
        "`core/writing_runtime_contract.yaml#template_first_progressive_authoring.stages`.",
        "This is a source and conditional pointer inventory, not source text,",
        "a duplicate phase registry, proof of reading, an approval, or a gate result.",
        "Resolve current project facts and use the selected commit of the original Authority.",
        "",
    ]
    if include_full_reading is None:
        declaration = ROOT / "core/module_manifest.yaml"
        include_full_reading = declaration.is_file() and "rule_corpus" in yaml.safe_load(declaration.read_bytes())
    if include_full_reading:
        lines += [
            "正式开场和恢复时，按 `core/bootstrap.yaml#startup_contract` 阅读同一提交的[公共读本](full_reading/README.md)。",
            "分卷读取命令为 `scripts/read_stage.py formal`。当前阶段另按下表选段。",
            "",
        ]
    lines += ["## Common source selectors", ""]

    def render(entry: str | dict, kind: str) -> str:
        if isinstance(entry, str):
            return f"- {kind}: `{entry}`"
        if not isinstance(entry, dict) or "path" not in entry:
            raise ValueError("reading source entry has no path")
        selector = entry.get("headings") or entry.get("yaml_paths") or []
        suffix = f"; selector={selector!r}" if selector else ""
        if entry.get("section_index"):
            suffix = "; section index (use --heading for the chosen section)"
        condition = f"; when={entry['when']}" if entry.get("when") else ""
        return f"- {kind}: `{entry['path']}`{suffix}{condition}"

    for entry in reading.get("common_reads", []):
        lines.append(render(entry, "read_now"))
    if lifecycle:
        lines += [""] + lifecycle
    lines += ["", "## Routing profiles (selection belongs to the resolver)", ""]
    for name, profile in reading.get("profiles", {}).items():
        lines += [f"### {name}", ""]
        for entry in profile.get("read_now", []):
            lines.append(render(entry, "read_now"))
        for entry in profile.get("conditional", []):
            lines.append(render(entry, "conditional"))
        lines.append("")
    lines += ["## CUMCM writing stages (order belongs to writing runtime)", ""]
    for stage in stages:
        lines += [f"### {stage['id']}", ""]
        preflight = stage.get("before_write_preflight") or {}
        for entry in preflight.get("read_now", []):
            lines.append(render(entry, "preflight"))
        for entry in stage.get("read_now", []):
            lines.append(render(entry, "read_now"))
        for name, branch in (stage.get("conditional_reads_before_relevant_passage") or {}).items():
            lines.append(f"- conditional branch: `{name}`; when={branch.get('when', 'unresolved')}")
            for entry in branch.get("read", []):
                lines.append(render(entry, "conditional source"))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def existing_full_reading_outputs() -> set[Path]:
    """Identify only owned outputs. Refuse unexpected files before modifying this directory."""
    directory = ROOT / FULL_READING
    expected_directory = ROOT.resolve() / FULL_READING
    if directory.resolve() != expected_directory or (directory.exists() and not directory.is_dir()):
        raise ValueError(f"invalid generated directory: {directory}")
    outputs = set()
    for path in directory.rglob("*"):
        relative = path.relative_to(directory)
        if not path.is_symlink() and path.resolve() == expected_directory / relative:
            if relative == Path("volumes") and path.is_dir():
                continue
            numbered = relative.parent == Path("volumes") and re.fullmatch(r"[0-9]{3}\.md", relative.name)
            if path.is_file() and (relative in (Path("manifest.json"), Path("README.md")) or numbered):
                outputs.add(path)
                continue
        raise ValueError(f"unexpected file in generated directory: {path}")
    return outputs


def workbook_schema_projection(schema: object) -> dict:
    """Select the fields used by the copied workbook validator."""
    def mapping(value: object, location: str) -> dict:
        if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
            raise ValueError(f"{location} must be a string-keyed mapping")
        return value

    def strings(value: object, location: str) -> list[str]:
        if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
            raise ValueError(f"{location} must be a list of non-empty strings")
        return list(value)

    def section(parent: dict, key: str, location: str) -> dict:
        return mapping(parent.get(key), f"{location}.{key}")

    def sheets(parent: dict, key: str, location: str) -> dict:
        result = {}
        for name, value in section(parent, key, location).items():
            entry_location = f"{location}.{key}.{name}"
            entry = mapping(value, entry_location)
            result[name] = {
                "required_columns": strings(entry.get("required_columns"), f"{entry_location}.required_columns"),
            }
            if "optional_columns" in entry:
                result[name]["optional_columns"] = strings(entry["optional_columns"], f"{entry_location}.optional_columns")
        return result

    def profiles(parent: dict, key: str) -> dict:
        result = {}
        for name, value in section(parent, key, "solution_workbook").items():
            location = f"solution_workbook.{key}.{name}"
            entry = mapping(value, location)
            if "required_any" in entry:
                result[name] = {"required_any": strings(entry["required_any"], f"{location}.required_any")}
        return result

    def methods(parent: dict, key: str) -> dict:
        result = section(parent, key, "result_analysis_workbook")
        if any(not isinstance(value, str) or not value.strip() for value in result.values()):
            raise ValueError(f"result_analysis_workbook.{key} must map methods to sheet names")
        return dict(result)

    source = mapping(schema, WORKBOOK_SCHEMA_RELATIVE.as_posix())
    global_rules = section(source, "global_rules", "workbook")
    empty_allowed = global_rules.get("empty_worksheet_allowed")
    if not isinstance(empty_allowed, bool):
        raise ValueError("global_rules.empty_worksheet_allowed must be a boolean")
    capability = section(source, "capability_contract", "workbook")
    required_sheets = section(capability, "required_sheets", "capability_contract")
    solution = section(source, "solution_workbook", "workbook")
    analysis = section(source, "result_analysis_workbook", "workbook")
    ordinary = section(analysis, "ordinary_experiment_protocol", "result_analysis_workbook")
    version = ordinary.get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("ordinary_experiment_protocol.version must be a non-empty string")
    return {
        "global_rules": {"empty_worksheet_allowed": empty_allowed},
        "capability_contract": {
            "allowed": strings(capability.get("allowed"), "capability_contract.allowed"),
            "required_sheets": {
                name: strings(value, f"capability_contract.required_sheets.{name}")
                for name, value in required_sheets.items()
            },
        },
        "solution_workbook": {
            "common_required_sheets": sheets(solution, "common_required_sheets", "solution_workbook"),
            "common_recommended_sheets": sheets(solution, "common_recommended_sheets", "solution_workbook"),
            "objective_profiles": profiles(solution, "objective_profiles"),
            "structure_profiles": profiles(solution, "structure_profiles"),
        },
        "result_analysis_workbook": {
            "common_required_sheets": sheets(analysis, "common_required_sheets", "result_analysis_workbook"),
            "required_any_sheets": strings(analysis.get("required_any_sheets"), "result_analysis_workbook.required_any_sheets"),
            "ordinary_experiment_protocol": {
                "version": version,
                "observation_statuses": strings(ordinary.get("observation_statuses"), "ordinary_experiment_protocol.observation_statuses"),
                "dispositions": strings(ordinary.get("dispositions"), "ordinary_experiment_protocol.dispositions"),
            },
            "ordinary_method_sheets": methods(analysis, "ordinary_method_sheets"),
            "comparison_method_sheets": methods(analysis, "comparison_method_sheets"),
            "sheet_schemas": sheets(analysis, "sheet_schemas", "result_analysis_workbook"),
        },
    }


def workbook_schema_payloads() -> dict[Path, str]:
    """Replace only the owned region; validate all inputs before any file is written."""
    source = ROOT / WORKBOOK_SCHEMA_RELATIVE
    target = ROOT / RESULT_IO_RELATIVE
    bootstrap = yaml.safe_load(BOOTSTRAP.read_text(encoding="utf-8-sig"))
    if not isinstance(bootstrap, dict):
        raise ValueError("bootstrap must be a mapping")
    authorities = bootstrap.get("authoritative_sources", {})
    if not isinstance(authorities, dict):
        raise ValueError("bootstrap.authoritative_sources must be a mapping")
    declared = authorities.get("workbook")
    registered = "workbook" in authorities
    if not registered and not source.exists() and not target.exists():
        return {}
    if registered and declared != WORKBOOK_SCHEMA_RELATIVE.as_posix():
        raise ValueError("bootstrap workbook authority must match the schema source")
    for path in (source, target):
        if not path.is_file():
            raise FileNotFoundError(f"workbook projection source missing: {path.relative_to(ROOT)}")
    original = target.read_bytes().decode("utf-8")
    lines = original.splitlines(keepends=True)
    begin = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == WORKBOOK_SCHEMA_BEGIN]
    end = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == WORKBOOK_SCHEMA_END]
    if len(begin) != 1 or len(end) != 1 or begin[0] >= end[0]:
        raise ValueError("result_io.py requires one ordered workbook schema marker pair")
    projection = workbook_schema_projection(yaml.safe_load(source.read_text(encoding="utf-8-sig")))
    body = (
        "# Generated from core/workbook_schema.yaml by scripts/generate_indexes.py.\n"
        "_FALLBACK_SCHEMA: dict[str, Any] = "
        + pformat(projection, width=100, sort_dicts=False, compact=False)
        + "\n"
    )
    payload = "".join(lines[:begin[0] + 1]) + body + "".join(lines[end[0]:])
    return {target: payload}


def generated_payloads() -> dict[Path, str]:
    version = current_skill_version()
    # Path-based callers may import this generator without scripts/ on sys.path.
    script_dir = str(Path(__file__).resolve().parent)
    sys.path.insert(0, script_dir)
    try:
        from rule_corpus import generated_payloads as full_reading_payloads
    finally:
        sys.path.pop(0)
    existing = existing_full_reading_outputs()
    full_reading = full_reading_payloads(ROOT)
    workbook_payloads = workbook_schema_payloads()
    guide_sources = (
        ROOT / "core" / "workflow_router.yaml",
        ROOT / "core" / "writing_runtime_contract.yaml",
    )
    _, body_interface_registered = _navigation_registrations()
    sources_present = all(path.is_file() for path in guide_sources)
    if body_interface_registered and not sources_present:
        missing = ", ".join(path.relative_to(ROOT).as_posix()
                            for path in guide_sources if not path.is_file())
        raise FileNotFoundError(f"registered read_stage interface requires guide source: {missing}")
    # Archived and isolated roots may predate this guide's two canonical sources.
    # A historical routing pointer alone does not register the later body reader.
    # Preserve their legacy output; registered missing sources fail above and
    # malformed available authorities fail inside stage_reading_guide_text().
    guide_payload = (
        stage_reading_guide_text(include_full_reading=bool(full_reading))
        if sources_present
        else None
    )
    files = sorted(
        (set(iter_files()) - {path.relative_to(ROOT) for path in existing})
        | {path.relative_to(ROOT) for path in full_reading},
        key=lambda path: path.as_posix(),
    )
    if guide_payload is None:
        files = [path for path in files if path != STAGE_GUIDE_RELATIVE]
    corpus_root = ROOT / "knowledge" / "case_memory"
    case_relative = Path("knowledge/case_memory/index.json")
    case_payloads = {}
    # Old archived/fake repositories without this optional Authority keep their
    # original generator. A registered but missing corpus must fail closed.
    registered = "knowledge/case_memory/schema.yaml" in BOOTSTRAP.read_text(encoding="utf-8-sig")
    if corpus_root.exists() or registered:
        # Also work when this module is loaded by path, outside a script CLI.
        script_dir = str(Path(__file__).resolve().parent)
        sys.path.insert(0, script_dir)
        try:
            from case_memory import build_index
        finally:
            sys.path.pop(0)

        case_payloads[case_relative] = json.dumps(
            build_index(corpus_root), ensure_ascii=False, indent=2, sort_keys=True
        ) + "\n"
        files = sorted(set(files) | {case_relative}, key=lambda item: item.as_posix())
    template_files = template_index_files(files)
    skill_payload = skill_index_text(files, version)
    template_payload = index_text("HSK Active Template Index", template_files, version)
    overrides = {
        SKILL_INDEX.relative_to(ROOT): skill_payload,
        TEMPLATE_INDEX.relative_to(ROOT): template_payload,
        **case_payloads,
        **{path.relative_to(ROOT): body for path, body in full_reading.items()},
        **{path.relative_to(ROOT): body for path, body in workbook_payloads.items()},
    }
    if guide_payload is not None:
        overrides[STAGE_GUIDE_RELATIVE] = guide_payload
    payloads = {
        SKILL_INDEX: skill_payload,
        TEMPLATE_INDEX: template_payload,
        **{ROOT / path: payload for path, payload in case_payloads.items()},
        **full_reading,
        **workbook_payloads,
    }
    if guide_payload is not None:
        payloads[ROOT / STAGE_GUIDE_RELATIVE] = guide_payload
    payloads[MANIFEST] = manifest_text(files, overrides)
    return payloads


def write_lf_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail when generated files differ from repository state")
    args = parser.parse_args()
    payloads = generated_payloads()
    retired = sorted(existing_full_reading_outputs() - payloads.keys())
    if args.check:
        differences = [path.relative_to(ROOT).as_posix() for path in retired]
        for path, expected in payloads.items():
            if path.is_relative_to(ROOT / FULL_READING) or path == ROOT / RESULT_IO_RELATIVE:
                matches = path.is_file() and path.read_bytes() == expected.encode("utf-8")
            else:
                matches = path.is_file() and path.read_text(encoding="utf-8") == expected
            if not matches:
                differences.append(path.relative_to(ROOT).as_posix())
        if differences:
            print("generated indexes are stale:")
            for item in differences:
                print("-", item)
            return 1
        print("generated indexes are current")
        return 0
    for path in retired:
        path.unlink()
        print(f"removed {path.relative_to(ROOT).as_posix()}")
    for path, text in payloads.items():
        write_lf_text(path, text)
        print(path.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
