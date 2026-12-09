#!/usr/bin/env python3
"""Synchronize project artifacts without promoting preprocessing, solve, or analysis decisions."""
from __future__ import annotations

import paper_policy as PAPER
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml
import safe_yaml
from jsonschema import Draft202012Validator

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = str(SKILL_ROOT / "scripts")
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import artifact_identity as ARTIFACT_IDENTITY  # noqa: E402
import project_transaction as PROJECT_TX  # noqa: E402
import runtime_assurance as RUNTIME_ASSURANCE  # noqa: E402
import artifact_fingerprint as ARTIFACT_FINGERPRINT  # noqa: E402
import project_snapshot as PROJECT_SNAPSHOT  # noqa: E402
import plot_backend as PLOT_BACKEND  # noqa: E402
import stage_code as STAGE_CODE  # noqa: E402
import execution_provenance as EXECUTION_PROVENANCE  # noqa: E402
import conformance_gate as CONFORMANCE  # noqa: E402
import analysis_comparison_gate as COMPARISON  # noqa: E402
from stage_inputs import declared_role_paths
DEFAULT_SCHEMA_PATH = SKILL_ROOT / "core" / "workbook_schema.yaml"
DEFAULT_OUTPUT_CONTRACT_PATH = SKILL_ROOT / "core" / "output_contract.yaml"
PHASE_SCOPE = {
    "problem_audit": "design", "model_design": "design",
    "data_preprocessing": "code", "solve_validate": "code", "result_analysis": "code",
    "figure_evidence": "figures", "writing_docx": "docx",
    "writing_latex": "latex", "ai_cleanup": "latex",
    "latex_compile_quality": "latex", "review_delivery": "submission",
    "completed": "submission",
}
HASH_KEYS = (
    "data", "primary_code", "analysis_code", "solution_workbook", "result_analysis_workbook",
    "matlab_script", "plot_script", "figure_bundle", "framework",
)
MATLAB_PREPROCESSING_FORBIDDEN_FUNCTIONS = (
    "interp1", "interp2", "interp3", "interpn", "griddedInterpolant", "scatteredInterpolant",
    "fillmissing", "rmmissing", "standardizeMissing",
    "filloutliers", "rmoutliers", "isoutlier",
    "smooth", "smoothdata", "movmean", "movmedian",
    "resample", "interpft", "decimate", "downsample", "upsample", "retime", "synchronize",
    "detrend", "normalize", "rescale", "zscore",
    "filter", "filtfilt", "designfilt", "lowpass", "highpass", "bandpass", "bandstop",
    "butter", "cheby1", "cheby2", "ellip", "fir1", "fir2",
    "fit", "fitlm", "fitrlinear", "fitrgp", "fitrensemble", "fitrtree",
    "predict", "trainNetwork", "trainnet",
)
MATLAB_PREPROCESSING_FORBIDDEN_RE = re.compile(
    r"(?<![\w])("
    + "|".join(re.escape(name) for name in MATLAB_PREPROCESSING_FORBIDDEN_FUNCTIONS)
    + r")\s*\(",
    re.IGNORECASE,
)
MATLAB_PREPROCESSING_FORBIDDEN_DISPATCH_FUNCTIONS = ("eval", "evalin", "feval", "str2func", "builtin")
MATLAB_PREPROCESSING_FORBIDDEN_DISPATCH_RE = re.compile(
    r"(?<![\w])("
    + "|".join(re.escape(name) for name in MATLAB_PREPROCESSING_FORBIDDEN_DISPATCH_FUNCTIONS)
    + r")\s*\(",
    re.IGNORECASE,
)
MATLAB_PREPROCESSING_FORBIDDEN_HANDLE_RE = re.compile(
    r"@(" + "|".join(re.escape(name) for name in MATLAB_PREPROCESSING_FORBIDDEN_FUNCTIONS) + r")\b",
    re.IGNORECASE,
)


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


WORKBOOK_VALIDATION = _load_module(
    "hsk_workbook_validation",
    SKILL_ROOT / "templates/code" / "hsk_pipeline" / "workbook_validation.py",
)
STATE_VALIDATION = _load_module(
    "hsk_project_state_validation", SKILL_ROOT / "scripts" / "validate_project_state.py"
)
FRAMEWORK_VALIDATION = _load_module(
    "hsk_framework_validation", SKILL_ROOT / "scripts" / "validate_model_paper_framework.py"
)
LATEX_DELIVERY = _load_module(
    "hsk_latex_delivery", SKILL_ROOT / "scripts" / "latex_delivery.py"
)
STATE_TRANSITIONS = _load_module(
    "hsk_state_transitions", SKILL_ROOT / "scripts" / "state_transitions.py"
)
STATE_TRANSITION_CONTRACT = yaml.safe_load(
    (SKILL_ROOT / "core" / "state_transition_contract.yaml").read_text(encoding="utf-8")
) or {}

# Phase H compatibility aliases: existing callers/tests keep the sync_project surface.
sha256_file = ARTIFACT_FINGERPRINT.sha256_file
sha256_text = ARTIFACT_FINGERPRINT.sha256_text
combined_hash = ARTIFACT_FINGERPRINT.combined_hash
framework_section_text = ARTIFACT_FINGERPRINT.framework_section_text
framework_section_hash = ARTIFACT_FINGERPRINT.framework_section_hash
QUESTION_RE = PROJECT_SNAPSHOT.QUESTION_RE
MATLAB_TITLE_RE = PROJECT_SNAPSHOT.MATLAB_TITLE_RE
EXPORT_RE = PROJECT_SNAPSHOT.EXPORT_RE
WORKBOOK_REF_RE = PROJECT_SNAPSHOT.WORKBOOK_REF_RE
FIGURE_SUFFIXES = PROJECT_SNAPSHOT.FIGURE_SUFFIXES
DATA_SUFFIXES = PROJECT_SNAPSHOT.DATA_SUFFIXES
SOLVED_STATUSES = PROJECT_SNAPSHOT.SOLVED_STATUSES
ANALYZED_STATUSES = PROJECT_SNAPSHOT.ANALYZED_STATUSES
VALID_PREPROCESSING_DECISIONS = PROJECT_SNAPSHOT.VALID_PREPROCESSING_DECISIONS
question_key = PROJECT_SNAPSHOT.question_key
chinese_question_name = PROJECT_SNAPSHOT.chinese_question_name
question_number = PROJECT_SNAPSHOT.question_number
preprocessing_decision = PROJECT_SNAPSHOT.preprocessing_decision
data_source_files = PROJECT_SNAPSHOT.data_source_files
active_data_hash = PROJECT_SNAPSHOT.active_data_hash
_classification = PROJECT_SNAPSHOT._classification
_question_dir = PROJECT_SNAPSHOT._question_dir
_question_names = PROJECT_SNAPSHOT._question_names
_stage_code_paths = PROJECT_SNAPSHOT._stage_code_paths
_python_files = PROJECT_SNAPSHOT._python_files
_analysis_path = PROJECT_SNAPSHOT._analysis_path
_figure_files = PROJECT_SNAPSHOT._figure_files
_validate_workbook = PROJECT_SNAPSHOT._validate_workbook
_has_sheets = PROJECT_SNAPSHOT._has_sheets
_matlab_executable_text = PROJECT_SNAPSHOT._matlab_executable_text
_parse_matlab = PROJECT_SNAPSHOT._parse_matlab
_snapshot_question = PROJECT_SNAPSHOT._snapshot_question


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return safe_yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def unique(items: Iterable[Any]) -> list[str]:
    return list(dict.fromkeys(str(item) for item in items if item and str(item).strip()))


def load_json_or_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        if path.suffix.lower() == ".json":
            return json.loads(path.read_text(encoding="utf-8")) or {}
        return load_yaml(path)
    except Exception:  # noqa: BLE001
        return {}



def _uses_fragment_stale(framework: Mapping[str, Any]) -> bool:
    version = str(framework.get("version", "")).strip()
    return version.startswith("v0.8") or "paper_fragments" in framework


def _dependency_hits_question(dependency: str, question: str) -> bool:
    return dependency == question or dependency.startswith(f"{question}.") or dependency.startswith(f"{question}:")


def _mark_paper_fragments_stale(framework: dict[str, Any], stale_questions: set[str]) -> list[str]:
    fragments = framework.get("paper_fragments", []) or []
    by_id = {
        str(item.get("id")): item
        for item in fragments
        if isinstance(item, dict) and str(item.get("id", "")).strip()
    }
    stale_ids: set[str] = set()
    for fragment_id, fragment in by_id.items():
        scope = str(fragment.get("scope", ""))
        dependencies = [str(item) for item in fragment.get("depends_on", []) or []]
        if scope in stale_questions or any(
            _dependency_hits_question(dep, question)
            for dep in dependencies
            for question in stale_questions
        ):
            stale_ids.add(fragment_id)

    changed = True
    while changed:
        changed = False
        for fragment_id, fragment in by_id.items():
            if fragment_id in stale_ids:
                continue
            dependencies = {str(item) for item in fragment.get("depends_on", []) or []}
            if dependencies & stale_ids:
                stale_ids.add(fragment_id)
                changed = True

    for fragment_id in stale_ids:
        by_id[fragment_id]["status"] = "stale"
    return sorted(stale_ids)


def _stale_paper_fragment_ids(framework: Mapping[str, Any]) -> list[str]:
    return sorted(
        str(item.get("id"))
        for item in framework.get("paper_fragments", []) or []
        if isinstance(item, Mapping) and item.get("status") == "stale" and item.get("id")
    )


def _claim_policy_issues(framework: Mapping[str, Any], schema: Mapping[str, Any]) -> list[str]:
    """Validate an explicit claim policy before any project writer can run."""
    if "claim_consumption_policy" not in framework:
        return []
    validator = Draft202012Validator({
        "$ref": "#/$defs/claim_consumption_policy", "$defs": schema.get("$defs", {}),
    })
    errors = sorted(validator.iter_errors(framework["claim_consumption_policy"]),
                    key=lambda error: (list(map(str, error.absolute_path)), error.message))
    if errors:
        return [f"claim consumption policy: {error.message}" for error in errors]
    issues: list[str] = []
    record_validator = Draft202012Validator({
        "$ref": "#/$defs/claim_evidence", "$defs": schema.get("$defs", {}),
    })
    for error in record_validator.iter_errors(framework.get("claim_evidence")):
        issues.append(f"B1 claim record: {error.message}")
    fragment_validator = Draft202012Validator({
        "$ref": "#/$defs/paper_fragment_entry", "$defs": schema.get("$defs", {}),
    })
    fragments = framework.get("paper_fragments")
    if not isinstance(fragments, list):
        issues.append("paper_fragments must be a list")
    else:
        for index, fragment in enumerate(fragments):
            for error in fragment_validator.iter_errors(fragment):
                issues.append(f"paper fragment {index}: {error.message}")
    if issues:
        return issues
    issues.extend(STATE_VALIDATION._validate_claim_consumption_policy(framework))
    fragment_issues, _ = STATE_VALIDATION._validate_paper_fragments(framework)
    issues.extend(fragment_issues)
    return issues


def _current_claim_actions(
    state: Mapping[str, Any], schema: Mapping[str, Any], *, structured_rejection: bool,
) -> tuple[list[str], list[dict[str, str]]]:
    """Return exact stale targets and explicit structured rejection events."""
    framework = state.get("paper_framework", {}) or {}
    claims = ((framework.get("claim_evidence") or {}).get("claims") or [])
    by_id = {row["id"]: row for row in claims
             if isinstance(row, Mapping) and isinstance(row.get("id"), str)}
    validator = Draft202012Validator({
        "$ref": "#/$defs/analysis_evidence_entry", "$defs": schema.get("$defs", {}),
    })
    selected: set[str] = set()
    transitions: list[dict[str, str]] = []
    for question, entry in sorted((state.get("subproblems") or {}).items()):
        if not isinstance(entry, Mapping):
            raise ValueError(f"{question}: subproblem must be a mapping")
        dispositions = entry.get("analysis_evidence_dispositions", []) or []
        if not isinstance(dispositions, list):
            raise ValueError(f"{question}: analysis dispositions must be a list")
        seen_dispositions: set[str] = set()
        for disposition in dispositions:
            if not isinstance(disposition, Mapping):
                raise ValueError(f"{question}: analysis disposition must be a mapping")
            error = next(validator.iter_errors(disposition), None)
            if error:
                raise ValueError(f"{question}: malformed analysis disposition: {error.message}")
            disposition_id = disposition["id"]
            if disposition_id in seen_dispositions:
                raise ValueError(f"{question}: duplicate analysis disposition ID {disposition_id}")
            seen_dispositions.add(disposition_id)
            if (disposition.get("status", "current") != "current"
                    or disposition.get("disposition") not in {"modify", "reject"}):
                continue
            target = disposition.get("target_claim")
            if not isinstance(target, str) or target not in by_id:
                raise ValueError(f"{question}/{disposition.get('id')}: target_claim must be an exact B1 claim ID")
            if by_id[target].get("scope") != question:
                raise ValueError(f"{question}/{disposition.get('id')}: target_claim {target} scope does not match {question}")
            selected.add(target)
            if not structured_rejection:
                continue
            impact_scope = disposition.get("impact_scope")
            if not impact_scope:
                raise ValueError(
                    f"{question}/{disposition_id}: impact_scope is required by B2 policy 1.4.0"
                )
            if disposition.get("disposition") != "reject" or impact_scope == "auxiliary_wording":
                continue
            event = {
                "core_answer": "core_answer_rejected",
                "model_validity": "model_validity_rejected",
            }.get(str(impact_scope))
            if event is None:
                raise ValueError(f"{question}/{disposition_id}: unsupported rejection impact_scope")
            transitions.append({
                "question": str(question), "disposition_id": str(disposition_id), "event": event,
            })
    return sorted(selected), sorted(
        transitions, key=lambda row: (row["question"], row["disposition_id"], row["event"]),
    )


def _read_framework_exact(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return handle.read()


def _framework_header_preserving_layout(text: str, scope: str, stale: bool) -> str:
    """Apply the usual sync header fields while retaining all other line endings."""
    lines = text.splitlines(keepends=True)
    newline = "\r\n" if "\r\n" in text else "\n"
    replacements = (
        ("- 最近同步：", f"- 最近同步：`{scope}`"),
        ("- 最近同步时间：", f"- 最近同步时间：`{datetime.now(timezone.utc).isoformat()}`"),
        ("- 当前状态：", f"- 当前状态：`{'stale' if stale else 'current'}`"),
    )
    for prefix, replacement in replacements:
        match = next((index for index, line in enumerate(lines) if line.startswith(prefix)), None)
        if match is None:
            lines.insert(0, replacement + newline)
        else:
            line = lines[match]
            ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
            lines[match] = replacement + ending
    return "".join(lines)


def _framework_fragment_status_text(text: str, stale_ids: set[str]) -> str:
    """Patch only existing seven-column status cells for selected fragment IDs."""
    if not stale_ids:
        return text
    lines = text.splitlines(keepends=True)
    heading = "### Paper Fragment Dependency Map"
    starts = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == heading]
    if len(starts) != 1:
        raise ValueError("Framework requires exactly one Paper Fragment Dependency Map")
    seen: set[str] = set()
    for index in range(starts[0] + 1, len(lines)):
        line = lines[index]
        body = line.rstrip("\r\n")
        if re.match(r"^#{1,4}\s+", body):
            break
        if not body.startswith("|"):
            continue
        cells = body.split("|")
        if len(cells) != 9 or cells[0] or cells[-1].strip():
            raise ValueError("Framework fragment row must have seven columns")
        fragment_id = cells[1].strip()
        if fragment_id not in stale_ids:
            continue
        if fragment_id in seen:
            raise ValueError(f"Framework repeats fragment ID {fragment_id}")
        seen.add(fragment_id)
        status = re.fullmatch(r"([ \t]*)(current|stale|not_applicable)([ \t]*)", cells[7])
        if status is None:
            raise ValueError(f"Framework fragment {fragment_id} has malformed status cell")
        cells[7] = status.group(1) + "stale" + status.group(3)
        lines[index] = "|".join(cells) + line[len(body):]
    missing = sorted(stale_ids - seen)
    if missing:
        raise ValueError(f"Framework missing stale fragment rows: {missing}")
    return "".join(lines)



def stage_requirements(
    scope: str,
    output_contract: Mapping[str, Any],
    state: Mapping[str, Any] | None = None,
) -> list[str]:
    sync = output_contract.get("project_sync") or {}
    required = list((sync.get("stage_requirements") or {}).get(scope, []))
    plotting = PLOT_BACKEND.inspect_plotting(state or {})
    if state is not None and preprocessing_decision(state) == "project_level":
        conditional = (
            (sync.get("conditional_stage_requirements") or {})
            .get("preprocessing_decision_project_level", {})
        )
        extras = (conditional or {}).get(scope, []) or []
        required.extend(extras)
    return PLOT_BACKEND.project_figure_roles(
        required, output_contract, plotting["backend"],
        preprocessing_decision(state) if state is not None else None,
    )


def contract_preflight_issues(
    root: Path,
    scope: str,
    state_path: Path,
    framework_path: Path,
    output_contract: Mapping[str, Any],
    *,
    candidate_state: Mapping[str, Any] | None = None,
    candidate_framework_text: str | None = None,
    question_scope: Iterable[str] | None = None,
) -> list[str]:
    issues: list[str] = []
    scope_state = candidate_state
    if scope_state is None and state_path.is_file():
        scope_state = load_yaml(state_path)
    scope_phase = str(((scope_state or {}).get("project") or {}).get("current_phase", ""))
    allow_read_only_source_drift = (
        EXECUTION_PROVENANCE.is_read_only_result_scope(scope)
        and EXECUTION_PROVENANCE.is_cleanup_phase(scope_phase)
    )
    required = set(stage_requirements(scope, output_contract))
    if "project_state" in required and not state_path.is_file():
        issues.append("项目状态校验: 缺少 state/project_state.yaml")
    elif state_path.is_file():
        issues.extend(
            f"项目状态校验: {item}"
            for item in (
                STATE_VALIDATION.validate_state_payload(
                    scope_state, project_root=root,
                    framework_text_override=candidate_framework_text,
                    allow_read_only_source_drift=allow_read_only_source_drift,
                    question_scope=question_scope,
                )
                if candidate_state is not None or question_scope is not None
                else STATE_VALIDATION.validate_state_file(
                    state_path, project_root=root,
                    allow_read_only_source_drift=allow_read_only_source_drift,
                )
            )
        )
    if "model_paper_framework" in required and not framework_path.is_file():
        issues.append("模型论文框架校验: 缺少 模型论文框架.md")
    elif framework_path.is_file():
        issues.extend(
            f"模型论文框架校验: {item}"
            for item in FRAMEWORK_VALIDATION.validate_framework_text(
                candidate_framework_text if candidate_framework_text is not None
                else framework_path.read_text(encoding="utf-8"),
                state=candidate_state if candidate_state is not None else load_yaml(state_path),
                project_root=root,
                question_scope=question_scope,
            )
        )
    return issues



def _normalized_validated_hashes(entry: Mapping[str, Any]) -> dict[str, str]:
    validated = ARTIFACT_IDENTITY.normalize_artifact_hashes(
        entry.get("validated_artifact_hashes"),
        legacy_primary_fallback=entry.get("validated_model_hash"),
    )
    if "result_analysis_workbook" not in validated and "robustness_workbook" in validated:
        validated["result_analysis_workbook"] = validated["robustness_workbook"]
    return {key: value for key, value in validated.items() if key in HASH_KEYS}


def _mismatched_layers(entry: Mapping[str, Any], current: Mapping[str, str]) -> set[str]:
    return {
        key for key, value in _normalized_validated_hashes(entry).items()
        if current.get(key) != value
    }


def _code_hash_mismatches(entry: Mapping[str, Any], snapshot: Mapping[str, Any]) -> tuple[bool, bool]:
    expected_primary = entry.get("primary_code_sha256")
    expected_analysis = entry.get("analysis_code_sha256")
    current_primary = snapshot.get("primary_code_sha256")
    current_analysis = snapshot.get("analysis_code_sha256")
    primary_changed = bool(expected_primary and current_primary != expected_primary)
    analysis_changed = bool(expected_analysis and current_analysis != expected_analysis)
    observed = snapshot.get("solver_execution_observed") or {}
    changes = {"primary": primary_changed, "analysis": analysis_changed}
    selections = entry.get("solver_execution", {})
    if not isinstance(selections, Mapping):
        return True, True
    for stage, path_field in (("primary", "code"), ("analysis", "result_analysis_code")):
        delivered = selections.get(stage, {})
        current = observed.get(stage) or {}
        if not isinstance(delivered, Mapping):
            changes[stage] = True
            continue
        if delivered.get("bundle_sha256"):
            changes[stage] |= bool(
                current.get("bundle_sha256") != str(delivered["bundle_sha256"]).lower()
                or current.get("backend") != snapshot.get("project_backend")
                or current.get("entrypoint") != entry.get(path_field)
                or current.get("binding_issues")
            )
        elif current.get("binding_issues") and entry.get(path_field):
            changes[stage] = True
    return changes["primary"], changes["analysis"]


LAYER_TRANSITION_EVENTS = {
    "data": "data_changed",
    "primary_code": "primary_code_changed",
    "analysis_code": "analysis_code_changed",
    "solution_workbook": "solution_workbook_changed",
    "result_analysis_workbook": "analysis_workbook_changed",
    "matlab_script": "matlab_script_changed",
    "plot_script": "plot_script_changed",
    "figure_bundle": "figure_bundle_changed",
    "framework": "paper_fragment_changed",
}


def _snapshot_transition_events(
    entry: Mapping[str, Any], snapshot: Mapping[str, Any], *,
    delivery_scope: str | None = None, current_phase: str | None = None,
) -> list[str]:
    current = dict(snapshot.get("artifact_hashes", {}))
    primary_changed, analysis_changed = _code_hash_mismatches(entry, snapshot)
    accepted_result_source_drift = set(snapshot.get("accepted_result_source_drift", []) or [])
    readonly_cleanup = (
        EXECUTION_PROVENANCE.is_read_only_result_scope(delivery_scope)
        and EXECUTION_PROVENANCE.is_cleanup_phase(current_phase)
    )
    suppress_primary = readonly_cleanup and "primary" in accepted_result_source_drift
    suppress_analysis = readonly_cleanup and "analysis" in accepted_result_source_drift
    events: list[str] = []
    observed_inputs = snapshot.get("solver_execution_observed") or {}
    for stage, event in (("primary", "data_changed"), ("analysis", "analysis_inputs_changed")):
        if ((observed_inputs.get(stage) or {}).get("inputs") or {}).get("issues"):
            events.append(event)
    if primary_changed and not suppress_primary:
        events.append("primary_code_changed")
    if analysis_changed and not suppress_analysis:
        events.append("analysis_code_changed")
    for stage, observation in (snapshot.get("conformance_observed") or {}).items():
        field = "code" if stage == "primary" else "result_analysis_code"
        if observation.get("issues") and entry.get(field) and not (
            readonly_cleanup and stage in accepted_result_source_drift
        ):
            events.append(f"{stage}_conformance_changed")
    comparison = snapshot.get("analysis_comparison_observed") or {}
    if comparison.get("plan_issues") and entry.get("result_analysis_code"):
        events.append("analysis_comparison_plan_changed")
    for layer in sorted(_mismatched_layers(entry, current)):
        if layer == "primary_code" and suppress_primary:
            continue
        if layer == "analysis_code" and suppress_analysis:
            continue
        event = LAYER_TRANSITION_EVENTS.get(layer)
        if event and event not in events:
            events.append(event)
    return events


def _apply_snapshot_to_state(
    root: Path, state: dict[str, Any], snapshot: Mapping[str, Any], *,
    delivery_scope: str | None = None, current_phase: str | None = None,
) -> tuple[set[str], list[dict[str, Any]]]:
    key = str(snapshot["key"])
    subproblems = state.get("subproblems") or {}
    if key not in subproblems:
        return set(), []  # Files in an unregistered question directory are historical observations.
    entry = subproblems[key]
    ARTIFACT_IDENTITY.canonicalize_entry_hashes(entry)
    current = dict(snapshot.get("artifact_hashes", {}))
    transition_reports: list[dict[str, Any]] = []
    for event in _snapshot_transition_events(
        entry, snapshot, delivery_scope=delivery_scope, current_phase=current_phase,
    ):
        transition_reports.append(
            STATE_TRANSITIONS.apply_transition(
                state,
                event=event,
                source_question=key,
                contract=STATE_TRANSITION_CONTRACT,
            )
        )
    entry = state.setdefault("subproblems", {}).setdefault(key, {})
    entry["artifact_hashes"] = current
    if snapshot.get("primary_code"):
        entry["code"] = snapshot["primary_code"]
    if snapshot.get("result_analysis_code"):
        entry["result_analysis_code"] = snapshot["result_analysis_code"]
    for field in ("solution_workbook", "result_analysis_workbook", "matlab_script", "plot_script"):
        if snapshot.get(field):
            entry[field] = snapshot[field]

    stale_layers = set(entry.get("stale_layers", []) or [])
    evidence = _question_dir(root, str(snapshot["chinese_name"])) / "figure_evidence.yaml"
    if evidence.is_file():
        relative = evidence.relative_to(root).as_posix()
        values = list(entry.get("evidence", []) or [])
        if relative not in values:
            values.append(relative)
        entry["evidence"] = values
    return stale_layers, transition_reports


def _replace_or_prepend(lines: list[str], prefix: str, replacement: str) -> list[str]:
    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = replacement
            return lines
    return [replacement, *lines]


def _framework_header_text(path: Path, scope: str, stale: bool) -> str | None:
    """Return the next framework text without mutating the live project."""
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n").splitlines()
    timestamp = datetime.now(timezone.utc).isoformat()
    lines = _replace_or_prepend(lines, "- 最近同步：", f"- 最近同步：`{scope}`")
    lines = _replace_or_prepend(lines, "- 最近同步时间：", f"- 最近同步时间：`{timestamp}`")
    lines = _replace_or_prepend(lines, "- 当前状态：", f"- 当前状态：`{'stale' if stale else 'current'}`")
    return "\n".join(lines).rstrip() + "\n"


_LEGACY_BACKEND_LINE = re.compile(r"^(\s*)- 已选求解后端 / 选择理由 / 依赖核验([：:])(.*)$")
_QUESTION_FRAMEWORK_HEADING = re.compile(r"^### Q[1-9][0-9]*(?:$|[：: ])")
_HISTORY_MANIFEST = re.compile(r"^state/backend_history/([0-9a-f]{32})/manifest\.json$")
_HISTORY_REPORT = re.compile(r"^state/backend_migration_reports/([0-9a-f]{32})\.yaml$")


def backend_history_append_issues(
    previous_state: Mapping[str, Any], candidate_state: Mapping[str, Any],
) -> list[str]:
    """Check that a new state retains every previously published migration reference."""
    previous = (previous_state.get("execution") or {}).get("backend_migration_history") or []
    candidate = (candidate_state.get("execution") or {}).get("backend_migration_history") or []
    if not isinstance(previous, list) or not isinstance(candidate, list):
        return ["backend_migration_history must be an array"]
    issues = []
    if candidate[:len(previous)] != previous:
        issues.append("backend_migration_history must retain the previous references in order")
    seen: set[str] = set()
    for index, item in enumerate(candidate):
        if not isinstance(item, Mapping):
            issues.append(f"backend_migration_history[{index}] must be a reference")
            continue
        manifest = _HISTORY_MANIFEST.fullmatch(str(item.get("manifest", "")))
        report = _HISTORY_REPORT.fullmatch(str(item.get("report", "")))
        if manifest is None or report is None or manifest.group(1) != report.group(1):
            issues.append(f"backend_migration_history[{index}] manifest/report id mismatch")
            continue
        migration_id = manifest.group(1)
        if migration_id in seen:
            issues.append(f"backend_migration_history[{index}] repeats migration id")
        seen.add(migration_id)
    return issues


def render_project_backend_memory(text: str, candidate_state: Mapping[str, Any]) -> str:
    """Patch only project backend memory and exact legacy template fields in framework text."""
    backend = STAGE_CODE.current_project_backend(candidate_state, required=True)
    reason = (candidate_state.get("execution") or {}).get("solver_backend_selection_reason")
    if (not isinstance(reason, str) or not reason.strip() or len(reason.splitlines()) != 1
            or any(ord(char) < 32 for char in reason)):
        raise ValueError("project backend reason must be one non-empty text line")
    reason = reason.strip()
    without_crlf = text.replace("\r\n", "")
    if "\r" in without_crlf or ("\r\n" in text and "\n" in without_crlf):
        raise ValueError("framework has unsupported mixed line endings")
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(newline)
    current = [i for i, line in enumerate(lines) if line == "## 当前有效口径"]
    if len(current) != 1:
        raise ValueError("framework requires one exact current-state heading")

    # Leave the known per-question template line byte-for-byte intact so an
    # accepted question section keeps its existing framework identity. Its
    # historical meaning is stated once in the new global project section.
    section = ""
    question = ""
    converted: set[str] = set()
    for line in lines:
        if line.startswith("## "):
            section, question = line, ""
        elif line.startswith("### "):
            question = (line.split("：", 1)[0].split(":", 1)[0].split(" ", 2)[1]
                        if _QUESTION_FRAMEWORK_HEADING.match(line) else "")
        if "已选求解后端" not in line:
            continue
        match = _LEGACY_BACKEND_LINE.fullmatch(line)
        if match is None or section != "## 各问模型与结果" or not question or question in converted:
            raise ValueError("ambiguous legacy per-question backend field in framework")
        converted.add(question)

    start = current[0]
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    headings = [i for i, line in enumerate(lines) if line == "### 全项目数值实现"]
    if any(line.startswith("### 全项目数值实现") and line != "### 全项目数值实现" for line in lines):
        raise ValueError("ambiguous project backend section in framework")
    if len(headings) > 1 or (headings and not start < headings[0] < end):
        raise ValueError("ambiguous project backend section in framework")
    backend_line = f"- 项目求解后端：`{backend}`"
    reason_line = f"- 项目后端选择理由：{reason}"
    history_note = "- 逐问旧已选后端/理由为迁移前历史记录，当前取项目根。"
    if not headings:
        if any("项目求解后端" in line or "项目后端选择理由" in line for line in lines):
            raise ValueError("project backend field appears outside its section")
        insert = ["", "### 全项目数值实现", "", backend_line, reason_line]
        if converted:
            insert.append(history_note)
        insert.append("")
        if start + 1 < len(lines) and lines[start + 1] == "":
            del lines[start + 1]
        lines[start + 1:start + 1] = insert
    else:
        heading = headings[0]
        block_end = next(
            (i for i in range(heading + 1, end) if lines[i].startswith(("### ", "## "))), end,
        )
        if any(
            ("项目求解后端" in line or "项目后端选择理由" in line)
            for index, line in enumerate(lines) if not heading < index < block_end
        ):
            raise ValueError("project backend field appears outside its section")
        body = lines[heading + 1:block_end]
        retained = []
        found = {"backend": 0, "reason": 0, "history": 0}
        for line in body:
            if line.startswith("- 项目求解后端："):
                found["backend"] += 1
            elif line.startswith("- 项目后端选择理由："):
                found["reason"] += 1
            elif line == history_note:
                found["history"] += 1
            elif "项目求解后端" in line or "项目后端选择理由" in line:
                raise ValueError("ambiguous project backend field in framework")
            else:
                retained.append(line)
        if max(found.values()) > 1:
            raise ValueError("duplicate project backend field in framework")
        if retained and retained[0] == "":
            retained.pop(0)
        if retained and retained[0] != "":
            retained.insert(0, "")
        lines[heading + 1:block_end] = [
            "", backend_line, reason_line, *([history_note] if converted else []), *retained,
        ]
    return newline.join(lines)



def render_project_plot_backend_memory(text: str, candidate_state: Mapping[str, Any]) -> str:
    """Project Figure backend projection, beside (not inside) numerical backend memory.

    Keep all question Figure/claim records untouched. This is a compact view of
    the one project-root plotting choice, not a new Figure design Authority.
    """
    report = PLOT_BACKEND.inspect_plotting(candidate_state)
    if report["kind"] != "selected" or report["issues"]:
        raise ValueError("project Figure backend must be explicitly selected")
    reason = candidate_state["plotting"]["selection_reason"]
    if (not isinstance(reason, str) or not reason.strip() or len(reason.splitlines()) != 1
            or any(ord(char) < 32 for char in reason)):
        raise ValueError("project Figure selection reason must be one non-empty text line")
    without_crlf = text.replace("\r\n", "")
    if "\r" in without_crlf or ("\r\n" in text and "\n" in without_crlf):
        raise ValueError("framework has unsupported mixed line endings")
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(newline)
    start_positions = [i for i, line in enumerate(lines) if line == "## 当前有效口径"]
    if len(start_positions) != 1:
        raise ValueError("framework requires one exact current-state heading")
    start = start_positions[0]
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    heading = "### 全项目科研绘图"
    matches = [i for i, line in enumerate(lines) if line == heading]
    if len(matches) > 1 or (matches and not start < matches[0] < end):
        raise ValueError("ambiguous project Figure backend section")
    if any(line.startswith(heading) and line != heading for line in lines):
        raise ValueError("ambiguous project Figure backend heading")
    backend_line = f"- 项目绘图后端：{chr(96)}{report['backend']}{chr(96)}"
    reason_line = f"- 项目绘图选择理由：{reason.strip()}"
    prefixes = ("- 项目绘图后端：", "- 项目绘图选择理由：")
    if not matches:
        if any(line.startswith(prefixes) for line in lines):
            raise ValueError("project Figure backend fields appear outside their section")
        # Place next to project-wide numerical backend, not inside a Q1 Figure record.
        numeric = next((i for i in range(start + 1, end)
                        if lines[i] == "### 全项目数值实现"), None)
        if numeric is None:
            insert_at = start + 1
        else:
            insert_at = next((i for i in range(numeric + 1, end)
                              if lines[i].startswith("### ")), end)
        lines[insert_at:insert_at] = [heading, "", backend_line, reason_line, ""]
    else:
        index = matches[0]
        block_end = next((i for i in range(index + 1, end)
                          if lines[i].startswith("### ")), end)
        if any(line.startswith(prefixes) for i, line in enumerate(lines)
               if not index < i < block_end):
            raise ValueError("project Figure backend fields appear outside their section")
        body = lines[index + 1:block_end]
        counts = [sum(line.startswith(prefix) for line in body) for prefix in prefixes]
        if any(count > 1 for count in counts):
            raise ValueError("duplicate project Figure backend field")
        retained = [line for line in body if not line.startswith(prefixes)]
        while retained and retained[0] == "":
            retained.pop(0)
        lines[index + 1:block_end] = [
            "", backend_line, reason_line, "", *retained,
        ]
    return newline.join(lines)


def _approved_figure_issues(
    root: Path, state: Mapping[str, Any], snapshots: Mapping[str, Mapping[str, Any]],
) -> tuple[list[str], list[str]]:
    approved = ((state.get("artifacts") or {}).get("approved_figures") or [])
    if not approved:
        return ["缺少已批准图表"], []
    issues: list[str] = []
    warnings: list[str] = []
    approved_paths = {(root / str(item)).resolve() for item in approved}
    discovered = {(root / name).resolve() for snapshot in snapshots.values() for name in snapshot.get("figures", [])}
    for item in approved:
        path = (root / str(item)).resolve()
        if not path.is_relative_to(root):
            issues.append(f"已批准图表路径越出项目根目录: {item}")
        elif not path.is_file():
            issues.append(f"已批准图表不存在: {item}")
        elif path not in discovered:
            # An independent project-level diagram need not belong to any question.
            # Report the uncovered scope without inventing a per-question binding.
            warnings.append(f"已批准图表未映射到本问图哈希: {item}；独立全局图不强分小问，需按现有框架另行核对来源")
    for key, snapshot in snapshots.items():
        if not {(root / path).resolve() for path in snapshot.get("figures", [])}.intersection(approved_paths):
            continue
        entry = (state.get("subproblems") or {}).get(key) or {}
        if not (entry.get("validated_artifact_hashes") or {}).get("figure_bundle"):
            issues.append(f"{key}: 当前图表映射缺少已验证figure_bundle哈希，需人工复核绑定；同步不自动批准")
    return issues, warnings


def _latex_artifact_paths(root: Path, state: Mapping[str, Any]) -> tuple[Path, Path, Path]:
    artifacts = state.get("artifacts") or {}
    framework = state.get("paper_framework") or {}
    policy = framework.get("claim_consumption_policy") if isinstance(framework, Mapping) else None
    paper_source = policy.get("paper_source") if isinstance(policy, Mapping) else None
    selected = (paper_source.get("entrypoint")
                if (isinstance(policy, Mapping)
                    and (policy.get("protocol_version"), policy.get("mode")) in PAPER.SELECTED_FORMATS
                    and isinstance(paper_source, Mapping)
                    and paper_source.get("format") == "latex") else None)
    source = root / str(selected or artifacts.get("latex_source") or "final_latex/main.tex")
    pdf = (source.with_suffix(".pdf") if selected else
           root / str(artifacts.get("compiled_pdf") or source.with_suffix(".pdf").relative_to(root)))
    report_path = root / str(artifacts.get("compile_report") or
                             (source.parent / "compile_report.yaml").relative_to(root))
    return source, pdf, report_path


def _compile_artifact_issues(root: Path, state: Mapping[str, Any]) -> list[str]:
    source, pdf, report_path = _latex_artifact_paths(root, state)
    issues: list[str] = []
    declared_source = (state.get("artifacts") or {}).get("latex_source")
    if isinstance(declared_source, str) and (root / declared_source).resolve() != source.resolve():
        issues.append("artifacts.latex_source differs from selected B2 paper_source")
    declared_pdf = (state.get("artifacts") or {}).get("compiled_pdf")
    policy = ((state.get("paper_framework") or {}).get("claim_consumption_policy") or {})
    paper_source = policy.get("paper_source") or {}
    selected_latex = (
        (policy.get("protocol_version"), policy.get("mode")) in PAPER.SELECTED_FORMATS
        and paper_source.get("format") == "latex"
    )
    if (selected_latex and isinstance(declared_pdf, str)
            and (root / declared_pdf).resolve() != pdf.resolve()):
        issues.append("artifacts.compiled_pdf differs from selected B2 paper_source output")
    if not source.is_file():
        issues.append("LaTeX交付缺少选定源码: " + source.relative_to(root).as_posix())
    if not pdf.is_file():
        issues.append("LaTeX交付缺少选定PDF: " + pdf.relative_to(root).as_posix())
    if not report_path.is_file():
        issues.append("LaTeX交付缺少 compile_report")
    else:
        report = load_json_or_yaml(report_path)
        if not isinstance(report, Mapping):
            return ["compile_report 必须是映射"]
        if str(report.get("status", "")).lower() != "passed":
            issues.append("compile_report 未通过")
        if int(report.get("unresolved_references", 0) or 0) != 0:
            issues.append("compile_report 存在未解析引用")
        if int(report.get("unresolved_citations", 0) or 0) != 0:
            issues.append("compile_report 存在未解析文献引用")
        issues.extend(
            LATEX_DELIVERY.verify_compile_report(
                project=root, main=source, pdf=pdf, report=report
            )
        )
    return issues


def _docx_issues(root: Path, state: Mapping[str, Any]) -> list[str]:
    artifacts = state.get("artifacts") or {}
    declared = artifacts.get("docx") or []
    framework = state.get("paper_framework") or {}
    policy = framework.get("claim_consumption_policy") if isinstance(framework, Mapping) else None
    paper_source = policy.get("paper_source") if isinstance(policy, Mapping) else None
    pair = ((policy.get("protocol_version"), policy.get("mode"))
            if isinstance(policy, Mapping) else (None, None))
    selected = (paper_source.get("entrypoint")
                if (pair in PAPER.SELECTED_FORMATS
                    and isinstance(paper_source, Mapping)
                    and paper_source.get("format") == "docx") else None)
    if isinstance(selected, str):
        selected_path = (root / selected).resolve()
        if (not selected_path.is_relative_to(root.resolve())
                or selected_path.suffix.lower() != ".docx"):
            return ["选定DOCX载体路径无效"]
        issues = [] if selected_path.is_file() else ["DOCX交付缺少选定文件: " + selected]
        if declared and selected not in declared:
            issues.append("artifacts.docx未包含选定B2 paper_source")
        return issues
    files = [root / str(item) for item in declared] if declared else list((root / "draft_docx").glob("*.docx"))
    return [] if any(path.is_file() for path in files) else ["DOCX交付缺少真实.docx文件"]


def _submission_zip_issues(
    path: Path, require_matlab: bool = True, *, required_paths: Iterable[str] | None = None,
) -> list[str]:
    if not path.is_file():
        return ["缺少提交ZIP"]
    try:
        with zipfile.ZipFile(path) as archive:
            actual_names = [name for name in archive.namelist() if not name.endswith("/")]
            names = [name.lower() for name in actual_names]
    except Exception as exc:  # noqa: BLE001
        return [f"无法读取提交ZIP: {exc}"]
    issues: list[str] = []
    if not any(name.endswith(".pdf") for name in names):
        issues.append("提交ZIP缺少PDF")
    if required_paths is not None:
        for required in sorted(set(required_paths)):
            if required not in actual_names:
                issues.append(f"提交ZIP缺少当前必需文件: {required}")
    elif not any(name.endswith(".py") for name in names):
        issues.append("提交ZIP缺少Python代码")
    if not any(name.endswith(".xlsx") for name in names):
        issues.append("提交ZIP缺少结果工作簿")
    if require_matlab and not any(name.endswith(".m") for name in names):
        issues.append("提交ZIP缺少MATLAB脚本")
    return issues


def _formal_state_issues(required: set[str], state: Mapping[str, Any]) -> list[str]:
    issues: list[str] = []
    for name, entry in (state.get("subproblems") or {}).items():
        if not isinstance(entry, Mapping):
            continue
        if "result_quality_report" in required and entry.get("result_quality_status") != "passed":
            issues.append(f"{name}: 正式交付要求 result_quality_status=passed")
        if "result_analysis_report" in required:
            analysis_status = entry.get("result_analysis_status")
            if analysis_status not in {"passed", "not_required"}:
                issues.append(f"{name}: 正式交付要求 result_analysis_status=passed 或 not_required")
            elif analysis_status == "not_required" and not str(
                entry.get("result_analysis_requirement_reason") or ""
            ).strip():
                issues.append(
                    f"{name}: result_analysis_status=not_required必须提供非空result_analysis_requirement_reason"
                )
            if analysis_status == "not_required" and COMPARISON.required_ids(entry):
                issues.append(f"{name}: not_required不得跳过当前required比较检验")
        if required.intersection({"approved_figures", "docx_draft", "latex_source", "compiled_pdf", "validated_submission_package"}):
            if entry.get("artifacts_stale") is True:
                issues.append(f"{name}: 下游正式交付禁止使用 stale 结果")
    if required.intersection({"docx_draft", "latex_source", "compiled_pdf", "validated_submission_package"}):
        framework = state.get("paper_framework") or {}
        if _uses_fragment_stale(framework):
            stale = _stale_paper_fragment_ids(framework)
            if stale:
                issues.append(f"正式论文交付禁止使用 stale paper fragments: {stale}")
    return issues


def _preprocessing_artifact_issues(
    root: Path,
    required: set[str],
    state: Mapping[str, Any],
) -> list[str]:
    if preprocessing_decision(state) != "project_level":
        return []
    issues: list[str] = []
    preprocessing = state.get("preprocessing") or {}
    code = root / str(preprocessing.get("code") or "数据预处理/数据预处理.py")
    workbook = root / str(preprocessing.get("workbook") or "数据预处理/数据预处理结果.xlsx")
    matlab = root / "数据预处理/data_process.m"
    if "preprocessing_code" in required and not code.is_file():
        issues.append("project_level正式交付缺少数据预处理/数据预处理.py")
    if "preprocessing_workbook" in required:
        if not workbook.is_file():
            issues.append("project_level正式交付缺少数据预处理/数据预处理结果.xlsx")
        if preprocessing.get("status") != "accepted" or preprocessing.get("quality_status") != "passed":
            issues.append("project_level正式交付要求预处理工作簿accepted且预处理质量门passed")
    if "preprocessing_python_plot_script" in required:
        python_plot = root / "数据预处理/data_process.py"
        if not python_plot.is_file():
            issues.append("project_level Python图表交付缺少数据预处理/data_process.py")
        else:
            try:
                # Reuse the same AST-based Figure source parser as each qN_plot.py.
                # String searches also match comments and cannot detect a real title.
                has_title, workbook_refs, exports = PROJECT_SNAPSHOT._parse_python_plot(python_plot)
                if has_title:
                    issues.append("data_process.py正式论文图不得设置整体title/suptitle/set_title；图名由论文caption承担")
                if "数据预处理结果.xlsx" not in {Path(value).name for value in workbook_refs}:
                    issues.append("data_process.py必须引用已验收数据预处理结果.xlsx")
                blocked = PROJECT_SNAPSHOT.python_figure_forbidden_calls(python_plot)
                if blocked:
                    issues.append("data_process.py contains non-rendering computation/write calls: "
                                  + ", ".join(blocked))
                for value in exports:
                    exported = (python_plot.parent / value).resolve()
                    if not exported.is_relative_to(root.resolve()):
                        issues.append(f"data_process.py声明导出的图越出项目根目录: {value}")
                    elif not exported.is_file():
                        issues.append(f"data_process.py声明导出的图不存在: {value}")
            except (OSError, UnicodeError, SyntaxError, ValueError) as exc:
                issues.append(f"data_process.py不可解析: {exc}")
    if "preprocessing_matlab_script" in required:
        if not matlab.is_file():
            issues.append("project_level图表及论文交付缺少数据预处理/data_process.m")
        else:
            has_title, workbook_refs, exports = _parse_matlab(matlab)
            if has_title:
                issues.append("data_process.m正式论文图不得设置整体title或sgtitle；正式图名由LaTeX/DOCX caption承担")
            if "数据预处理结果.xlsx" not in {Path(item).name for item in workbook_refs}:
                issues.append("data_process.m必须读取数据预处理结果.xlsx")
            text = matlab.read_text(encoding="utf-8", errors="ignore")
            code_text = _matlab_executable_text(text)
            forbidden_matches = sorted({
                match.group(1).lower()
                for match in MATLAB_PREPROCESSING_FORBIDDEN_RE.finditer(code_text)
            })
            dispatch_matches = sorted({
                match.group(1).lower()
                for match in MATLAB_PREPROCESSING_FORBIDDEN_DISPATCH_RE.finditer(code_text)
            })
            handle_matches = sorted({
                match.group(1).lower()
                for match in MATLAB_PREPROCESSING_FORBIDDEN_HANDLE_RE.finditer(code_text)
            })
            if forbidden_matches:
                issues.append(
                    "data_process.m不得重新执行预处理、拟合或预测；检测到MATLAB调用: "
                    + ", ".join(forbidden_matches)
                )
            if dispatch_matches:
                issues.append(
                    "data_process.m不得使用可绕过绘图职责边界的动态调用: "
                    + ", ".join(dispatch_matches)
                )
            if handle_matches:
                issues.append(
                    "data_process.m不得持有被禁止预处理函数句柄: "
                    + ", ".join(handle_matches)
                )
            for item in exports:
                export_path = (matlab.parent / item).resolve()
                if not export_path.is_file():
                    shown = export_path.relative_to(root).as_posix() if export_path.is_relative_to(root) else export_path.as_posix()
                    issues.append(f"data_process.m声明导出的图不存在: {shown}")
    return issues


def _scope_artifact_issues(
    root: Path,
    scope: str,
    state: Mapping[str, Any],
    snapshots: Mapping[str, Mapping[str, Any]],
    output_contract: Mapping[str, Any],
    *,
    warnings: list[str] | None = None,
    paper_gate: Mapping[str, Any] | None = None,
) -> list[str]:
    required = set(stage_requirements(scope, output_contract, state))
    if (paper_gate and paper_gate.get("status") == "passed"
            and paper_gate.get("policy_protocol_version") == PAPER.CURRENT_FORMAT):
        if not paper_gate["figure_image_paths"]:
            required.discard("approved_figures")
        if not PAPER.has_preprocessing_figure(state):
            required.difference_update({"preprocessing_matlab_script", "preprocessing_python_plot_script"})
    issues = _formal_state_issues(required, state)
    issues.extend(_preprocessing_artifact_issues(root, required, state))
    if required.intersection({"python_code", "primary_code"}) and not all(snapshot.get("primary_code") for snapshot in snapshots.values()):
        issues.append("正式交付缺少标准主求解脚本")
    if "plot_scripts" in required:
        for key, snapshot in snapshots.items():
            if not snapshot.get("plot_script"):
                issues.append(f"{key}: 当前Python Figure交付缺少已选择的qN_plot.py")
    if "result_analysis_code" in required:
        for key, snapshot in snapshots.items():
            if not snapshot.get("result_analysis_code"):
                issues.append(f"{key}: 正式结果交付缺少独立结果深化分析脚本")
    if "solution_workbook" in required and not all(snapshot.get("solution_workbook") for snapshot in snapshots.values()):
        issues.append("结果交付缺少标准求解结果工作簿")
    if "result_quality_report" in required and not all(snapshot.get("result_quality_report") for snapshot in snapshots.values()):
        issues.append("结果交付缺少主结果质量报告")
    if "result_analysis_workbook" in required and not all(snapshot.get("result_analysis_workbook") for snapshot in snapshots.values()):
        issues.append("结果交付缺少标准结果深化分析工作簿")
    if "result_analysis_report" in required and not all(snapshot.get("result_analysis_report") for snapshot in snapshots.values()):
        issues.append("结果交付缺少结果深化分析报告或明确的not_required判定")
    if "approved_figures" in required:
        figure_issues, figure_warnings = _approved_figure_issues(root, state, snapshots)
        issues.extend(figure_issues)
        if warnings is not None:
            warnings.extend(figure_warnings)
    if "docx_draft" in required:
        issues.extend(_docx_issues(root, state))
    if required.intersection({"latex_source", "compiled_pdf", "compile_report"}):
        issues.extend(_compile_artifact_issues(root, state))
    if "validated_submission_package" in required:
        from submission_requirements import reproducibility_requirements

        artifacts = state.get("artifacts") or {}
        package = root / str(artifacts.get("submission_package") or "submission/submission.zip")
        package_paths, package_issues = reproducibility_requirements(root, state)
        issues.extend(package_issues)
        issues.extend(_submission_zip_issues(package, require_matlab=False, required_paths=package_paths))
    return issues


def _capture_sync_source(root: Path, read_set: dict[str, str | None], path: Path) -> None:
    """Bind a source before sync reads it; None also guards an expected absence."""
    relative = path.relative_to(root).as_posix()
    guarded = PROJECT_TX._guarded_path(root, relative)
    if os.path.lexists(guarded) and not guarded.is_file():
        raise PROJECT_TX.ReadSetConflictError(f"sync source is not a regular file: {relative}")
    digest = PROJECT_TX.sha256_file(guarded) if guarded.is_file() else None
    if relative in read_set and read_set[relative] != digest:
        raise PROJECT_TX.ReadSetConflictError(f"sync source changed during observation: {relative}")
    read_set[relative] = digest


def _formal_compile_paths(root: Path, state: Mapping[str, Any], scope: str, *,
                          figure_policy: bool = False,
                          allowed_external_graphics: Mapping[str, Path] | None = None) -> set[Path]:
    """Discover files read by the existing LaTeX compile proof."""
    artifacts = state.get("artifacts") or {}
    source, pdf, report = _latex_artifact_paths(root, state)
    paths = {source, pdf, report, source.with_suffix(".fls"), source.with_suffix(".log"),
             source.parent / "latex_audit_report.yaml"}
    if source.is_file() and (not figure_policy or allowed_external_graphics):
        snapshot_options = ({"project_root": root, "allowed_external_graphics": allowed_external_graphics}
                            if figure_policy else {})
        try:
            paths.update(LATEX_DELIVERY.source_bundle_files(source, **snapshot_options))
        except (OSError, ValueError, UnicodeError):
            pass  # The compile verifier and active formal gate report unsupported source syntax.
        try:
            recorded = LATEX_DELIVERY.recorded_input_snapshot(source, **snapshot_options)
        except (OSError, ValueError, UnicodeError):
            recorded = {}  # The existing compile verifier reports malformed recorder input.
        for row in recorded.get("actual_input_files", []):
            if isinstance(row, Mapping) and isinstance(row.get("path"), str):
                paths.add((root if figure_policy else source.parent) / row["path"])
    if report.is_file():
        compiled = load_json_or_yaml(report)
        if not isinstance(compiled, Mapping):
            compiled = {}
        for key, default in (("latex_audit_report", "latex_audit_report.yaml"),
                             ("log", source.with_suffix(".log").name)):
            relative = Path(str(compiled.get(key) or default))
            paths.add(relative if relative.is_absolute() else source.parent / relative)
    if scope == "submission":
        paths.add(root / str(artifacts.get("submission_package") or "submission/submission.zip"))
    for path in paths:
        _ = PROJECT_TX._guarded_path(root, path.relative_to(root).as_posix())
    return paths


def _capture_sync_question_sources(
    root: Path, name: str, entry: Mapping[str, Any], read_set: dict[str, str | None],
    *, state: Mapping[str, Any] | None = None,
) -> set[str]:
    """Capture registered numerical sources and standard observation candidates."""
    result_dir = _question_dir(root, name)
    number = question_number(name)
    for stage, field in (("primary", "code"), ("analysis", "result_analysis_code")):
        if number is not None:
            for filename in STAGE_CODE._names(name, stage).values():
                _capture_sync_source(root, read_set, root / f"{name}求解" / filename)
        relative = entry.get(field)
        if not isinstance(relative, str) or not relative:
            continue
        try:
            code = STAGE_CODE._relative_path(root, relative)
        except STAGE_CODE.StageCodeError:
            continue  # The normal snapshot reports invalid registered paths.
        _capture_sync_source(root, read_set, code)
        if not code.is_file():
            continue
        try:
            _, config = STAGE_CODE.parse_stage_config(code)
        except (OSError, ValueError, SyntaxError, TypeError):
            continue  # The normal snapshot reports invalid RUN_CONFIG.
        for item in config.get("code_dependencies", []) or []:
            if isinstance(item, Mapping) and isinstance(item.get("path"), str):
                try:
                    _capture_sync_source(root, read_set, STAGE_CODE._relative_path(root, item["path"]))
                except STAGE_CODE.StageCodeError:
                    pass
        try:
            declared_inputs = declared_role_paths(root, config, state or {})
        except ValueError:
            declared_inputs = []  # Snapshot observation reports the invalid shape; no current qualification.
        for relative_input in declared_inputs:
            if isinstance(relative_input, str):
                try:
                    _capture_sync_source(root, read_set, STAGE_CODE._relative_path(root, relative_input))
                except STAGE_CODE.StageCodeError:
                    pass
    for suffix in ("求解结果.xlsx", "结果深化分析.xlsx", "敏感性与鲁棒性结果.xlsx"):
        _capture_sync_source(root, read_set, result_dir / f"{name}{suffix}")
    for field in ("solution_workbook", "result_analysis_workbook"):
        relative = entry.get(field)
        if isinstance(relative, str) and relative:
            try:
                _capture_sync_source(root, read_set, STAGE_CODE._relative_path(root, relative))
            except STAGE_CODE.StageCodeError:
                pass
    plot = PLOT_BACKEND.resolve_question_script(
        root, state or {}, question_key(name), name, number or 0,
    ).path
    _capture_sync_source(root, read_set, plot)
    _capture_sync_source(root, read_set, result_dir / "figure_evidence.yaml")
    figures, _ = PROJECT_SNAPSHOT.scoped_figure_files(root, plot, entry)
    for figure in figures:
        _capture_sync_source(root, read_set, figure)
    return {figure.relative_to(root).as_posix() for figure in figures}


def _verify_sync_question_sources(
    snapshot: Mapping[str, Any], read_set: Mapping[str, str | None], figures: set[str],
) -> None:
    """Do not pair observations with an uncaptured or different source version."""
    if set(snapshot.get("figures", [])) != figures:
        raise PROJECT_TX.ReadSetConflictError("sync figure discovery changed during observation")
    observed: dict[str, str] = {}
    for stage in ("primary", "analysis"):
        row = (snapshot.get("solver_execution_observed") or {}).get(stage) or {}
        for source in row.get("files", []) or []:
            observed[source["path"]] = source["sha256"]
        for relative in ((row.get("inputs") or {}).get("paths") or []):
            if relative not in read_set:
                raise PROJECT_TX.ReadSetConflictError(f"sync input was not captured: {relative}")
    for field, digest_field in (
        ("primary_code", "primary_code_sha256"),
        ("result_analysis_code", "analysis_code_sha256"),
    ):
        if snapshot.get(field) and snapshot.get(digest_field):
            observed[snapshot[field]] = snapshot[digest_field]
    for field in ("solution_workbook", "result_analysis_workbook", "matlab_script", "plot_script"):
        relative = snapshot.get(field)
        if relative and (digest := (snapshot.get("artifact_hashes") or {}).get(field)):
            observed[relative] = digest
    observed.update(snapshot.get("individual_figure_hashes") or {})
    for relative, digest in observed.items():
        if relative not in read_set or read_set[relative] != digest:
            raise PROJECT_TX.ReadSetConflictError(f"sync observation differs from captured source: {relative}")


def _mechanism_exports_in_validated_bundle(
    root: Path, state: Mapping[str, Any], question: str, exports: set[str],
    observed: dict[str, str | None],
) -> set[str]:
    """Check alternate export bytes against the question's pre-existing approved bundle."""
    entry = state["subproblems"][question]
    expected = (entry.get("validated_artifact_hashes") or {}).get("figure_bundle")
    current = (entry.get("artifact_hashes") or {}).get("figure_bundle")
    if (not expected or (current and current != expected) or entry.get("artifacts_stale")
            or "figure_bundle" in (entry.get("stale_layers") or [])):
        return set()
    script = PLOT_BACKEND.resolve_question_script(
        root, state, question, STAGE_CODE.question_name(question), STAGE_CODE.question_number(question) or 0,
    ).path
    _capture_sync_source(root, observed, script)
    paths, issues = PROJECT_SNAPSHOT.scoped_figure_files(root, script, entry)
    names = [path.relative_to(root).as_posix() for path in paths]
    approved = set((state.get("artifacts") or {}).get("approved_figures") or [])
    candidates = exports.intersection(names)
    if issues or not candidates or not set(names).issubset(approved):
        return set()
    for path in paths:
        _capture_sync_source(root, observed, path)
    if (paths, issues) != PROJECT_SNAPSHOT.scoped_figure_files(root, script, entry):
        raise PROJECT_TX.ReadSetConflictError("mechanism Figure bundle discovery changed")
    bundle = ARTIFACT_FINGERPRINT.combined_hash_from_entries(
        (name, observed[name]) for name in names
    )
    return candidates if bundle == expected else set()


def inspect_mechanism_delivery(
    root: Path, snapshot, output_contract, *, write_requested: bool, mechanism_spec: str | None = None,
    mechanism_question: str | None = None,
) -> dict[str, Any]:
    """Recheck existing nonnumerical draw.io evidence without numeric discovery.

    This scope never writes or promotes approval. Numerical Figure dependencies
    must use the ordinary figures scope, even when their source is a draw.io file.
    """
    from generate_mechanism_drawio import validate_spec
    from validate_drawio_figure import validate_drawio_bytes, _preview_format_is_valid

    state = snapshot.payload()
    observed = {PROJECT_TX.STATE_RELATIVE_PATH: snapshot.describe()["sha256"]}
    issues = contract_preflight_issues(
        root, "mechanism", root / PROJECT_TX.STATE_RELATIVE_PATH,
        root / "模型论文框架.md", output_contract,
    )
    def read(relative):
        path = PROJECT_TX._guarded_path(root, relative)
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if relative in observed and observed[relative] != digest:
            raise PROJECT_TX.ReadSetConflictError("mechanism source changed: " + relative)
        observed[relative] = digest
        return raw

    read("模型论文框架.md")
    def selected_specs():
        if mechanism_spec is None:
            return sorted(root.glob("figures/source/*.mechanism.yaml"))
        if not isinstance(mechanism_spec, str) or not re.fullmatch(
            r"figures/source/[^/\\:]+\.mechanism\.yaml", mechanism_spec,
        ):
            raise ValueError("mechanism_spec must name one project-relative figures/source/*.mechanism.yaml")
        selected = PROJECT_TX._guarded_path(root, mechanism_spec)
        return [selected] if selected.is_file() else []

    specs = selected_specs()
    if not specs:
        issues.append(f"mechanism交付缺少{mechanism_spec or 'figures/source/*.mechanism.yaml'}")
    approved = set((state.get("artifacts") or {}).get("approved_figures") or [])
    evidence_required = []
    for path in specs:
        relative = path.relative_to(root).as_posix()
        try:
            spec = validate_spec(yaml.safe_load(read(relative)))
            if spec["semantic_anchors"]["result_evidence"]:
                raise ValueError("数值证据机理图须使用figures scope，不可豁免accepted工作簿")
            question = spec["question_id"]
            if mechanism_question is not None and question != mechanism_question:
                raise ValueError(f"机理图 Spec 声明 {question}，本次交付要求 {mechanism_question}")
            hydration = RUNTIME_ASSURANCE.hydrate_project_context(root, question, state_snapshot=snapshot)
            if "locked_model_spec" not in hydration["verified_artifacts"]:
                raise ValueError(f"{question}: mechanism要求current已批准模型身份")
            artifact = spec["artifact"]
            if artifact["spec_source"] != relative:
                raise ValueError("mechanism spec_source不匹配当前文件")
            xml = read(artifact["editable_source"])
            if artifact.get("preview"):
                preview_raw = read(artifact["preview"])
                if hashlib.sha256(preview_raw).hexdigest() != artifact.get("preview_sha256"):
                    raise ValueError("mechanism预览hash不匹配当前已审查预览")
            for item in validate_drawio_bytes(xml, spec=spec, spec_path=path):
                if item.severity in {"blocking", "review_required"}:
                    issues.append(f"{relative}: {item.code}: {item.message}")
            if not all(artifact.get(key) for key in ("spec_sha256", "drawio_sha256", "preview", "preview_sha256")):
                raise ValueError("mechanism交付要求当前spec/drawio/preview身份和真实预览")
            if not artifact["final_exports"]:
                raise ValueError("mechanism正式交付缺少实际final_exports")
            alternate = set()
            for exported in artifact["final_exports"]:
                raw = read(exported)
                if exported not in approved or not _preview_format_is_valid(root / exported, raw):
                    raise ValueError("mechanism导出必须为当前approved_figures中的真实图片: " + exported)
                if observed[exported] != artifact["preview_sha256"]:
                    alternate.add(exported)
            if alternate:
                alternate -= _mechanism_exports_in_validated_bundle(root, state, question, alternate, observed)
            if alternate:
                evidence_required.extend(sorted(alternate))
                issues.append(f"{question}: 正式导出与已审查预览不同，缺少匹配的已验证图表文件哈希: "
                              + ", ".join(sorted(alternate)))
        except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
            issues.append(f"{relative}: {exc}")
    if specs != selected_specs():
        raise PROJECT_TX.ReadSetConflictError("mechanism source discovery changed")
    snapshot.assert_current()
    PROJECT_TX._check_read_set(root, observed)
    return {"status": "failed" if issues else "passed", "delivery_scope": "mechanism",
            "formal_delivery_scope": True, "issues": issues, "warnings": [],
            "write_requested": write_requested, "write": False, "write_performed": False,
            **({"mechanism_spec": mechanism_spec} if mechanism_spec is not None else {}),
            **({"mechanism_question": mechanism_question} if mechanism_question is not None else {}),
            **({"export_evidence_required": sorted(set(evidence_required))} if evidence_required else {}),
            "observed_sources": observed, "semantic_visual_review": "not_assessed_by_machine"}


QUESTION_SYNC_SCOPES = frozenset({"design", "code", "results", "figures"})


def _question_sync_selection(
    state: Mapping[str, Any], target: str, scope: str,
) -> tuple[list[str], dict[str, list[str]], list[str]]:
    """Return exact numerical snapshot closure and typed non-numeric evidence roles.

    The State graph is observed whole.  Only result dependencies need upstream
    *numerical* snapshots: model-only dependencies need current SIB/approval
    evidence, and parameter/data dependencies use their own established source
    contracts.  The State Transition Authority later propagates stale on the
    original full graph, never on this selection.
    """
    if not isinstance(target, str) or not re.fullmatch(r"Q[1-9][0-9]*", target):
        raise ValueError(f"question-scoped sync requires a canonical Qn: {target!r}")
    if scope not in QUESTION_SYNC_SCOPES:
        raise ValueError(f"{scope}: explicit Qn sync is not allowed for global/final/mechanism scope")
    requirements = state.get("requirements")
    entries = state.get("subproblems") or {}
    if not isinstance(entries, Mapping) or target not in entries:
        raise ValueError(f"{target}: question is not registered in the current State")
    # Presence of "requirements" alone is not evidence of a complete Qn
    # roster: historical projects can have total=0 or only Q1 registered.
    # Do not infer Q2/Q3 readiness from such incomplete metadata. Preserve
    # unrelated non-Q task markers; compare only canonical Qn entries.
    if not isinstance(requirements, Mapping):
        raise ValueError("question-scoped sync requires a complete registered requirements roster")
    completed, pending = requirements.get("completed"), requirements.get("pending")
    declared = (
        [*completed, *pending]
        if isinstance(completed, list) and isinstance(pending, list) else None
    )
    if (declared is None or not all(isinstance(name, str) for name in declared)
            or isinstance(requirements.get("total"), bool)
            or not isinstance(requirements.get("total"), int)
            or requirements["total"] != len(set(declared))
            or len(declared) != len(set(declared))
            or {name for name in declared if re.fullmatch(r"Q[1-9][0-9]*", name)}
            != set(entries)):
        raise ValueError("question-scoped sync requires a complete registered requirements roster")
    # A malformed unrelated entry must be identified by whole-State Schema,
    # not allowed to cause TypeError during the scoped dependency traversal.
    safe_graph = {
        name: {"depends_on": row.get("depends_on", [])
               if isinstance(row, Mapping) and isinstance(row.get("depends_on", []), list)
               else []}
        for name, row in entries.items()
    }
    incoming: dict[str, list[dict[str, Any]]] = {}
    for edge in STATE_TRANSITIONS.dependency_edges(safe_graph):
        incoming.setdefault(edge["target"], []).append(edge)
    numeric = {target}
    evidence: dict[str, set[str]] = {}
    visited: set[tuple[str, str]] = set()
    active_edges: dict[str, list[dict[str, str]]] = {}
    pending = [(target, "numeric")]
    issues: list[str] = []
    while pending:
        current, mode = pending.pop()
        if (current, mode) in visited:
            continue
        visited.add((current, mode))
        for edge in incoming.get(current, ()):
            source, kind = edge["source"], edge["kind"]
            if source not in entries:
                issues.append(f"{current}: dependency {source}/{kind} is not registered")
                continue
            if kind == "result" and mode == "numeric":
                numeric.add(source)
                pending.append((source, "numeric"))
                active_edges.setdefault(current, []).append({"question": source, "kind": kind})
            elif kind == "model":
                if source not in numeric:
                    evidence.setdefault(source, set()).add("model")
                pending.append((source, "model"))
                active_edges.setdefault(current, []).append({"question": source, "kind": kind})
            elif kind in {"parameter", "data"} and mode in {"numeric", kind}:
                if source not in numeric:
                    evidence.setdefault(source, set()).add(kind)
                pending.append((source, kind))
                active_edges.setdefault(current, []).append({"question": source, "kind": kind})
            elif kind == "legacy_untyped":
                evidence.setdefault(source, set()).add("legacy_untyped")
                issues.append(f"{current}: {source}/legacy_untyped requires dependency type review")
    for q in numeric:
        evidence.pop(q, None)
    # Cycle diagnostics must use actually traversed typed edges. A model-only
    # edge must not be blocked by an independent result cycle behind that model.
    active_graph = {
        name: {"depends_on": active_edges.get(name, [])}
        for name in {target, *active_edges, *(row["question"] for rows in active_edges.values() for row in rows)}
    }
    for cycle in STATE_TRANSITIONS.dependency_cycles(active_graph):
        issues.append(f"{target}: dependency cycle requires joint-model review: {cycle}")
    return (
        sorted(numeric, key=lambda q: int(q[1:])),
        {q: sorted(evidence[q]) for q in sorted(evidence, key=lambda q: int(q[1:]))},
        list(dict.fromkeys(issues)),
    )


def synchronize(
    project_root: Path,
    *,
    write: bool = False,
    strict: bool = False,
    delivery_scope: str | None = None,
    question: str | None = None,
    mechanism_spec: str | None = None,
    mechanism_question: str | None = None,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    output_contract_path: Path = DEFAULT_OUTPUT_CONTRACT_PATH,
) -> dict[str, Any]:
    if question is not None and (delivery_scope == "mechanism" or mechanism_spec is not None
                                 or mechanism_question is not None):
        raise ValueError("question-scoped sync does not apply to the independent mechanism scope")
    if mechanism_spec is not None and delivery_scope != "mechanism":
        raise ValueError("mechanism_spec requires explicit mechanism delivery scope")
    if mechanism_question is not None and (mechanism_spec is None or not isinstance(mechanism_question, str)
                                           or not re.fullmatch(r"Q[1-9][0-9]*", mechanism_question)):
        raise ValueError("mechanism_question must be a canonical Q number with an explicit mechanism_spec")
    root = Path(project_root).resolve()
    state_path = root / "state/project_state.yaml"
    framework_path = root / "模型论文框架.md"
    state_snapshot = RUNTIME_ASSURANCE.ProjectStateSnapshot.capture(root)
    state = state_snapshot.payload()
    state_present = state_snapshot.raw is not None
    base_generation = state_snapshot.describe()["state_generation"]
    sync_read_set = None
    if write and state_present:
        sync_read_set = {PROJECT_TX.STATE_RELATIVE_PATH: state_snapshot.describe()["sha256"]}
        for relative in ("模型论文框架.md", "sync_report.yaml"):
            path = PROJECT_TX._guarded_path(root, relative)
            sync_read_set[relative] = PROJECT_TX.sha256_file(path) if path.is_file() else None
        history = (state.get("execution") or {}).get("backend_migration_history") or []
        if isinstance(history, list):
            for item in history:
                if not isinstance(item, Mapping):
                    continue
                for field, pattern in (("manifest", _HISTORY_MANIFEST), ("report", _HISTORY_REPORT)):
                    relative = item.get(field)
                    if isinstance(relative, str) and pattern.fullmatch(relative):
                        _capture_sync_source(root, sync_read_set, root / relative)
    schema = load_yaml(Path(schema_path))
    output_contract = load_yaml(Path(output_contract_path))
    if delivery_scope == "mechanism":
        return inspect_mechanism_delivery(root, state_snapshot, output_contract, write_requested=write,
                                          mechanism_spec=mechanism_spec, mechanism_question=mechanism_question)
    phase = str((state.get("project") or {}).get("current_phase", "model_design"))
    explicit_delivery_scope = delivery_scope is not None
    scope = delivery_scope or PHASE_SCOPE.get(phase, "design")
    if scope not in {"design", "code", "results", "figures", "docx", "latex", "submission"}:
        raise ValueError(f"未知delivery scope: {scope}")
    scoped = question is not None
    observed_qids, semantic_qids, scope_issues = (
        _question_sync_selection(state, question, scope) if scoped else ([], {}, [])
    )
    if (scoped and phase == "data_preprocessing"
            and (state.get("preprocessing") or {}).get("decision") == "project_level"):
        raise ValueError("project_level preprocessing must synchronize globally, not with --question")
    original_scoped_state = deepcopy(state) if scoped and write else None

    issues: list[str] = list(scope_issues)
    warnings: list[str] = []
    # A malformed or unknown dependency must not be normalized into a write
    # authorization; all question-scoped State writes require the GLOBAL schema.
    policy_error = bool(scope_issues)
    if scoped and state_present:
        current_state_schema = load_yaml(SKILL_ROOT / "core/project_state.schema.yaml")
        if not Draft202012Validator(current_state_schema).is_valid(state):
            policy_error = True
            issues.append("global State Schema is invalid; scoped sync cannot mutate this project")
    claim_projection_write = False
    claim_propagate = False
    claim_ids: list[str] = []
    claim_rejection_events: list[dict[str, str]] = []
    claim_rejection_reports: list[dict[str, Any]] = []
    claim_stale_fragments: list[str] = []
    claim_framework_text: str | None = None
    claim_text_gate: dict[str, Any] | None = None
    review_receipt_policy_present = "review_receipt_policy" in state
    requested_write = write
    review_receipt_gate: dict[str, Any] | None = None
    if explicit_delivery_scope and scope == "submission" and review_receipt_policy_present:
        import review_receipt_consumption as REVIEW_CONSUMPTION

        review_receipt_gate = REVIEW_CONSUMPTION.evaluate_gate(
            root, gate="final_review_and_delivery",
        )
        # Final review follows an earlier sync. Replaying submission checks may
        # inspect the existing receipt, but must not rewrite a file it reviewed.
        if review_receipt_gate["status"] != "not_assessed":
            write = False
    initial_framework = state.get("paper_framework") or {}
    selected_policy = (initial_framework.get("claim_consumption_policy")
                       if isinstance(initial_framework, Mapping) else None)
    selected_pair = ((selected_policy.get("protocol_version"), selected_policy.get("mode"))
                     if isinstance(selected_policy, Mapping) else (None, None))
    selected_paper_source = (selected_policy.get("paper_source")
                             if isinstance(selected_policy, Mapping) else None)
    selected_paper_format = (selected_paper_source.get("format")
                             if isinstance(selected_paper_source, Mapping) else None)
    selected_carrier_policy = selected_pair in PAPER.SELECTED_FORMATS
    if issue := PAPER.current_issue(state, required=explicit_delivery_scope and scope in {"docx", "latex", "submission"}):
        policy_error = True
        issues.append(issue)
    selected_scope_mismatch = bool(
        selected_carrier_policy and scope in {"docx", "latex"}
        and selected_paper_format in {"docx", "latex"}
        and scope != selected_paper_format
    )
    if selected_scope_mismatch:
        issues.append(
            f"delivery scope {scope} conflicts with selected B2 paper_source format "
            f"{selected_paper_format}"
        )
    formal_scope_policy_present = (
        explicit_delivery_scope and scope in {"docx", "latex", "submission"}
        and isinstance(initial_framework, Mapping)
        and "claim_consumption_policy" in initial_framework
    )
    claim_text_gate_requested = (
        formal_scope_policy_present and isinstance(selected_policy, Mapping)
        and (selected_policy.get("protocol_version") in {"1.2.0", "1.3.0", "1.4.0", "1.5.0", PAPER.CURRENT_FORMAT}
             or selected_policy.get("mode") in {"enforce_latex_text", "enforce_latex_text_and_figure_chain",
                                                "enforce_selected_paper_claim_chain"})
        and ((selected_carrier_policy and scope in {"docx", "latex", "submission"})
             or (not selected_carrier_policy and scope in {"latex", "submission"}))
    )
    figure_policy_requested = (
        claim_text_gate_requested and isinstance(selected_policy, Mapping)
        and (selected_policy.get("protocol_version") in {"1.3.0", "1.4.0", "1.5.0", PAPER.CURRENT_FORMAT}
             or selected_policy.get("mode") in {"enforce_latex_text_and_figure_chain",
                                                "enforce_selected_paper_claim_chain"})
    )
    docx_paper_gate_requested = bool(
        claim_text_gate_requested and selected_carrier_policy and selected_paper_format == "docx")
    claim_original_state = deepcopy(state) if write and claim_text_gate_requested else None
    claim_policy_present = (write and state_present and isinstance(initial_framework, Mapping)
                            and "claim_consumption_policy" in initial_framework)
    if claim_policy_present:
        # `schema_path` above is the workbook schema; this policy uses the State schema.
        claim_schema = load_yaml(SKILL_ROOT / "core/project_state.schema.yaml")
        policy_issues = _claim_policy_issues(initial_framework, claim_schema)
        if policy_issues:
            policy_error = True
            issues.extend(policy_issues)
        else:
            policy = initial_framework["claim_consumption_policy"]
            claim_projection_write = True
            claim_propagate = PAPER.policy_pair(policy) in {
                ("1.1.0", "propagate"), ("1.2.0", "enforce_latex_text"),
                ("1.3.0", "enforce_latex_text_and_figure_chain"),
                ("1.4.0", "enforce_latex_text_and_figure_chain"),
                ("1.5.0", "enforce_selected_paper_claim_chain"), PAPER.CURRENT,
            }
            try:
                if not framework_path.is_file():
                    raise ValueError("claim policy requires 模型论文框架.md")
                claim_framework_text = _read_framework_exact(framework_path)
                if claim_framework_text.startswith("\ufeff"):
                    raise ValueError("UTF-8 BOM in Framework is unsupported for claim policy writes")
                recorded_hash = initial_framework.get("sha256")
                if recorded_hash and (not isinstance(recorded_hash, str)
                                      or recorded_hash.lower() != sha256_text(claim_framework_text)):
                    raise ValueError("paper_framework.sha256 does not match 模型论文框架.md")
                import claim_consumption as CLAIM_CONSUMPTION
                CLAIM_CONSUMPTION._check_projection(initial_framework, claim_framework_text)
                if claim_propagate:
                    structured_rejection = (
                        PAPER.policy_pair(policy) in {
                            ("1.4.0", "enforce_latex_text_and_figure_chain"),
                            ("1.5.0", "enforce_selected_paper_claim_chain"), PAPER.CURRENT,
                        }
                    )
                    claim_ids, claim_rejection_events = _current_claim_actions(
                        state, claim_schema, structured_rejection=structured_rejection,
                    )
            except (ValueError, KeyError, TypeError, UnicodeError) as exc:
                policy_error = True
                issues.append(f"claim policy projection: {exc}")
    elif formal_scope_policy_present:
        claim_schema = load_yaml(SKILL_ROOT / "core/project_state.schema.yaml")
        policy_issues = _claim_policy_issues(initial_framework, claim_schema)
        if policy_issues:
            policy_error = True
            issues.extend(policy_issues)
    try:
        project_backend = STAGE_CODE.current_project_backend(
            state, required=(explicit_delivery_scope or write) and scope in {
                "code", "results", "figures", "docx", "latex", "submission",
            } and phase != "data_preprocessing",
        )
    except STAGE_CODE.StageCodeError as exc:
        project_backend = None
        policy_error = True
        issues.append(f"项目数值后端: {exc}")
    raw_files, raw_mode, data_issues, data_warnings = data_source_files(root, state)
    issues.extend(data_issues)
    warnings.extend(data_warnings)
    if sync_read_set is not None:
        for source in raw_files:
            _capture_sync_source(root, sync_read_set, source)
        preprocessing = state.get("preprocessing") or {}
        if preprocessing.get("decision") == "project_level":
            relative = preprocessing.get("workbook") or "数据预处理/数据预处理结果.xlsx"
            try:
                _capture_sync_source(root, sync_read_set, STAGE_CODE._relative_path(root, relative))
            except STAGE_CODE.StageCodeError:
                pass  # The normal preflight reports an invalid workbook path.
    data_hash, data_mode, active_warnings = active_data_hash(root, state, raw_files, raw_mode)
    warnings.extend(active_warnings)

    decision = preprocessing_decision(state)
    if state.get("data") and decision is None:
        warnings.append("项目含数据但尚未锁定preprocessing.decision；重新进入模型设计/求解前必须补齐")

    conformance_read_set: dict[str, Any] = {"project": {}, "skill": {}}
    snapshots: dict[str, dict[str, Any]] = {}
    subproblems = state.get("subproblems") or {}
    # Do not discover unrelated directories merely to qualify this Qn. Only
    # explicitly relevant result ancestors need full numerical snapshots.
    question_names = (
        [chinese_question_name(q) for q in observed_qids]
        if scoped else _question_names(root, state)
    )
    upstream_question_evidence: dict[str, dict[str, Any]] = {}
    if scoped:
        for name, roles in semantic_qids.items():
            record: dict[str, Any] = {"dependency_kinds": roles}
            if {"model", "parameter"}.intersection(roles):
                # The existing Model Approval Authority examines current SIB
                # and activated challenge receipts without opening upstream
                # numerical workbooks/plotting files for model-only edges.
                from validate_model_approval import validate_state as validate_model_state
                try:
                    observed_issues = validate_model_state(
                        state_path, [name], project_root=root,
                    )
                except (ValueError, TypeError, OSError) as exc:
                    observed_issues = [f"{name}: current upstream model cannot be inspected: {exc}"]
                record["model_approval_issues"] = observed_issues
            if "data" in roles:
                # Dataset/preprocessing identities are observed by the global
                # data_source_files / active_data_hash branch above; do not
                # accidentally make a data-only edge depend on numerical runs.
                record["source_kind"] = "project_data_identity"
            if "legacy_untyped" in roles:
                record["dependency_kind_status"] = "unresolved"
            upstream_question_evidence[name] = record
    for chinese_name in question_names:
        key = question_key(chinese_name)
        entry = subproblems.get(key) or subproblems.get(chinese_name) or {}
        captured_figures = (
            _capture_sync_question_sources(root, chinese_name, entry, sync_read_set, state=state)
            if sync_read_set is not None else set()
        )
        snapshot = _snapshot_question(
            root, chinese_name, entry, schema, data_hash,
            scope if explicit_delivery_scope else None,
            state=state, project_backend=project_backend,
        )
        accepted_result_source_drift: list[str] = []
        readonly_cleanup = (
            EXECUTION_PROVENANCE.is_read_only_result_scope(scope)
            and EXECUTION_PROVENANCE.is_cleanup_phase(phase)
        )
        if readonly_cleanup:
            for stage in ("primary", "analysis"):
                observed_stage = (snapshot.get("solver_execution_observed") or {}).get(stage, {})
                source_drift = (
                    EXECUTION_PROVENANCE.current_source_differs_from_accepted(
                        entry, stage,
                        observed_bundle=observed_stage.get("bundle_sha256"),
                        observed_entry_sha256=observed_stage.get("entry_sha256"),
                    )
                    or bool(observed_stage.get("provenance_warnings"))
                )
                if not source_drift or not EXECUTION_PROVENANCE.can_consume_accepted_result(entry, stage):
                    continue
                accepted_issues, accepted_warnings = EXECUTION_PROVENANCE.accepted_result_issues(
                    root, state, entry, stage,
                )
                if accepted_issues:
                    continue
                accepted_result_source_drift.append(stage)
                snapshot["warnings"].append(
                    f"{stage}: 保留原accepted执行身份并只读消费原工作簿；当前源码变化不被视为新执行"
                )
                snapshot["warnings"].extend(accepted_warnings)
        snapshot["accepted_result_source_drift"] = accepted_result_source_drift
        if CONFORMANCE.present(entry):
            snapshot["conformance_observed"] = {}
            for stage in CONFORMANCE.STAGES:
                slot = (entry.get("solver_execution") or {}).get(stage, {})
                if stage in accepted_result_source_drift:
                    boundary = "accepted_result"
                else:
                    boundary = ("current" if entry.get(f"{stage}_execution_status") == "accepted"
                                else "receipt" if slot.get(CONFORMANCE.DELIVERY) or slot.get("bundle_sha256") else "delivery")
                check = CONFORMANCE.inspect_gate(root, state, key, stage, boundary=boundary)
                if check["enabled"]:
                    snapshot["conformance_observed"][stage] = {
                        "status": check["status"], "issues": check["issues"],
                        "structure_status": check.get("structure_status", "not_assessed")}
                    snapshot["issues"].extend(check["issues"])
                    CONFORMANCE.merge_read_sets(conformance_read_set, check["observed_sources"])
            if sync_read_set is not None:
                for relative, digest in conformance_read_set["project"].items():
                    if relative in sync_read_set and sync_read_set[relative] != digest:
                        raise PROJECT_TX.ReadSetConflictError("conformance sync read-set conflict: " + relative)
                    sync_read_set[relative] = digest
        # A strict/unchanged project must not read an unrelated legacy analysis
        # workbook merely to choose its comparison gate.
        accepted_analysis_issues = ["not a read-only provenance transition"]
        if readonly_cleanup and "analysis" in accepted_result_source_drift:
            accepted_analysis_issues, _ = EXECUTION_PROVENANCE.accepted_result_issues(
                root, state, entry, "analysis",
            )
        if (readonly_cleanup and "analysis" in accepted_result_source_drift
                and not accepted_analysis_issues
                and EXECUTION_PROVENANCE.can_consume_accepted_result(entry, "analysis")):
            comparison_boundary = "accepted_result"
        else:
            comparison_boundary = (("current" if scope in {"figures", "docx", "latex", "submission"} else "receipt")
                                   if entry.get("analysis_execution_status") == "accepted"
                                   else "delivery" if entry.get("result_analysis_code") else "plan")
        comparison = COMPARISON.inspect_gate(root, state, key, boundary=comparison_boundary)
        if comparison["enabled"]:
            snapshot["analysis_comparison_observed"] = {
                "plan_sha256": comparison.get("plan_sha256"),
                "scope_sha256": comparison.get("scope_sha256"),
                "plan_issues": comparison["plan_issues"], "issues": comparison["issues"],
            }
            snapshot["issues"].extend(comparison["issues"])
            CONFORMANCE.merge_read_sets(conformance_read_set, comparison["observed_sources"])
            if sync_read_set is not None:
                for relative, digest in comparison["observed_sources"]["project"].items():
                    if relative in sync_read_set and sync_read_set[relative] != digest:
                        raise PROJECT_TX.ReadSetConflictError("comparison sync read-set conflict: " + relative)
                    sync_read_set[relative] = digest
            if not comparison["issues"] and comparison_boundary in {"receipt", "current"}:
                for rejection in COMPARISON.rejection_events(entry):
                    record = {"question": key, **rejection}
                    if not any(row["question"] == key and row["disposition_id"] == record["disposition_id"]
                               for row in claim_rejection_events):
                        claim_rejection_events.append(record)
        if sync_read_set is not None:
            _verify_sync_question_sources(snapshot, sync_read_set, captured_figures)
        snapshots[key] = snapshot
        issues.extend(f"{key}: {item}" for item in snapshot["issues"])
        warnings.extend(f"{key}: {item}" for item in snapshot["warnings"])
    target_snapshots = (
        {question: snapshots[question]} if scoped and question in snapshots
        else snapshots
    )
    if explicit_delivery_scope and scope in {"results", "figures", "docx"} and not target_snapshots:
        issues.append("未发现任何小问结果目录或项目状态")
    stale_questions: list[str] = []
    stale_fragments: list[str] = []
    transition_reports: list[dict[str, Any]] = []
    transition_state = state if write else deepcopy(state)
    if state_present and not policy_error:
        for snapshot in snapshots.values():
            stale, reports = _apply_snapshot_to_state(
                root, transition_state, snapshot,
                delivery_scope=scope,
                current_phase=str(((transition_state.get("project") or {}).get("current_phase", ""))),
            )
            transition_reports.extend(reports)
            snapshot_question = str(snapshot["key"])
            comparison_entry = (transition_state.get("subproblems") or {}).get(snapshot_question, {})
            if COMPARISON.present(comparison_entry):
                closure = COMPARISON.action_fragment_closure(transition_state, comparison_entry)
                changed = STATE_TRANSITIONS.mark_claim_fragments_stale(
                    transition_state, snapshot_question, closure["fragment_ids"],
                )
                claim_stale_fragments.extend(changed)
            if stale:
                stale_questions.append(str(snapshot["key"]))
        for rejection in claim_rejection_events:
            transition = STATE_TRANSITIONS.apply_transition(
                transition_state,
                event=rejection["event"],
                source_question=rejection["question"],
                contract=STATE_TRANSITION_CONTRACT,
            )
            transition["disposition_id"] = rejection["disposition_id"]
            claim_rejection_reports.append(transition)
            transition_reports.append(transition)
        merged_transitions = STATE_TRANSITIONS.merge_transition_reports(transition_reports)
        stale_questions.extend(merged_transitions["affected_questions"])
        dependency_cycles = (
            merged_transitions["dependency_cycles"]
            or STATE_TRANSITIONS.dependency_cycles(transition_state.get("subproblems", {}) or {})
        )
        if dependency_cycles:
            warnings.append("检测到跨问依赖环: " + "; ".join(dependency_cycles))
    else:
        dependency_cycles = []

    framework_text_for_write: str | None = None
    if state_present:
        any_stale = any(
            bool(entry.get("artifacts_stale"))
            for entry in (transition_state.get("subproblems") or {}).values()
            if isinstance(entry, Mapping)
        )
        framework = transition_state.setdefault("paper_framework", {})
        if claim_policy_present and policy_error:
            header_stale = False  # An invalid opt-in policy cannot enter either stale writer.
        elif _uses_fragment_stale(framework):
            stale_fragments = _mark_paper_fragments_stale(framework, set(stale_questions))
            if claim_propagate and not policy_error:
                try:
                    claim_closure = set(STATE_TRANSITIONS.claim_fragment_stale_closure(
                        framework.get("paper_fragments", []), claim_ids,
                    ))
                    for fragment in framework["paper_fragments"]:
                        if fragment["id"] in claim_closure and fragment["status"] == "current":
                            fragment["status"] = "stale"
                            claim_stale_fragments.append(fragment["id"])
                    claim_stale_fragments.sort()
                except ValueError as exc:
                    policy_error = True
                    issues.append(f"claim stale propagation: {exc}")
            if claim_projection_write and not policy_error:
                stale_fragments = _stale_paper_fragment_ids(framework)
            framework["sync_status"] = "current"
            header_stale = False
        else:
            framework["sync_status"] = "stale" if any_stale else "current"
            header_stale = any_stale
    if not claim_projection_write and not (claim_policy_present and policy_error):
        issues.extend(contract_preflight_issues(
            root, scope, state_path, framework_path, output_contract,
            candidate_state=transition_state, question_scope=observed_qids if scoped else None,
        ))
    formal_compile_read_set: dict[str, str | None] | None = None
    formal_compile_paths: set[Path] | None = None
    figure_graphics: dict[str, Path] | None = None
    if claim_text_gate_requested:
        import claim_consumption as CLAIM_CONSUMPTION

        claim_text_gate = (
            CLAIM_CONSUMPTION.formal_paper_gate(root) if selected_carrier_policy else
            CLAIM_CONSUMPTION.formal_figure_gate(root) if figure_policy_requested else
            CLAIM_CONSUMPTION.formal_text_gate(root)
        )
        CONFORMANCE.merge_read_sets(conformance_read_set, claim_text_gate["observed_sources"])
        if sync_read_set is not None:
            for relative, digest in claim_text_gate["observed_sources"]["project"].items():
                if relative in sync_read_set and sync_read_set[relative] != digest:
                    raise PROJECT_TX.ReadSetConflictError("claim formal gate sync read-set conflict: " + relative)
                sync_read_set[relative] = digest
        if figure_policy_requested and claim_text_gate["status"] == "passed":
            figure_graphics = {
                row["image_token"]: root / row["image_path"]
                for row in claim_text_gate["figure_graphic_bindings"]
            }
        if not docx_paper_gate_requested and not selected_scope_mismatch:
            formal_compile_paths = _formal_compile_paths(
                root, transition_state, scope, figure_policy=figure_policy_requested,
                allowed_external_graphics=figure_graphics,
            )
            formal_compile_read_set = {}
            for path in sorted(formal_compile_paths):
                _capture_sync_source(root, formal_compile_read_set, path)
            if sync_read_set is not None:
                for relative, digest in formal_compile_read_set.items():
                    if relative in sync_read_set and sync_read_set[relative] != digest:
                        raise PROJECT_TX.ReadSetConflictError("formal compile source differs from sync snapshot: " + relative)
                    sync_read_set[relative] = digest
            skill_profile = LATEX_DELIVERY.COMPILE_PROFILES_PATH
            CONFORMANCE.merge_read_sets(conformance_read_set, {"skill": {
                skill_profile.relative_to(SKILL_ROOT).as_posix(): PROJECT_TX.sha256_file(skill_profile)
            }})
    if explicit_delivery_scope and not (claim_policy_present and policy_error):
        issues.extend(_scope_artifact_issues(
            root, scope, transition_state, target_snapshots, output_contract, warnings=warnings,
            paper_gate=claim_text_gate,
        ))

    claim_report_only = bool(
        write and state_present and claim_text_gate_requested and not policy_error
        and transition_state == claim_original_state
    )
    # A no-op scoped sync still refreshes a diagnostic report, but must not
    # advance State generation or rewrite the framework for an unchanged Qn.
    scoped_report_only = bool(
        scoped and write and state_present and not claim_report_only
        and not policy_error and transition_state == original_scoped_state
        and (state.get("artifacts") or {}).get("sync_report") == "sync_report.yaml"
        and (state.get("execution") or {}).get("last_sync_report") == "sync_report.yaml"
    )
    if write and state_present and not (claim_report_only or scoped_report_only):
        framework["last_sync_scope"] = scope
        framework["last_synced_at"] = datetime.now(timezone.utc).isoformat()
        if claim_policy_present and policy_error:
            framework_text_for_write = None
        elif claim_projection_write and not policy_error:
            try:
                framework_text_for_write = _framework_fragment_status_text(
                    _framework_header_preserving_layout(claim_framework_text or "", scope, header_stale),
                    set(_stale_paper_fragment_ids(framework)),
                )
            except ValueError as exc:
                policy_error = True
                issues.append(f"claim stale propagation: {exc}")
        else:
            framework_text_for_write = _framework_header_text(framework_path, scope, header_stale)
        if framework_text_for_write is not None:
            framework["sha256"] = (
                sha256_text(framework_text_for_write) if claim_projection_write
                else hashlib.sha256(framework_text_for_write.encode("utf-8")).hexdigest()
            )
        state.setdefault("artifacts", {})["sync_report"] = "sync_report.yaml"
        state.setdefault("execution", {})["last_sync_report"] = "sync_report.yaml"
    else:
        for key, entry in (transition_state.get("subproblems", {}) or {}).items():
            if isinstance(entry, Mapping) and entry.get("artifacts_stale"):
                stale_questions.append(str(key))
        framework = transition_state.get("paper_framework") or {}
        if _uses_fragment_stale(framework):
            stale_fragments = _stale_paper_fragment_ids(framework)

    if claim_projection_write and not policy_error:
        issues.extend(contract_preflight_issues(
            root, scope, state_path, framework_path, output_contract,
            candidate_state=transition_state, candidate_framework_text=framework_text_for_write,
            question_scope=observed_qids if scoped else None,
        ))

    if claim_text_gate_requested:
        if claim_text_gate["status"] == "passed":
            candidate_fragments = {
                row.get("id"): row for row in
                (transition_state.get("paper_framework") or {}).get("paper_fragments", [])
                if isinstance(row, Mapping) and isinstance(row.get("id"), str)
            }
            changed = sorted(
                row["id"] for row in claim_text_gate.get("fragment_locations", [])
                if row.get("status") == "located"
                and (candidate_fragments.get(row.get("id")) or {}).get("status") != "current"
            )
            if changed:
                claim_text_gate["status"] = "failed"
                claim_text_gate["issues"].append(
                    "candidate State has non-current active LaTeX fragments after sync: " + ", ".join(changed)
                )
            elif write and not claim_report_only:
                claim_text_gate["status"] = "failed"
                claim_text_gate["issues"].append(
                    "candidate State changes during sync require a fresh selected-paper audit"
                    if selected_carrier_policy else
                    "candidate State changes during sync require a fresh formal Figure audit"
                    if figure_policy_requested else
                    "candidate State changes during sync require a fresh formal text audit"
                )
        if claim_text_gate["status"] != "passed":
            if figure_policy_requested:
                claim_text_gate["figure_image_paths"] = []
                claim_text_gate["figure_graphic_bindings"] = []
            # A failed delivery gate must not suppress the inherited safe stale writer.
            # A vanished opt-in or conflicted source snapshot cannot enter its transaction.
            if (claim_text_gate["status"] == "not_applicable"
                    or any("read-set conflict:" in str(item) for item in claim_text_gate.get("issues", []))):
                policy_error = True
                framework_text_for_write = None
            gate_issues = claim_text_gate.get("issues") or claim_text_gate.get("errors") or []
            gate_label = (
                "claim selected-paper gate" if selected_carrier_policy else
                "claim formal Figure gate" if figure_policy_requested else
                "claim formal text gate"
            )
            issues.extend(gate_label + ": " + str(item) for item in gate_issues)
            if not gate_issues:
                issues.append(gate_label + ": " + claim_text_gate["status"])
        if docx_paper_gate_requested:
            # The DOCX carrier gate binds OOXML text, media and current project
            # evidence.  It cannot promote a PDF or submission proof.
            if scope == "submission":
                issues.append("selected DOCX carrier has no supported rendered submission proof")
        elif not selected_scope_mismatch:
            # Recheck compile/PDF proof against the same captured inputs so a
            # mid-check TeX or Figure image edit cannot pass.
            issues.extend(_compile_artifact_issues(root, transition_state))
            if _formal_compile_paths(
                root, transition_state, scope, figure_policy=figure_policy_requested,
                allowed_external_graphics=figure_graphics,
            ) != formal_compile_paths:
                raise PROJECT_TX.ReadSetConflictError("formal compile source discovery changed during sync")
            PROJECT_TX._check_read_set(root, formal_compile_read_set)

    if review_receipt_gate is not None:
        import review_receipts as REVIEW_RECEIPTS

        CONFORMANCE.merge_read_sets(conformance_read_set, review_receipt_gate["observed_sources"])
        if sync_read_set is not None:
            for relative, digest in review_receipt_gate["observed_sources"]["project"].items():
                if relative in sync_read_set and sync_read_set[relative] != digest:
                    raise PROJECT_TX.ReadSetConflictError("review receipt sync read-set conflict: " + relative)
                sync_read_set[relative] = digest
        if review_receipt_gate["status"] == "failed":
            policy_error = True
            issues.extend("final review receipt: " + str(item)
                          for item in (review_receipt_gate["issues"] or ["failed"]))
        elif review_receipt_gate["status"] == "passed":
            if transition_state != state:
                policy_error = True
                issues.append("final review receipt: project sync would change State; synchronize before final review")
            for selected in review_receipt_gate.get("selected_snapshots", []):
                for field in selected["state_fields"]:
                    try:
                        current = REVIEW_RECEIPTS.state_field_sha256(
                            REVIEW_RECEIPTS._state_value(transition_state, field["pointer"]),
                        )
                    except (KeyError, ValueError, TypeError):
                        current = None
                    if current != field["sha256"]:
                        policy_error = True
                        issues.append(
                            "final review receipt: candidate State changes reviewed field "
                            + field["pointer"]
                        )

    report = {
        "status": "passed" if not issues else "failed",
        "delivery_scope": scope,
        "formal_delivery_scope": explicit_delivery_scope,
        "write": write,
        "write_performed": write and not policy_error,
        "strict": strict,
        "preprocessing_decision": decision,
        "data_hash_mode": data_mode,
        "data_hash": data_hash,
        "framework_hash": (
            hashlib.sha256(framework_text_for_write.encode("utf-8")).hexdigest()
            if framework_text_for_write is not None
            else sha256_file(framework_path) if framework_path.is_file() else None
        ),
        "questions": target_snapshots,
        **({
            "target_question": question,
            "upstream_question_snapshots": {
                q: snapshots[q] for q in observed_qids if q != question and q in snapshots
            },
            "upstream_question_evidence": upstream_question_evidence,
            "state_write_performed": bool(write and not policy_error and not scoped_report_only
                                          and not claim_report_only and state_present),
        } if scoped else {}),
        "stale_questions": sorted(set(stale_questions)),
        "stale_paper_fragments": stale_fragments,
        "state_transitions": transition_reports,
        "dependency_cycles": dependency_cycles,
        "issues": sorted(set(issues)),
        "warnings": sorted(set(warnings)),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    if claim_propagate:
        report["invalidated_claim_ids"] = claim_ids
        report["claim_stale_fragments"] = claim_stale_fragments
        report["claim_rejection_transitions"] = claim_rejection_reports
    if claim_text_gate is not None:
        report[("claim_paper_gate" if selected_carrier_policy else
                "claim_figure_gate" if figure_policy_requested else
                "claim_text_gate")] = claim_text_gate
        report["state_write_performed"] = write and not policy_error and not claim_report_only
    if review_receipt_gate is not None:
        report["review_receipt_gate"] = {
            key: review_receipt_gate[key] for key in ("status", "issues", "receipt_ids", "coverage_boundary")
            if key in review_receipt_gate
        }
        if requested_write != write:
            report["write_requested"] = requested_write
    CONFORMANCE.assert_observed(root, conformance_read_set)
    c2_read_only_replay = bool(
        requested_write and not write and review_receipt_gate is not None
        and review_receipt_gate["status"] != "not_assessed"
    )
    if sync_read_set is not None and ((write and not policy_error) or c2_read_only_replay):
        current_raw_files, current_raw_mode, _, _ = data_source_files(root, state)
        if (current_raw_mode != raw_mode or
                {path.relative_to(root).as_posix() for path in current_raw_files}
                != {path.relative_to(root).as_posix() for path in raw_files} or
                (not scoped and _question_names(root, state) != question_names)):
            raise PROJECT_TX.ReadSetConflictError("sync source discovery changed during observation")
        PROJECT_TX._check_read_set(root, sync_read_set)
    if write and not policy_error:
        state_snapshot.assert_current()
        report_text = yaml.safe_dump(report, allow_unicode=True, sort_keys=False)
        if claim_report_only or scoped_report_only:
            # Preserve State/Framework bytes; write only a fresh diagnostic report
            # after observing the same guarded sources under the project lock.
            # Only the sync report changes, under the same project lock and read set.
            with PROJECT_TX._project_lock(root):
                PROJECT_TX._check_read_set(root, sync_read_set)
                CONFORMANCE.assert_observed(root, conformance_read_set)
                state_snapshot.assert_current()
                PROJECT_TX.atomic_write_text(root / "sync_report.yaml", report_text)
        elif state_present:
            before_state = (
                [("模型论文框架.md", framework_text_for_write)]
                if framework_text_for_write is not None
                else []
            )

            def _validate_staged_sync(staged: Mapping[str, Path]) -> None:
                staged_state = load_yaml(staged[PROJECT_TX.STATE_RELATIVE_PATH])
                if framework_text_for_write is not None:
                    staged_framework = staged["模型论文框架.md"]
                    expected = ((staged_state.get("paper_framework") or {}).get("sha256"))
                    actual = (
                        sha256_text(_read_framework_exact(staged_framework))
                        if claim_projection_write else sha256_file(staged_framework)
                    )
                    if expected != actual:
                        raise ValueError("staged paper_framework.sha256 self-check failed")
                    if claim_projection_write:
                        import claim_consumption as CLAIM_CONSUMPTION
                        CLAIM_CONSUMPTION._check_projection(
                            staged_state["paper_framework"], _read_framework_exact(staged_framework),
                        )
                staged_report = load_yaml(staged["sync_report.yaml"])
                if staged_report.get("framework_hash") != report.get("framework_hash"):
                    raise ValueError("staged sync report framework hash self-check failed")
                if claim_projection_write and sha256_file(staged["模型论文框架.md"]) != report["framework_hash"]:
                    raise ValueError("staged sync report framework bytes self-check failed")

            PROJECT_TX.commit_project_state(
                root,
                state,
                expected_generation=base_generation,
                expected_file_hashes=sync_read_set,
                writes_before_state=before_state,
                writes_after_state=[("sync_report.yaml", report_text)],
                validators=[_validate_staged_sync, CONFORMANCE.skill_validator(conformance_read_set)],
            )
        else:
            PROJECT_TX.atomic_write_text(root / "sync_report.yaml", report_text)
    elif not write:
        state_snapshot.assert_current()
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--question", help="one registered Qn for design/code/results/figures sync")
    parser.add_argument("--mechanism-spec", help="project-relative path to the one nonnumerical draw.io Spec")
    parser.add_argument("--mechanism-question", help="expected question ID for the selected mechanism Spec")
    parser.add_argument(
        "--delivery-scope",
        choices=["design", "mechanism", "code", "results", "figures", "docx", "latex", "submission"],
    )
    args = parser.parse_args()
    try:
        report = synchronize(
            Path(args.project_root), write=args.write, strict=args.strict,
            delivery_scope=args.delivery_scope, question=args.question,
            mechanism_spec=args.mechanism_spec, mechanism_question=args.mechanism_question,
        )
    except (ValueError, RUNTIME_ASSURANCE.ProjectStateReadError, PROJECT_TX.ProjectTransactionError) as exc:
        print(f"- {exc}")
        return 2
    for item in report["issues"]:
        print("-", item)
    for item in report["warnings"]:
        print("warning:", item)
    print(f"sync status: {report['status']}")
    return 1 if args.strict and report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
