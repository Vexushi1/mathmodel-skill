"""Current execution configuration and receipt rules."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

CURRENT_RECEIPT_VERSION = "2.0.0"
PQS_DIGEST_FIELD = "primary_quality_spec_sha256"
COMPARISON_FIELDS = ("analysis_comparison_plan_sha256",)
ORDINARY_ROWS = "ordinary_experiments"
FALSE_FLAGS = (
    "allow_reduced_data", "allow_coarser_grid", "allow_shorter_horizon",
    "allow_fewer_repetitions", "allow_relaxed_tolerance", "allow_silent_solver_fallback",
)
POLICY_INVARIANTS = {
    "execution_owner": "user", "execution_profile": "full_fidelity",
    **{flag: False for flag in FALSE_FLAGS},
}
RETIRED_FIELDS = {
    "ordinary_experiment_protocol_version", "analysis_comparison_protocol_version",
    "primary_quality_protocol_version", "data_paths", "auxiliary_data_paths", "data_identity_mode",
}


def current_config(config: Mapping[str, Any]) -> bool:
    return config.get("run_receipt_protocol_version") == CURRENT_RECEIPT_VERSION


def current_project(state: Mapping[str, Any]) -> bool:
    project = state.get("project")
    return isinstance(project, Mapping) and project.get("evidence_format") == CURRENT_RECEIPT_VERSION


def current_format_issues(config: Mapping[str, Any], state: Mapping[str, Any] | None = None, *, receipt=False) -> list[str]:
    field = "run_receipt_version" if receipt else "run_receipt_protocol_version"
    issues = []
    if state is not None and not current_project(state):
        issues.append(f"State.project.evidence_format 必须为 {CURRENT_RECEIPT_VERSION}")
    if config.get(field) != CURRENT_RECEIPT_VERSION:
        issues.append(f"{field} 必须为 {CURRENT_RECEIPT_VERSION}")
    forbidden = RETIRED_FIELDS | ({"data_sha256", "auxiliary_data_sha256"} if not receipt else set())
    issues.extend(f"{field}={CURRENT_RECEIPT_VERSION} 不接受 {name}"
                  for name in sorted(forbidden.intersection(config)))
    return issues


def role_receipt_issues(receipt: Mapping[str, Any], observation: Mapping[str, Any]) -> list[str]:
    members = receipt.get("input_members")
    if isinstance(members, str):
        try:
            members = json.loads(members)
        except ValueError:
            members = None
    issues = []
    names_valid = isinstance(members, list) and bool(members) and all(
        isinstance(m, dict) and isinstance(m.get("name"), str) and m["name"] not in ("", ".", "..")
        and not re.search(r"[\\/:\x00-\x1f]", m["name"]) for m in members)

    def identities(records):
        return json.dumps([{k: v for k, v in m.items() if k != "name"} for m in records],
                          sort_keys=True, ensure_ascii=False, allow_nan=False)

    if not names_valid or identities(members) != identities(observation.get("input_members") or []):
        issues.append("RUN_RECEIPT.input_members 与本次逐角色读取的文件不一致")
    for field in ("data_sha256", "auxiliary_data_sha256"):
        expected, returned = observation.get(field) or None, receipt.get(field) or None
        if expected != returned or (field == "data_sha256" and not expected):
            issues.append(f"RUN_RECEIPT.{field} 与阶段实读输入不一致")
    return issues


def requires_frozen_impacts(state: Mapping[str, Any] | None) -> bool:
    project = (state or {}).get("project")
    return isinstance(project, Mapping) and project.get("comparison_policy") == "one_per_question"


def ordinary_protocol_issues(config: Mapping[str, Any], *, required=False, receipt=None) -> list[str]:
    issues = []
    if required or ORDINARY_ROWS in config:
        if not current_config(config) or config.get("stage") != "analysis" or not config.get(ORDINARY_ROWS):
            issues.append("已批准普通深化实验缺少交付阶段的 ordinary_experiments")
    if receipt is not None and ORDINARY_ROWS in receipt:
        issues.append("RUN_RECEIPT 不得重新声明 ordinary_experiments")
    return issues


def comparison_config_issues(config: Mapping[str, Any], *, required: bool = False) -> list[str]:
    if not required and not any(field in config for field in COMPARISON_FIELDS):
        return []
    issues = []
    if not current_config(config) or config.get("stage") != "analysis":
        issues.append("模型比较须使用当前 analysis 运行配置")
    digest = config.get(COMPARISON_FIELDS[0])
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        issues.append("模型比较缺少有效的 analysis_comparison_plan_sha256")
    return issues


def comparison_receipt_issues(receipt: Mapping[str, Any], config: Mapping[str, Any], *,
                              required: bool = False) -> list[str]:
    if not (required or any(field in value for value in (receipt, config) for field in COMPARISON_FIELDS)):
        return []
    issues = comparison_config_issues(config, required=True)
    if receipt.get("stage") != "analysis" or not is_source_receipt(receipt.get("run_receipt_version")):
        issues.append("模型比较须返回当前 analysis RUN_RECEIPT")
    for field in COMPARISON_FIELDS:
        expected, actual = config.get(field), receipt.get(field)
        if not isinstance(expected, str) or not isinstance(actual, str) or expected.lower() != actual.lower():
            issues.append(f"RUN_RECEIPT.{field} differs from delivered comparison plan")
    return issues


def primary_quality_config_issues(config: Mapping[str, Any], *, required: bool = False) -> list[str]:
    if not required and PQS_DIGEST_FIELD not in config:
        return []
    if (current_config(config) and config.get("stage") == "primary"
            and re.fullmatch(r"[a-fA-F0-9]{64}", str(config.get(PQS_DIGEST_FIELD, "")))):
        return []
    return [f"已批准主求解质量规格缺少有效的 {PQS_DIGEST_FIELD}"]


def primary_quality_receipt_issues(receipt: Mapping[str, Any], config: Mapping[str, Any], *,
                                   required: bool = False) -> list[str]:
    if not required and PQS_DIGEST_FIELD not in config and PQS_DIGEST_FIELD not in receipt:
        return []
    issues = primary_quality_config_issues(config, required=True)
    if (receipt.get("stage") != "primary" or not is_source_receipt(receipt.get("run_receipt_version"))
            or not receipt.get(PQS_DIGEST_FIELD) or receipt.get(PQS_DIGEST_FIELD) != config.get(PQS_DIGEST_FIELD)):
        issues.append(f"RUN_RECEIPT.{PQS_DIGEST_FIELD} 与已批准主求解质量规格不一致")
    return issues


def is_source_receipt(value: Any) -> bool:
    return value == CURRENT_RECEIPT_VERSION
