"""Read-only analysis eligibility under the existing user-execution contract."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Mapping

import artifact_identity as ARTIFACT_IDENTITY
import conformance_gate as CONFORMANCE
from execution_provenance import approved_primary_quality_issues
import stage_code as STAGE_CODE
import analysis_comparison_gate as COMPARISON
from stage_inputs import observe_inputs
from execution_protocol import current_config, current_project, current_format_issues, is_source_receipt, auxiliary_config_issues


def _file_issues(root: Path, path: Any, expected: Any, label: str) -> list[str]:
    if not isinstance(path, str) or not path.strip():
        return [f"{label}缺少工作簿/代码路径"]
    candidate = (root / path).resolve()
    if not candidate.is_relative_to(root.resolve()):
        return [f"{label}路径越出项目目录"]
    if not candidate.is_file():
        return [f"{label}文件不存在"]
    if not expected or hashlib.sha256(candidate.read_bytes()).hexdigest() != str(expected).lower():
        return [f"{label}缺少有效验收哈希或当前文件哈希不一致"]
    return []


def _hashes(entry: Mapping[str, Any]) -> tuple[dict, dict]:
    current = ARTIFACT_IDENTITY.normalize_artifact_hashes(
        entry.get("artifact_hashes"), legacy_primary_fallback=entry.get("model_hash"))
    validated = ARTIFACT_IDENTITY.normalize_artifact_hashes(
        entry.get("validated_artifact_hashes"), legacy_primary_fallback=entry.get("validated_model_hash"))
    return current, validated


def accepted_analysis_workbook_matches(root: Path, entry: Mapping[str, Any], workbook: Path, *,
                                       workbook_sha256: str | None = None,
                                       allow_observed_hash: bool = False) -> bool:
    """Check the exact accepted analysis workbook. Only legacy plan reads may use the observed hash."""
    try:
        ARTIFACT_IDENTITY.validate_artifact_names(entry, scope="subproblem", project_root=root.resolve())
    except ARTIFACT_IDENTITY.ArtifactIdentityError:
        return False
    if entry.get("analysis_execution_status") != "accepted" or entry.get("result_analysis_status") != "passed":
        return False
    saved = entry.get("result_analysis_workbook")
    if not isinstance(saved, str) or not saved.strip():
        return False
    try:
        current, validated = _hashes(entry)
        digest = validated.get("result_analysis_workbook")
        if allow_observed_hash and not digest:
            digest = current.get("result_analysis_workbook")
        candidate = STAGE_CODE._relative_path(root, saved)
        if not digest or not candidate.is_relative_to(root.resolve()) or candidate != workbook.resolve():
            return False
        if workbook_sha256 is None:
            workbook_sha256 = hashlib.sha256(candidate.read_bytes()).hexdigest()
        return workbook_sha256 == digest.lower()
    except (OSError, ValueError, RuntimeError):
        return False


def _project_backend(state: Mapping[str, Any], *, required: bool) -> tuple[str | None, list[str]]:
    """Use current policy for active work, leaving old states to read-only callers."""
    execution = state.get("execution") or {}
    has_policy = isinstance(execution, Mapping) and bool(
        {"solver_backend", "solver_backend_selection_reason"} & set(execution))
    if not required and not has_policy:
        return None, []
    try:
        return STAGE_CODE.current_project_backend(state, required=True), []
    except STAGE_CODE.StageCodeError as exc:
        return None, [str(exc)]


def stage_input_issues(root: Path, state: Mapping[str, Any], entry: Mapping[str, Any], stage: str,
                       *, accepted_primary: bool = False) -> list[str]:
    """Observe modern inputs at every current-qualification boundary, without sync."""
    field = "code" if stage == "primary" else "result_analysis_code"
    relative = entry.get(field)
    if not relative:
        return []  # Source-binding qualification owns missing entrypoint diagnostics.
    try:
        path = STAGE_CODE._relative_path(Path(root), relative)
        try:
            _, config = STAGE_CODE.parse_stage_config(path)
        except (ValueError, SyntaxError):
            if STAGE_CODE.requires_bundle_binding(root, entry, stage):
                raise
            return []  # Explicit historical source-only compatibility.
        format_issues = current_format_issues(config, state)
        if format_issues:
            return format_issues
        if not is_source_receipt(config.get("run_receipt_protocol_version")):
            return auxiliary_config_issues(config)  # Unsupported modern versions are rejected by stage binding.
        observation = observe_inputs(Path(root), config, state)
        issues = list(observation["issues"])
        if accepted_primary:
            raw_workbook = entry.get("solution_workbook")
            workbook = (Path(root) / raw_workbook).resolve() if raw_workbook else None
            issues.extend(approved_primary_quality_issues(root, state, entry, config, workbook=workbook))
        if str(observation.get("semantic_data_sha256", config.get("data_sha256", ""))).lower() != str(entry.get("data_hash", "")).lower():
            issues.append("delivered input identity differs from current primary data_hash")
        return [f"{stage} input: {issue}" for issue in issues]
    except (OSError, ValueError, SyntaxError, TypeError, KeyError) as exc:
        return [f"{stage} input: {exc}"]


def primary_issues(root: Path, state: Mapping[str, Any], entry: Mapping[str, Any], *,
                   require_project_policy: bool = False) -> list[str]:
    if not isinstance(entry, Mapping):
        return ["subproblem must be a mapping"]
    preprocessing = state.get("preprocessing")
    if preprocessing is not None and not isinstance(preprocessing, Mapping):
        return ["preprocessing must be a mapping"]
    try:
        ARTIFACT_IDENTITY.validate_identity_container_shapes(entry, scope="subproblem", project_root=root.resolve())
    except ARTIFACT_IDENTITY.ArtifactIdentityError as exc:
        return [str(exc)]
    issues: list[str] = []
    backend, policy_issues = _project_backend(state, required=require_project_policy)
    issues.extend(policy_issues)
    if not policy_issues:
        issues.extend(STAGE_CODE.validate_stage_binding(
            root, entry, "primary", require_validated=True, project_backend=backend))
    if entry.get("primary_execution_status") != "accepted" or entry.get("result_quality_status") != "passed":
        issues.append("主工作簿未accepted或主结果质量未passed")
    layers = set(ARTIFACT_IDENTITY.normalize_stale_layers(entry.get("stale_layers", []) or []))
    relevant = layers & {"data", "primary_code", "solution_workbook"}
    if relevant or (entry.get("artifacts_stale") is True and not layers):
        issues.append("主结果存在未关闭的数值stale层")
    try:
        current, validated = _hashes(entry)
    except ARTIFACT_IDENTITY.ArtifactIdentityError as exc:
        return [*issues, f"artifact identity alias conflict: {exc}"]
    for layer in ("data", "primary_code", "solution_workbook"):
        if layer in current and layer in validated and str(current[layer]).lower() != str(validated[layer]).lower():
            issues.append(f"主结果{layer}当前与已验收哈希不一致")
    issues.extend(_file_issues(root, entry.get("solution_workbook"),
                              validated.get("solution_workbook") or current.get("solution_workbook"), "主工作簿"))
    if entry.get("code"):
        issues.extend(_file_issues(root, entry["code"], validated.get("primary_code") or
                                  entry.get("primary_code_sha256") or current.get("primary_code"), "主求解代码"))
    if entry.get("validated_data_hash") and entry.get("data_hash") != entry["validated_data_hash"]:
        issues.append("当前data_hash与已验收主结果数据不一致")
    preprocessing = state.get("preprocessing") or {}
    if preprocessing.get("decision") == "project_level":
        if preprocessing.get("status") != "accepted" or preprocessing.get("quality_status") != "passed":
            issues.append("project_level预处理必须current且accepted/passed")
        digest = preprocessing.get("workbook_sha256")
        issues.extend(_file_issues(root, preprocessing.get("workbook"), digest, "预处理工作簿"))
        if not digest or (not current_project(state) and str(entry.get("data_hash", "")).lower() != str(digest).lower()):
            issues.append("主结果数据身份必须绑定已验收预处理工作簿")
    issues.extend(stage_input_issues(root, state, entry, "primary", accepted_primary=True))
    issues.extend(CONFORMANCE.read_issues(root, state, entry, "primary"))
    return list(dict.fromkeys(issues))


def analysis_issues(root: Path, state: Mapping[str, Any], entry: Mapping[str, Any], *,
                    for_receipt: bool = False, historical_workbook: Path | None = None,
                    data_hash: Any = None, require_project_policy: bool = False) -> list[str]:
    issues = primary_issues(root, state, entry, require_project_policy=require_project_policy)
    backend, policy_issues = _project_backend(state, required=require_project_policy)
    if policy_issues:
        return list(dict.fromkeys([*issues, *policy_issues]))
    if data_hash is not None and str(data_hash).lower() != str(entry.get("data_hash", "")).lower():
        issues.append("analysis data_sha256必须继承当前主结果data_hash，不得覆盖主结果数据身份")
    if COMPARISON.present(entry):
        try:
            question = CONFORMANCE.question_for(state, entry)
            comparison = COMPARISON.inspect_gate(root, state, question, boundary="plan")
            issues.extend(comparison["issues"])
        except (OSError, ValueError, TypeError) as exc:
            issues.append(f"analysis comparison prerequisite: {exc}")
    if entry.get("result_analysis_status") == "not_required":
        return [*issues, "Analysis Necessity Gate=not_required，必须显式重新裁决后才能交付或验收分析"]
    historical_read = historical_workbook is not None and accepted_analysis_workbook_matches(
        root, entry, historical_workbook, allow_observed_hash=True)
    if not historical_read:
        reason = entry.get("result_analysis_requirement_reason")
        methods = entry.get("analysis_methods")
        if not isinstance(reason, str) or not reason.strip():
            issues.append("Analysis Necessity Gate未裁决：required计划必须有非空result_analysis_requirement_reason")
        if not isinstance(methods, list) or not methods or any(not isinstance(item, str) or not item.strip() for item in methods):
            issues.append("required计划必须有非空analysis_methods")
    if for_receipt:
        if entry.get("analysis_execution_status") not in {
            "code_delivered", "awaiting_user_execution", "workbook_received", "accepted", "rejected", "redo_required",
        }:
            issues.append("分析回执必须先有明确的代码交付/执行状态")
        issues.extend(_file_issues(root, entry.get("result_analysis_code"), entry.get("analysis_code_sha256"), "深化分析代码"))
        issues.extend(STAGE_CODE.validate_stage_binding(
            root, entry, "analysis", project_backend=backend))
        issues.extend(stage_input_issues(root, state, entry, "analysis"))
        issues.extend(CONFORMANCE.read_issues(root, state, entry, "analysis", boundary="receipt"))
    return list(dict.fromkeys(issues))
