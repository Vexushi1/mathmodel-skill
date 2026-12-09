#!/usr/bin/env python3
"""Validate user-produced preprocessing/solve/analysis workbooks and advance state only after evidence passes."""
from __future__ import annotations

import paper_policy as PAPER
import argparse
import ast
import hashlib
import importlib.util
import io
import re
import zipfile
import sys
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping

import openpyxl
import yaml

SCRIPT_DIR = str(Path(__file__).resolve().parent)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import artifact_identity as ARTIFACT_IDENTITY  # noqa: E402
import project_transaction as PROJECT_TX  # noqa: E402
import run_config_parser as RUN_CONFIG_PARSER  # noqa: E402
import primary_quality_binding as PRIMARY_QUALITY  # noqa: E402
import analysis_prerequisites as ANALYSIS_PREREQUISITES  # noqa: E402
import state_transitions as STATE_TRANSITIONS  # noqa: E402
import stage_code as STAGE_CODE  # noqa: E402
import conformance_gate as CONFORMANCE  # noqa: E402
import analysis_comparison_gate as COMPARISON  # noqa: E402
from execution_protocol import (
    CURRENT_RECEIPT_VERSION, current_config, current_project, current_format_issues, role_receipt_issues,
    SOURCE_RECEIPT_VERSIONS, is_source_receipt, auxiliary_config_issues, auxiliary_receipt_issues,
    comparison_receipt_issues, primary_quality_receipt_issues, ordinary_protocol_issues, ORDINARY_ROWS, ORDINARY_VERSION,
)
from execution_scale import inspect_scale_plan, scale_evidence_issues, scale_receipt_issues
from stage_inputs import (
    InputUnavailableError, accepted_receipt_observation, input_files, observe_inputs, observe_preprocessing_inputs,
)
from artifact_fingerprint import combined_hash, sha256_file

FALSE_FLAGS = (
    "allow_reduced_data", "allow_coarser_grid", "allow_shorter_horizon",
    "allow_fewer_repetitions", "allow_relaxed_tolerance",
    "allow_silent_solver_fallback",
)
VALID_DECISIONS = {"not_needed", "question_local", "project_level"}
CONFIG_NAMES = RUN_CONFIG_PARSER.CONFIG_NAMES
RUN_RECEIPT_PROTOCOL_VERSION = "1.0.0"
SOLVER_RECEIPT_PROTOCOL_VERSION = "1.1.0"
SUPPORTED_RECEIPT_VERSIONS = {RUN_RECEIPT_PROTOCOL_VERSION, *SOURCE_RECEIPT_VERSIONS}
RUN_RECEIPT_ECHO_FIELDS = (
    "stage", "problem_name", "data_sha256", "solver", "random_seed",
    "tolerance", "iteration_or_time_limit",
)
PREPROCESSING_EVIDENCE_SHEETS = {
    "运行配置": ("项目", "值"),
    "数据审计": ("数据源", "检查项", "结论", "处理方式"),
    "预处理参数": ("步骤", "参数", "取值", "单位", "依据"),
    "预处理方法证据": ("步骤", "问题证据", "数学方法", "参数依据", "验证方法", "验证结论"),
    "处理前后对比": ("对象", "指标", "处理前", "处理后"),
    "绘图数据索引": ("图组", "图作用", "源工作表"),
    "预处理质量门": ("检查项", "是否通过", "证据"),
}


def _load_numerical_validator():
    path = Path(__file__).resolve().with_name("validate_numerical_evidence.py")
    spec = importlib.util.spec_from_file_location("hsk_validate_numerical_evidence", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NUMERICAL_VALIDATION = _load_numerical_validator()

_workbook_spec = importlib.util.spec_from_file_location(
    "hsk_receipt_workbook_validation",
    Path(SCRIPT_DIR).parent / "templates/code/hsk_pipeline/workbook_validation.py",
)
WORKBOOK_VALIDATION = importlib.util.module_from_spec(_workbook_spec)
assert _workbook_spec.loader is not None
_workbook_spec.loader.exec_module(WORKBOOK_VALIDATION)


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def question_key(problem: str) -> str:
    order = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
    suffix = problem.removeprefix("问题")
    return f"Q{order.index(suffix) + 1}" if suffix in order else problem


def _uses_structured_rejection_policy(state: Mapping[str, Any]) -> bool:
    framework = state.get("paper_framework")
    policy = framework.get("claim_consumption_policy") if isinstance(framework, Mapping) else None
    pair = ((policy.get("protocol_version"), policy.get("mode"))
            if isinstance(policy, Mapping) else None)
    return PAPER.current_project(state) or pair in {
        ("1.4.0", "enforce_latex_text_and_figure_chain"),
        ("1.5.0", "enforce_selected_paper_claim_chain"), PAPER.CURRENT,
    }


def as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "是", "通过", "满足"}:
        return True
    if text in {"false", "0", "no", "否", "未通过", "不满足"}:
        return False
    return None


def is_sha256(value: Any) -> bool:
    text = str(value).strip().lower()
    return len(text) == 64 and all(character in "0123456789abcdef" for character in text)


def configuration_map(workbook: Path | bytes) -> tuple[dict[str, Any], list[str]]:
    book = openpyxl.load_workbook(io.BytesIO(workbook) if isinstance(workbook, bytes) else workbook,
                                 read_only=True, data_only=True)
    try:
        if "运行配置" not in book.sheetnames:
            return {}, ["缺少运行配置工作表"]
        rows = list(book["运行配置"].iter_rows(values_only=True))
        if not rows or tuple(rows[0][:2]) != ("项目", "值"):
            return {}, ["运行配置表头必须为项目|值"]
        mapping: dict[str, Any] = {}
        duplicate_issues: list[str] = []
        for row in rows[1:]:
            if not row or row[0] in (None, ""):
                continue
            key = str(row[0]).strip()
            if key in mapping:
                duplicate_issues.append(f"运行配置项目重复: {key}")
            mapping[key] = row[1] if len(row) > 1 else None
        required = {
            "execution_owner", "execution_profile", "stage", "problem_name", "code_sha256",
            "data_sha256", "solver", "solver_version", "tolerance", "iteration_or_time_limit",
            "actual_stop_reason", "random_seed", "repetitions_or_scenarios", "grid_or_time_range",
            "fallback_used", "platform", *FALSE_FLAGS,
        }
        issues = [*duplicate_issues, *(f"运行配置缺少项目: {item}" for item in sorted(required - set(mapping)))]
        if "code_sha256" in mapping and not is_sha256(mapping["code_sha256"]):
            issues.append("运行配置code_sha256必须为64位十六进制SHA-256")
        if "data_sha256" in mapping and not is_sha256(mapping["data_sha256"]):
            issues.append("运行配置data_sha256必须为64位十六进制SHA-256")
        return mapping, issues
    finally:
        book.close()


def _retired_workbook_path_issue(root: Path, workbook: Path) -> str | None:
    root = root.resolve()
    supplied = _workbook_path(root, workbook)
    for path in (supplied, supplied.resolve()):
        if path.is_relative_to(root):
            issue = ARTIFACT_IDENTITY.retired_stage_path_issue(path.relative_to(root).as_posix())
            if issue:
                return issue
    return None


def workbook_identity(root: Path, workbook: Path) -> tuple[str, str, list[str]]:
    retired = _retired_workbook_path_issue(root, workbook)
    if retired:
        return "", "", [retired]
    root = root.resolve()
    workbook = workbook.resolve()
    try:
        workbook.relative_to(root)
    except ValueError:
        return "", "", ["工作簿路径越出项目根目录"]

    if workbook == (root / "数据预处理" / "数据预处理结果.xlsx").resolve():
        return "数据预处理", "preprocessing", []

    parent = workbook.parent
    problem = ""
    if parent.parent == root and parent.name.endswith("求解"):
        problem = parent.name.removesuffix("求解")
    else:
        return "", "", ["工作簿必须位于数据预处理/或问题X求解/目录"]

    if not problem.startswith("问题") or len(problem) <= len("问题"):
        return "", "", ["工作簿目录无法解析有效问题编号"]

    if workbook.name == f"{problem}求解结果.xlsx":
        stage = "primary"
    elif workbook.name == f"{problem}结果深化分析.xlsx":
        stage = "analysis"
    else:
        return problem, "", [
            f"工作簿名必须为{problem}求解结果.xlsx或{problem}结果深化分析.xlsx"
        ]
    return problem, stage, []


def _embedded_config(text: str) -> tuple[str, dict[str, Any]]:
    return RUN_CONFIG_PARSER.parse_embedded_config(
        text,
        messages=RUN_CONFIG_PARSER.RETURNED_EXECUTION_MESSAGES,
    )

def _reject_retired_workbook_config(root: Path, state: Mapping[str, Any], workbook: Path) -> None:
    retired = _retired_workbook_path_issue(root, workbook)
    if retired:
        raise ARTIFACT_IDENTITY.ArtifactIdentityError(retired, field="workbook")
    problem, stage, issues = workbook_identity(root, workbook)
    if issues:
        return
    holder = ((state.get("preprocessing") or {}) if stage == "preprocessing"
              else (state.get("subproblems") or {}).get(question_key(problem), {}))
    fields = ("code", "result_analysis_code") if stage == "analysis" else ("code",)
    for field in fields:
        relative = holder.get(field)
        if not relative:
            continue
        source = (root / relative).resolve()
        if not source.is_relative_to(root) or not source.is_file():
            continue
        source_text = source.read_text(encoding="utf-8-sig")
        backend = "matlab" if source.suffix.lower() == ".m" else "python"
        try:
            RUN_CONFIG_PARSER.reject_retired_config_names(source_text, backend=backend)
        except SyntaxError:
            continue
        try:
            _, config = RUN_CONFIG_PARSER.parse_embedded_config(
                source_text, messages=RUN_CONFIG_PARSER.RETURNED_EXECUTION_MESSAGES, backend=backend)
        except (SyntaxError, ValueError):
            continue
        retired = ARTIFACT_IDENTITY.retired_stage_path_issue(config.get("expected_workbook"), project_root=root.resolve())
        if retired:
            raise ARTIFACT_IDENTITY.ArtifactIdentityError(f"expected_workbook: {retired}", field="expected_workbook")


def delivered_stage_config(
    root: Path,
    state: dict[str, Any],
    entry: dict[str, Any],
    stage: str,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Read the delivered stage config statically and bind it to the stored code hash."""
    if stage == "preprocessing":
        holder = state.get("preprocessing") or {}
        relative = str(holder.get("code", "")).strip()
        expected_hash = str(holder.get("code_sha256", "")).lower()
        label = "数据预处理"
    elif stage == "primary":
        relative = str(entry.get("code", "")).strip()
        expected_hash = str(entry.get("primary_code_sha256", "")).lower()
        label = "主求解"
    else:
        relative = str(entry.get("result_analysis_code", "")).strip()
        expected_hash = str(entry.get("analysis_code_sha256", "")).lower()
        label = "结果深化分析"

    # Historical states may not persist a code path. They stay readable unless a
    # versioned receipt explicitly claims the new protocol.
    if not relative:
        return None, (["当前格式缺少已登记的阶段源码"] if current_project(state) else [])
    retired = ARTIFACT_IDENTITY.retired_stage_path_issue(relative, project_root=root.resolve())
    if retired:
        return None, [retired]
    root = root.resolve()
    code = (root / relative).resolve()
    try:
        code.relative_to(root)
    except ValueError:
        return None, [f"项目状态中的{label}代码路径越出项目根目录"]
    if not code.is_file():
        return None, [f"项目状态登记的已交付{label}代码不存在"]
    source = code.read_bytes()
    actual_hash = hashlib.sha256(source).hexdigest()
    if expected_hash and actual_hash != expected_hash:
        return None, [f"已交付{label}代码实际SHA-256与项目状态不一致"]
    try:
        backend = "matlab" if code.suffix.lower() == ".m" else "python"
        _, delivered = RUN_CONFIG_PARSER.parse_embedded_config(
            source.decode("utf-8-sig", errors="strict"),
            messages=RUN_CONFIG_PARSER.RETURNED_EXECUTION_MESSAGES, backend=backend)
    except (SyntaxError, ValueError) as exc:
        return None, [str(exc)]
    issues = current_format_issues(delivered, state)
    retired = ARTIFACT_IDENTITY.retired_stage_path_issue(delivered.get("expected_workbook"), project_root=root)
    if retired:
        issues.append(f"expected_workbook: {retired}")
    if current_config(delivered) and not is_sha256(expected_hash):
        issues.append("当前格式缺少阶段源码的可信 SHA-256")
    if issues:
        return None, issues
    if (ORDINARY_ROWS in delivered or ORDINARY_VERSION in delivered) and not expected_hash:
        return None, ["普通深化实验缺少项目状态中的已交付源码SHA-256绑定"]
    return delivered, []


def delivered_primary_protocol(
    root: Path,
    state: dict[str, Any],
    entry: dict[str, Any],
) -> tuple[str | None, list[str]]:
    delivered, issues = delivered_stage_config(root, state, entry, "primary")
    if issues or delivered is None:
        return None, issues
    protocol = str(delivered.get("primary_quality_protocol_version", "")).strip()
    return (protocol or None), []


def _receipt_values_equal(field: str, expected: Any, actual: Any) -> bool:
    left = str(expected).strip()
    right = str(actual).strip()
    if field == "data_sha256":
        return left.lower() == right.lower()
    if left == right:
        return True
    if field in {"random_seed", "tolerance", "iteration_or_time_limit"}:
        try:
            return Decimal(left) == Decimal(right)
        except (InvalidOperation, ValueError):
            return False
    return False


def validate_run_receipt_binding(
    receipt: dict[str, Any],
    delivered: dict[str, Any] | None,
) -> list[str]:
    """Validate RUN_RECEIPT version handshake and plan-value echo without weakening legacy reads."""
    issues: list[str] = []
    receipt_version = str(receipt.get("run_receipt_version", "")).strip()
    expected_version = "" if delivered is None else str(
        delivered.get("run_receipt_protocol_version", "")
    ).strip()

    allowed_versions = ({RUN_RECEIPT_PROTOCOL_VERSION, CURRENT_RECEIPT_VERSION} if
                        (delivered or receipt).get("stage") == "preprocessing" else SUPPORTED_RECEIPT_VERSIONS)
    if expected_version and expected_version not in allowed_versions:
        issues.append(f"已交付代码run_receipt_protocol_version不受支持: {expected_version}")
    if receipt_version and receipt_version not in allowed_versions:
        issues.append(f"工作簿run_receipt_version不受支持: {receipt_version}")
    if (expected_version or receipt_version == CURRENT_RECEIPT_VERSION) and receipt_version != expected_version:
        issues.append(
            "工作簿run_receipt_version与已交付代码run_receipt_protocol_version不一致；"
            "不得通过省略版本标记降级为legacy receipt"
        )

    issues.extend(current_format_issues(receipt, {}, receipt=True))
    if current_config(delivered or {}) and not is_sha256(receipt.get("data_sha256")):
        issues.append("RUN_RECEIPT 缺少真实输入的 data_sha256")
    strict_v1 = expected_version in SUPPORTED_RECEIPT_VERSIONS or receipt_version in SUPPORTED_RECEIPT_VERSIONS
    if strict_v1:
        if delivered is None:
            issues.append("版本化RUN_RECEIPT必须能静态绑定已交付阶段代码")
        else:
            for field in RUN_RECEIPT_ECHO_FIELDS:
                if current_config(delivered) and field == "data_sha256":
                    continue
                if field not in delivered:
                    issues.append(f"已交付代码运行配置缺少RUN_RECEIPT绑定字段: {field}")
                    continue
                if field not in receipt:
                    issues.append(f"RUN_RECEIPT缺少计划值回显字段: {field}")
                    continue
                if not _receipt_values_equal(field, delivered[field], receipt[field]):
                    issues.append(f"RUN_RECEIPT.{field}与已交付RUN_CONFIG不一致")
    issues.extend(ordinary_protocol_issues(delivered or {}, receipt=receipt))
    if any(is_source_receipt(value) for value in (expected_version, receipt_version)):
        if delivered is None or delivered.get("solver_backend") not in ("python", "matlab"):
            issues.append("RUN_RECEIPT 1.1必须绑定已交付solver_backend")
        elif receipt.get("solver_backend") != delivered["solver_backend"]:
            issues.append("RUN_RECEIPT.solver_backend与已交付RUN_CONFIG不一致")
        if not is_sha256(receipt.get("code_bundle_sha256")):
            issues.append("RUN_RECEIPT 1.1缺少有效code_bundle_sha256")
        if (delivered is not None and "data_identity_mode" in receipt
                and receipt["data_identity_mode"] != delivered.get("data_identity_mode", "combined")):
            issues.append("RUN_RECEIPT.data_identity_mode与已交付RUN_CONFIG不一致")
        if (delivered or {}).get("stage") == "analysis" or receipt.get("stage") == "analysis":
            upstream = (delivered or {}).get("primary_workbook_sha256")
            returned_upstream = receipt.get("primary_workbook_sha256")
            if not is_sha256(upstream) or not is_sha256(returned_upstream):
                issues.append("1.1 analysis配置/回执必须绑定primary_workbook_sha256")
            elif str(upstream).lower() != str(returned_upstream).lower():
                issues.append("RUN_RECEIPT.primary_workbook_sha256与已交付RUN_CONFIG不一致")
    issues.extend(auxiliary_receipt_issues(receipt, delivered or {}))
    issues.extend(comparison_receipt_issues(receipt, delivered or {}))
    issues.extend(primary_quality_receipt_issues(receipt, delivered or {}))
    issues.extend(scale_receipt_issues(receipt, delivered or {}))
    return issues


def _boolean_gate(workbook: Path | bytes, sheet: str, column: str) -> tuple[bool, list[str]]:
    book = openpyxl.load_workbook(io.BytesIO(workbook) if isinstance(workbook, bytes) else workbook,
                                 read_only=True, data_only=True)
    try:
        if sheet not in book.sheetnames:
            return False, [f"缺少{sheet}工作表"]
        rows = list(book[sheet].iter_rows(values_only=True))
        if not rows:
            return False, [f"{sheet}为空"]
        headers = [str(item) if item is not None else "" for item in rows[0]]
        if column not in headers:
            return False, [f"{sheet}缺少{column}列"]
        index = headers.index(column)
        failures = [
            str(row[0]) for row in rows[1:]
            if row and as_bool(row[index] if len(row) > index else None) is not True
        ]
        return not failures, [f"{sheet}未通过: {item}" for item in failures]
    finally:
        book.close()


def _evidence_sheet_issues(book: openpyxl.Workbook, sheet: str, required: tuple[str, ...]) -> list[str]:
    if sheet not in book.sheetnames or not hasattr(book[sheet], "iter_rows"):
        return [f"预处理工作簿缺少工作表: {sheet}"]
    rows = list(book[sheet].iter_rows(values_only=True))
    if len(rows) < 2:
        return [f"{sheet}必须包含表头和至少一行实质证据"]
    headers = [str(item).strip() if item is not None else "" for item in rows[0]]
    missing = [column for column in required if column not in headers]
    issues = [f"{sheet}缺少列: {column}" for column in missing]
    if not any(any(value not in (None, "") for value in row) for row in rows[1:]):
        issues.append(f"{sheet}没有实质数据")
    return issues


def _plot_source_issues(sheet, references):
    """Resolve all index rows for one source in a single pass over its observations."""
    issues = []
    rows = sheet.iter_rows()
    headers = [str(cell.value).strip() if cell.value is not None and cell.data_type != "e" else ""
               for cell in next(rows, ())]
    named = {index for index, name in enumerate(headers) if name}
    observation_columns = named
    if sheet.title == "处理前后对比":
        observation_columns = {i for i, name in enumerate(headers) if name in ("处理前", "处理后")}
    pending = {}
    for label, fields in references:
        unresolved = [f"{role}={name}" for role, name in fields if headers.count(name) != 1]
        if unresolved:
            issues.append(f"{label}在{sheet.title}中找不到唯一字段: " + "、".join(unresolved))
            continue
        columns = frozenset(headers.index(name) for _, name in fields)
        pending.setdefault(columns, []).append(label)
    for row in rows:
        if not pending:
            break
        values = {i for i, cell in enumerate(row) if i in named and cell.data_type != "e"
                  and WORKBOOK_VALIDATION._substantive(cell.value)}
        if values & observation_columns:
            for columns in list(pending):
                if columns <= values:
                    del pending[columns]
    for columns, labels in pending.items():
        fields = "、".join(headers[i] for i in sorted(columns))
        for label in labels:
            issues.append(f"{label}引用的工作表{sheet.title}无匹配的底层数据行"
                          + (f"（{fields}）" if fields else ""))
    return issues


def _plot_index_issues(book):
    required = PREPROCESSING_EVIDENCE_SHEETS["绘图数据索引"]
    selectors = ("横轴字段", "处理前字段", "处理后字段", "分组字段", "验证字段")
    rows = book["绘图数据索引"].iter_rows()
    headers = [str(cell.value).strip() if cell.value is not None else "" for cell in next(rows)]
    duplicate = [name for name in (*required, *selectors) if headers.count(name) > 1]
    if duplicate:
        return ["绘图数据索引列名重复: " + "、".join(duplicate)]
    positions = {name: headers.index(name) for name in (*required, *selectors) if name in headers}
    issues = []
    sources = {}
    for number, row in enumerate(rows, 2):
        if not any(cell.value is not None and str(cell.value).strip() for cell in row):
            continue
        entry = {name: str(row[i].value).strip() if i < len(row) and row[i].value is not None else ""
                 for name, i in positions.items()}
        label = f"绘图数据索引第{number}行（{entry['图组']}）"
        invalid = [name for name, i in positions.items() if i < len(row) and row[i].data_type == "e"]
        if invalid:
            issues.append(f"{label}含错误单元格: " + "、".join(invalid))
            continue
        missing = [name for name in required if not entry[name]]
        if missing:
            issues.append(f"{label}缺少: " + "、".join(missing))
            continue
        source = entry["源工作表"]
        if source not in book.sheetnames:
            issues.append(f"{label}引用不存在的工作表: {source}")
        elif not hasattr(book[source], "iter_rows"):
            issues.append(f"{label}引用非数据工作表: {source}")
        elif source in PREPROCESSING_EVIDENCE_SHEETS and source != "处理前后对比":
            issues.append(f"{label}引用管理工作表{source}，需要真实底层数据")
        else:
            fields = [(name, entry[name]) for name in selectors if entry.get(name)]
            sources.setdefault(source, []).append((label, fields))
    if not issues and not sources:
        issues.append("绘图数据索引至少必须登记一个源工作表")
    for source, references in sources.items():
        issues.extend(_plot_source_issues(book[source], references))
    return issues


def preprocessing_passed(workbook: Path | bytes) -> tuple[bool, list[str]]:
    book = openpyxl.load_workbook(io.BytesIO(workbook) if isinstance(workbook, bytes) else workbook,
                                 read_only=True, data_only=True)
    try:
        issues: list[str] = []
        for sheet, required_columns in PREPROCESSING_EVIDENCE_SHEETS.items():
            issues.extend(_evidence_sheet_issues(book, sheet, required_columns))
        if issues:
            return False, list(dict.fromkeys(issues))

        issues.extend(_plot_index_issues(book))
        gate_passed, gate_issues = _boolean_gate(workbook, "预处理质量门", "是否通过")
        issues.extend(gate_issues)
        return gate_passed and not issues, list(dict.fromkeys(issues))
    finally:
        book.close()


def quality_passed(workbook: Path | bytes) -> tuple[bool, list[str]]:
    return _boolean_gate(workbook, "主结果质量门", "是否通过")


def analysis_passed(workbook: Path | bytes, *, comparison_methods=(), ordinary_experiments=None) -> tuple[bool, str, list[str]]:
    book = openpyxl.load_workbook(io.BytesIO(workbook) if isinstance(workbook, bytes) else workbook,
                                 read_only=True, data_only=True)
    try:
        required = {"分析设计", "结论稳定性汇总"}
        missing = sorted(required - set(book.sheetnames))
        if missing:
            return False, "failed", [f"缺少工作表: {missing}"]
        rows = list(book["结论稳定性汇总"].iter_rows(values_only=True))
        if len(rows) < 2:
            return False, "failed", ["结论稳定性汇总无实质数据"]
        headers = [str(item) if item is not None else "" for item in rows[0]]
        if "是否保持" not in headers:
            return False, "failed", ["结论稳定性汇总缺少是否保持列"]
        index = headers.index("是否保持")
        method_index = headers.index("分析方法") if "分析方法" in headers else None
        id_column = headers.index("检验ID") if "检验ID" in headers else None
        disposition_column = headers.index("主张处置") if "主张处置" in headers else None
        registered = ordinary_experiments if isinstance(ordinary_experiments, list) else ()
        by_id = {item["id"]: item for item in registered
                 if isinstance(item, Mapping) and isinstance(item.get("id"), str)}
        required_claims = {item["claim"] for item in by_id.values()
                           if item.get("required", True) and isinstance(item.get("claim"), str)}
        has_summary_rows = False
        unstable = False
        for row_number, row in enumerate(rows[1:], start=2):
            if not any(value is not None and str(value).strip() for value in row):
                continue
            if method_index is not None and len(row) > method_index and row[method_index] in comparison_methods:
                has_summary_rows = True  # The dedicated comparison gate adjudicates its own conclusions.
                continue
            if ordinary_experiments is not None:
                identifier = row[id_column] if id_column is not None else None
                experiment = by_id.get(identifier)
                if experiment is None:
                    continue
                if not experiment.get("required", True):
                    # Optional evidence can refute the same frozen claim, but cannot
                    # stand in for a required result or overturn a different claim.
                    claim = experiment.get("claim")
                    disposition = row[disposition_column] if disposition_column is not None else None
                    if (isinstance(claim, str) and claim in required_claims
                            and disposition in ("modify", "reject") and as_bool(row[index]) is False):
                        unstable = True
                    continue
            has_summary_rows = True
            verdict = as_bool(row[index] if len(row) > index else None)
            if verdict is None:
                return False, "failed", [f"结论稳定性汇总第{row_number}行的是否保持必须为明确布尔值"]
            unstable = unstable or verdict is False
        if not has_summary_rows:
            return False, "failed", ["结论稳定性汇总无实质数据"]
        if unstable:
            return False, "redo_required", ["存在核心结论未保持"]
        return True, "passed", []
    finally:
        book.close()


def validate_execution_evidence(
    config: dict[str, Any], state: dict[str, Any], entry: dict[str, Any], stage: str
) -> list[str]:
    issues: list[str] = current_format_issues(config, state, receipt=True)
    if config.get("execution_owner") != "user":
        issues.append("execution_owner必须为user")
    if config.get("execution_profile") != "full_fidelity":
        issues.append("execution_profile必须为full_fidelity")
    if as_bool(config.get("fallback_used")) is not False:
        issues.append("fallback_used必须为false")
    for flag in FALSE_FLAGS:
        if as_bool(config.get(flag)) is not False:
            issues.append(f"{flag}必须为false")

    if stage == "preprocessing":
        preprocessing = state.get("preprocessing") or {}
        if preprocessing.get("decision") != "project_level":
            issues.append("只有preprocessing.decision=project_level时才允许验收数据预处理结果.xlsx")
        expected_code_hash = preprocessing.get("code_sha256")
        expected_data_hash = ((state.get("data") or {}).get("version_hashes") or {}).get("preprocessing_input")
    else:
        expected_code_hash = (
            entry.get("analysis_code_sha256") if stage == "analysis"
            else entry.get("primary_code_sha256")
        )
        expected_data_hash = entry.get("data_hash")
        decision = str(((state.get("preprocessing") or {}).get("decision", "")))
        if decision not in VALID_DECISIONS:
            issues.append("项目状态缺少有效preprocessing.decision")
        if stage == "primary" and decision == "project_level":
            preprocessing = state.get("preprocessing") or {}
            if preprocessing.get("status") != "accepted" or preprocessing.get("quality_status") != "passed":
                issues.append("project_level项目的预处理工作簿尚未accepted/passed")

    if not expected_code_hash:
        issues.append("项目状态缺少已交付代码哈希")
    elif str(config.get("code_sha256", "")).lower() != str(expected_code_hash).lower():
        issues.append("工作簿code_sha256与已交付代码不一致")
    if not expected_data_hash:
        issues.append("项目状态缺少代码交付时锁定的数据哈希")
    elif config.get("run_receipt_version") != CURRENT_RECEIPT_VERSION and str(config.get("data_sha256", "")).lower() != str(expected_data_hash).lower():
        issues.append("工作簿data_sha256与代码交付时锁定的数据哈希不一致")
    return issues


def ordinary_experiment_issues(delivered, analysis_methods, schema, *, require_current, receipt=None):
    """Check a source-bound declaration against the selected question's registered ordinary methods."""
    config = delivered or {}
    methods = analysis_methods if isinstance(analysis_methods, (list, tuple)) else ()
    active = WORKBOOK_VALIDATION.required_ordinary_sheets(schema["result_analysis_workbook"], methods)
    issues = ordinary_protocol_issues(config, required=bool(require_current and active), receipt=receipt)
    if require_current and active and ORDINARY_ROWS not in config:
        issues.append("已激活普通深化方法缺少冻结实验: " + "、".join(sorted(active)))
    if ORDINARY_ROWS in config:
        issues.extend(WORKBOOK_VALIDATION.ordinary_experiment_plan_issues(
            config[ORDINARY_ROWS], schema=schema, analysis_methods=methods if require_current else (),
        ))
    return issues


def _workbook_schema_issues(captured_workbook: bytes, entry: Mapping[str, Any], stage: str,
                            observed: dict[str, Any], *,
                            require_ordinary_method_coverage: bool,
                            ordinary_coverage_only: bool = False, delivered=None, receipt=None,
                            source_unavailable: bool = False) -> tuple[list[str], bool]:
    """Check captured workbook bytes without requiring execution prerequisites."""
    schema_path = Path(SCRIPT_DIR).parent / "core/workbook_schema.yaml"
    schema_bytes = schema_path.read_bytes()
    observed["skill"]["core/workbook_schema.yaml"] = hashlib.sha256(schema_bytes).hexdigest()
    binding_issues = []
    try:
        schema = yaml.safe_load(schema_bytes)
        experiments = (delivered or {}).get(ORDINARY_ROWS)
        if not source_unavailable:
            binding_issues = ordinary_experiment_issues(
                delivered, entry.get("analysis_methods") if stage == "analysis" else (), schema,
                require_current=stage == "analysis" and require_ordinary_method_coverage, receipt=receipt,
            )
        if ordinary_coverage_only:
            WORKBOOK_VALIDATION.validate_ordinary_method_coverage(
                captured_workbook, schema=schema, analysis_methods=entry.get("analysis_methods") or (),
            )
            return binding_issues, True
        classification = entry.get("classification")
        legacy_types = entry.get("problem_types")
        capabilities = entry.get("capabilities")
        for field, value in (("classification", classification), ("problem_types", legacy_types),
                             ("capabilities", capabilities), ("analysis_comparison", entry.get("analysis_comparison"))):
            if value is not None and not isinstance(value, Mapping):
                return [f"工作簿结构Schema未通过: subproblem.{field}必须为mapping"], False
        classification = classification or {}
        legacy_types = legacy_types or {}
        structures = classification.get("structures")
        secondary = legacy_types.get("secondary")
        methods = entry.get("analysis_methods")
        for field, value in (("classification.structures", structures), ("problem_types.secondary", secondary),
                             ("analysis_methods", methods)):
            if value is not None and not isinstance(value, (list, tuple)):
                return [f"工作簿结构Schema未通过: subproblem.{field}必须为列表"], False
        problem_types = tuple(item for item in (
            legacy_types.get("primary"), *(secondary or [])) if item)
        WORKBOOK_VALIDATION.validate_workbook_file(
            captured_workbook, "solution" if stage == "primary" else "result_analysis",
            schema=schema, problem_types=problem_types,
            capabilities=capabilities, objective=classification.get("objective"),
            structures=structures or (), require_quality_passed=False,
            analysis_methods=methods or (), comparison_plan=entry.get("analysis_comparison"),
            ordinary_experiments=experiments,
            require_ordinary_method_coverage=require_ordinary_method_coverage,
        )
    except (ValueError, OSError, KeyError, TypeError) as exc:
        return [*binding_issues, f"工作簿结构Schema未通过: {exc}"], True
    return binding_issues, True


def _execution_read_issues(root: Path, observed: dict[str, Any]) -> list[str]:
    """Report changed execution bytes; immutable workbook/authority guards stay strict."""
    CONFORMANCE.assert_observed(root, {"skill": observed.get("skill", {})})
    try:
        CONFORMANCE.assert_observed(root, {"project": observed.get("project", {})})
    except PROJECT_TX.ReadSetConflictError as exc:
        return [f"回执源码/输入读取期间发生变化: {exc}"]
    return []


def _incomplete_workbook_issues(
    captured_workbook: bytes, state: dict[str, Any], key: str, stage: str,
    config: dict[str, Any], observed: dict[str, Any], delivered: dict[str, Any] | None,
    *, require_ordinary_method_coverage: bool,
) -> tuple[list[str], bool, list[str]]:
    """Separate candidate counterexamples from unverified State context diagnostics."""
    entry = {} if stage == "preprocessing" else (state.get("subproblems") or {}).get(key, {})
    issues = configuration_map(captured_workbook)[1]
    # These prerequisites describe missing project metadata or pending upstream
    # work, not a contradiction in the candidate bytes. The caller still
    # reports them, but they cannot manufacture a stale event on their own.
    unverified_prerequisites = {
        "项目状态缺少已交付代码哈希", "项目状态缺少代码交付时锁定的数据哈希",
        "项目状态缺少有效preprocessing.decision",
        "只有preprocessing.decision=project_level时才允许验收数据预处理结果.xlsx",
        "project_level项目的预处理工作簿尚未accepted/passed",
    }
    issues.extend(issue for issue in validate_execution_evidence(config, state, entry, stage)
                  if issue not in unverified_prerequisites)
    if delivered is not None:
        issues.extend(validate_run_receipt_binding(config, delivered))
    negative_analysis = False
    context_diagnostics: list[str] = []
    if stage == "preprocessing":
        issues.extend(preprocessing_passed(captured_workbook)[1])
    else:
        schema_issues, context_valid = _workbook_schema_issues(
            captured_workbook, entry, stage, observed,
            require_ordinary_method_coverage=require_ordinary_method_coverage, delivered=delivered, receipt=config,
            source_unavailable=delivered is None,
        )
        if context_valid:
            issues.extend(schema_issues)
        else:
            context_diagnostics.extend(schema_issues)
        if stage == "primary":
            issues.extend(quality_passed(captured_workbook)[1])
            numerical_path = Path(SCRIPT_DIR).parent / "core/numerical_verification_contract.yaml"
            numerical_bytes = numerical_path.read_bytes()
            observed["skill"]["core/numerical_verification_contract.yaml"] = hashlib.sha256(numerical_bytes).hexdigest()
            force_strict = True if (config.get("primary_quality_protocol_version")
                                    or (delivered or {}).get("primary_quality_protocol_version")) else None
            capabilities = entry.get("capabilities")
            if capabilities is None or isinstance(capabilities, Mapping):
                issues.extend(NUMERICAL_VALIDATION.validate_primary_numerical_evidence(
                    captured_workbook, capabilities or {}, force_strict=force_strict,
                    contract=yaml.safe_load(numerical_bytes))[1])
        else:
            if ORDINARY_VERSION in config and delivered is None:
                # The source alone distinguishes a failed optional trial from a rejected core claim.
                context_diagnostics.append("普通深化实验缺少可读取的已交付源码，无法判定主张处置")
                return list(dict.fromkeys(issues)), False, context_diagnostics
            _, result_status, analysis_issues = analysis_passed(
                captured_workbook, ordinary_experiments=(delivered or {}).get(ORDINARY_ROWS), comparison_methods=(
                    {"model_comparison", "algorithm_comparison", "多模型检验", "同模型多算法检验"}
                    if COMPARISON.present(entry) else ()))
            negative_analysis = result_status == "redo_required" and context_valid and not issues
            if result_status == "failed" or negative_analysis:
                issues.extend(analysis_issues)
    return list(dict.fromkeys(issues)), negative_analysis, context_diagnostics


def _receipt_context(root: Path, state: dict[str, Any], key: str, stage: str, receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Observe availability and actual drift without qualifying or executing code.

    Missing files cannot distinguish a partial assistant copy from a damaged
    project. They withhold acceptance, not manufacture a failed numerical run.
    Invalid paths, malformed declarations and observed hash conflicts remain
    blocking diagnostics. Only hashes actually read can seed stale transitions.
    """
    result: dict[str, Any] = {
        "unavailable": [], "issues": [], "events": set(),
        "observed_sources": {"project": {}, "skill": {}},
    }
    entries = state.get("subproblems") or {}
    entry = entries.get(key) or {}

    def observe_file(relative: Any, label: str) -> tuple[Path | None, str | None]:
        if not isinstance(relative, str) or not relative:
            result["unavailable"].append(f"{label}路径尚未提供")
            return None, None
        try:
            path = STAGE_CODE._relative_path(root, relative)
            if not path.exists():
                result["unavailable"].append(f"{label}尚不可用: {relative}")
                CONFORMANCE.merge_read_sets(result["observed_sources"], {
                    "project": {path.relative_to(root).as_posix(): None}})
                return None, None
            if not path.is_file():
                raise ValueError(f"{label}不是文件: {relative}")
            digest = sha256_file(path)
            CONFORMANCE.merge_read_sets(result["observed_sources"], {
                "project": {path.relative_to(root).as_posix(): digest}})
            return path, digest
        except PermissionError as exc:
            # The path exists but its bytes were not observed. Do not record a
            # false missing=None identity for an inaccessible file.
            result["unavailable"].append(f"{label}尚不可读取: {relative}: {exc}")
        except FileNotFoundError:
            result["unavailable"].append(f"{label}尚不可用: {relative}")
            CONFORMANCE.merge_read_sets(result["observed_sources"], {
                "project": {path.relative_to(root).as_posix(): None}})
        except (OSError, ValueError, TypeError) as exc:
            result["issues"].append(f"{label}无法核验: {exc}")
        return None, None

    stages = ("primary", "analysis") if stage == "analysis" else (stage,)
    for current in stages:
        holder = (state.get("preprocessing") or {}) if current == "preprocessing" else entry
        field = "result_analysis_code" if current == "analysis" else "code"
        hash_field = ("analysis_code_sha256" if current == "analysis" else
                      "code_sha256" if current == "preprocessing" else "primary_code_sha256")
        if (not holder.get(field) and current != "preprocessing"
                and not current_project(state) and not receipt.get("run_receipt_version")):
            continue  # Historical unversioned reads do not acquire new source requirements.
        source, digest = observe_file(holder.get(field), f"{current}已交付源码")
        if source is None:
            continue
        expected = holder.get(hash_field)
        event = "analysis_code_changed" if current == "analysis" else "primary_code_changed"
        if is_sha256(expected) and digest != str(expected).lower():
            result["events"].add("preprocessing_changed" if current == "preprocessing" else event)
            result["issues"].append(f"{current}已交付源码当前SHA-256与登记身份不一致")
        try:
            # This availability observation is not a second unbounded source
            # parser. Oversized sources remain subject to the original gate.
            if source.stat().st_size > 2 * 1024 * 1024:
                continue
            source_bytes = source.read_bytes()
            CONFORMANCE.merge_read_sets(result["observed_sources"], {"project": {
                source.relative_to(root).as_posix(): hashlib.sha256(source_bytes).hexdigest()}})
            _, config = RUN_CONFIG_PARSER.parse_embedded_config(
                source_bytes.decode("utf-8-sig", errors="strict"),
                messages=RUN_CONFIG_PARSER.RETURNED_EXECUTION_MESSAGES,
                backend="matlab" if source.suffix.lower() == ".m" else "python")
        except (FileNotFoundError, PermissionError) as exc:
            result["unavailable"].append(f"{current}源码读取未完成: {exc}")
            continue
        except (OSError, ValueError, SyntaxError, UnicodeError) as exc:
            execution = holder.get("solver_execution")
            if (current == "preprocessing" or receipt.get("run_receipt_version")
                    or isinstance(execution, Mapping) and execution.get(current)):
                result["issues"].append(f"{current}源码配置无法读取: {exc}")
            continue
        result["issues"].extend(current_format_issues(config, state))
        dependencies = config.get("code_dependencies")
        if isinstance(dependencies, (list, tuple)):
            for dependency in dependencies:
                if not isinstance(dependency, Mapping) or set(dependency) != {"path", "sha256"}:
                    continue  # Original source-binding validation rejects this declaration.
                _, actual = observe_file(dependency.get("path"), f"{current}源码依赖")
                if actual and is_sha256(dependency.get("sha256")) and actual != str(dependency["sha256"]).lower():
                    result["events"].add("preprocessing_changed" if current == "preprocessing" else event)
                    result["issues"].append(f"{current}源码依赖当前SHA-256与已交付身份不一致")
        if current != "preprocessing" and not is_source_receipt(config.get("run_receipt_protocol_version")):
            continue  # Do not impose current input declarations on historical readers.
        # Observe each declared path, including absence, before aggregate input
        # validation. One missing file must not hide later aliases or changed
        # files, and every observation participates in the write transaction.
        for field in ("data_paths", "auxiliary_data_paths"):
            declared = config.get(field)
            if isinstance(declared, (list, tuple)):
                for relative in declared:
                    observe_file(relative, f"{current}实际输入")
        observation: dict[str, Any] = {}
        try:
            if current_config(config):
                observation = observe_inputs(root, config, state)
                CONFORMANCE.merge_read_sets(result["observed_sources"], observation["observed_sources"])
            elif current == "preprocessing":
                actual, raw_hashes = observe_preprocessing_inputs(root, config)
                CONFORMANCE.merge_read_sets(result["observed_sources"], {"project": raw_hashes})
                observation = {"paths": list(raw_hashes), "data_sha256": actual, "issues": []}
            else:
                observation = observe_inputs(root, config, state)
        except InputUnavailableError as exc:
            observation = exc.observation
            result["unavailable"].append(f"{current}实际输入尚不可用: {exc}")
            # A missing base input must not mask independently observable
            # auxiliary drift. This still calls the strict path/alias reader.
            if config.get("auxiliary_data_paths"):
                try:
                    auxiliaries = input_files(root, config["auxiliary_data_paths"])
                    observation["auxiliary_data_sha256"] = combined_hash(auxiliaries, root)
                except InputUnavailableError:
                    pass
                except PermissionError as auxiliary_exc:
                    result["unavailable"].append(f"{current}辅助输入读取未完成: {auxiliary_exc}")
                except (OSError, ValueError, TypeError) as auxiliary_exc:
                    result["issues"].append(f"{current}辅助输入无法核验: {auxiliary_exc}")
        except (FileNotFoundError, PermissionError) as exc:
            result["unavailable"].append(f"{current}实际输入读取未完成: {exc}")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            result["issues"].append(f"{current}实际输入无法核验: {exc}")
        result["issues"].extend(observation.get("issues", []))
        for relative in (*observation.get("paths", []), *observation.get("auxiliary_data_paths", [])):
            observe_file(relative, f"{current}实际输入")
        if current_config(config):
            expected_input = (((state.get("data") or {}).get("version_hashes") or {}).get("preprocessing_input")
                              if current == "preprocessing" else entry.get("data_hash"))
            if observation.get("semantic_data_sha256") and observation["semantic_data_sha256"] != expected_input:
                result["events"].add("preprocessing_changed" if current == "preprocessing" else "data_changed")
                result["issues"].append(f"{current} 输入内容与交付登记不一致")
            saved = holder if current == "preprocessing" else (entry.get("solver_execution") or {}).get(current, {})
            auxiliary = observation.get("semantic_auxiliary_data_sha256")
            if auxiliary and auxiliary != saved.get("delivery_auxiliary_sha256"):
                result["events"].add("analysis_inputs_changed" if current == "analysis" else "data_changed")
                result["issues"].append(f"{current} 辅助输入与交付登记不一致")
            if observation.get("observed_sources"):
                CONFORMANCE.merge_read_sets(result["observed_sources"], observation["observed_sources"])
            continue
        actual = observation.get("data_sha256")
        if actual and is_sha256(config.get("data_sha256")) and actual != str(config["data_sha256"]).lower():
            result["events"].add("preprocessing_changed" if current == "preprocessing" else "data_changed")
            if current == "preprocessing":
                result["issues"].append("预处理原始输入当前SHA-256与已交付RUN_CONFIG不一致")
        auxiliary = observation.get("auxiliary_data_sha256")
        if auxiliary and auxiliary != str(config.get("auxiliary_data_sha256", "")).lower():
            result["events"].add("analysis_inputs_changed" if current == "analysis" else "data_changed")
    if stage == "analysis":
        _, actual = observe_file(entry.get("solution_workbook"), "accepted主工作簿")
        expected = (entry.get("validated_artifact_hashes") or {}).get("solution_workbook")
        if actual and is_sha256(expected) and actual != str(expected).lower():
            result["events"].add("solution_workbook_changed")
            result["issues"].append("accepted主工作簿当前SHA-256与已验收身份不一致")
    preprocessing = state.get("preprocessing") or {}
    if stage != "preprocessing" and preprocessing.get("decision") == "project_level":
        _, actual = observe_file(preprocessing.get("workbook") or "数据预处理/数据预处理结果.xlsx", "accepted预处理工作簿")
        expected = preprocessing.get("workbook_sha256")
        if actual and is_sha256(expected) and actual != str(expected).lower():
            result["events"].add("preprocessing_changed")
            result["issues"].append("accepted预处理工作簿当前SHA-256与已验收身份不一致")
    return result


def _preserve_observed_drift(root: Path, state: dict[str, Any], key: str, stage: str,
                             workbook: Path, workbook_hash: str, context: dict[str, Any]) -> None:
    """Invalidate only demonstrated changes while an incomplete receipt stays pending."""
    entry = (state.get("subproblems") or {}).get(key) or {}
    holder = (state.get("preprocessing") or {}) if stage == "preprocessing" else entry
    field = "result_analysis_workbook" if stage == "analysis" else "workbook" if stage == "preprocessing" else "solution_workbook"
    hashes = holder.get("validated_artifact_hashes") or {}
    expected = holder.get("workbook_sha256") if stage == "preprocessing" else hashes.get(field)
    relative = holder.get(field)
    if (isinstance(relative, str) and (root / relative).resolve() == workbook
            and is_sha256(expected) and workbook_hash != str(expected).lower()):
        context["events"].add("preprocessing_changed" if stage == "preprocessing" else
                              "analysis_workbook_changed" if stage == "analysis" else "solution_workbook_changed")
    if not context["events"]:
        return
    contract_path = Path(SCRIPT_DIR).parent / "core/state_transition_contract.yaml"
    raw = contract_path.read_bytes()
    context["observed_sources"]["skill"]["core/state_transition_contract.yaml"] = hashlib.sha256(raw).hexdigest()
    CONFORMANCE.assert_observed(root, context["observed_sources"])
    contract = yaml.safe_load(raw)
    events = set(context["events"])
    if "preprocessing_changed" in events:
        preprocessing = state.setdefault("preprocessing", {})
        preprocessing["status"] = "stale"
        preprocessing["quality_status"] = "pending"
        for question in state.get("subproblems") or {}:
            STATE_TRANSITIONS.apply_transition(state, event="data_changed", source_question=question, contract=contract)
        events.remove("preprocessing_changed")
    if key in (state.get("subproblems") or {}):
        for event in sorted(events):
            STATE_TRANSITIONS.apply_transition(state, event=event, source_question=key, contract=contract)


def _workbook_path(root: Path, workbook: Path) -> Path:
    """Expand a project root alias while preserving the member name for transaction checks."""
    if not workbook.is_absolute():
        return root / workbook
    if workbook.is_relative_to(root):
        return workbook
    for parent in reversed(workbook.parents):
        if parent.resolve() == root:
            return root / workbook.relative_to(parent)
    return workbook


def validate_one(root: Path, workbook: Path, state: dict[str, Any], write: bool, *,
                 conformance_read_set: dict | None = None) -> list[str]:
    root = root.resolve()
    retired = _retired_workbook_path_issue(root, workbook)
    if retired:
        return [retired]
    try:
        ARTIFACT_IDENTITY.validate_project_artifact_names(state, project_root=root)
    except ARTIFACT_IDENTITY.ArtifactIdentityError as exc:
        return [str(exc)]
    if state.get("project", {}).get("evidence_format") == "2.0.0":
        try:
            workbook = _workbook_path(root, workbook)
            workbook = PROJECT_TX._guarded_path(root, workbook.relative_to(root).as_posix())
        except (ValueError, PROJECT_TX.ProjectTransactionError) as exc:
            return [str(exc)]
        if workbook.relative_to(root).parts[0] == "_candidates":
            return ["候选工作簿通过 --workbook 指定，由晋升事务登记"]
        problem, stage, issues = workbook_identity(root, workbook)
        if issues:
            return issues
        _, _, old_hash = _accepted_workbook(state, problem, stage)
        if not workbook.is_file() or not old_hash:
            return ["正式工作簿缺少已验收摘要；请提交候选"]
        captured = _workbook_bytes(workbook)
        if hashlib.sha256(captured).hexdigest() != old_hash:
            return ["正式工作簿与已验收字节不符；新运行结果请放入 _candidates/<run-id>/"]
        read_set = conformance_read_set if conformance_read_set is not None else {"project": {}, "skill": {}}
        issues = _validate_one(root, workbook, state, False, conformance_read_set=read_set, captured=captured)
        CONFORMANCE.assert_observed(root, read_set)
        return issues
    return _validate_one(root, workbook.resolve(), state, write, conformance_read_set=conformance_read_set)


def _validate_one(root: Path, workbook: Path, state: dict[str, Any], write: bool, *,
                  conformance_read_set: dict | None = None, official: Path | None = None,
                  captured: bytes | None = None, candidate_rejections: list[str] | None = None) -> list[str]:
    if not workbook.is_relative_to(root):
        return ["工作簿路径越出项目根目录"]
    problem, stage, identity_issues = workbook_identity(root, official or workbook)
    if identity_issues:
        return identity_issues
    key = question_key(problem)
    entry = {} if stage == "preprocessing" else (state.get("subproblems") or {}).get(key, {})
    comparison_observed = {"project": {}, "skill": {}}
    comparison_active = COMPARISON.present(entry) or (COMPARISON._metadata_present(captured)
                         if captured is not None else COMPARISON.workbook_present(workbook))
    try:
        if captured is not None:
            captured_workbook = captured
            if comparison_active:
                COMPARISON.candidate_preflight(captured, comparison_observed)
        else:
            captured_workbook = (COMPARISON.capture_workbook(root, workbook, comparison_observed)
                                 if comparison_active else workbook.read_bytes())
    except OSError as exc:
        return [f"工作簿无法读取: {exc}"]
    workbook_hash = hashlib.sha256(captured_workbook).hexdigest()
    require_ordinary_method_coverage = stage == "analysis" and (
        write or not ANALYSIS_PREREQUISITES.accepted_analysis_workbook_matches(
            root, entry, workbook, workbook_sha256=workbook_hash)
    )
    workbook_observed = {"project": {workbook.relative_to(root).as_posix(): workbook_hash}, "skill": {}}
    # Recheck captured metadata too: a changed candidate cannot lose strict
    # activation merely because the initial discovery read lacked the marker.
    if not comparison_active and COMPARISON._metadata_present(captured_workbook):
        comparison_active = True
        CONFORMANCE.merge_read_sets(comparison_observed, workbook_observed)
        COMPARISON.candidate_preflight(captured_workbook, comparison_observed)
    if conformance_read_set is not None:
        CONFORMANCE.merge_read_sets(conformance_read_set, workbook_observed)
    config, issues = configuration_map(captured_workbook)

    configured_stage = str(config.get("stage", ""))
    configured_problem = str(config.get("problem_name", ""))
    if configured_stage != stage:
        issues.append(f"运行配置stage={configured_stage or '<missing>'}与工作簿文件名对应{stage}阶段不一致")
    if configured_problem != problem:
        issues.append("运行配置problem_name与工作簿目录/文件名不一致")
    if configured_stage != stage or configured_problem != problem:
        return list(dict.fromkeys(issues))

    context = _receipt_context(root, state, key, stage, config)
    incomplete = bool(context["unavailable"])
    context["observed_sources"]["project"].update(workbook_observed["project"])
    if conformance_read_set is not None:
        CONFORMANCE.merge_read_sets(conformance_read_set, context["observed_sources"])
    issues.extend(context["issues"])
    execution_observed = deepcopy(context["observed_sources"])
    execution_observed["project"].pop(workbook.relative_to(root).as_posix(), None)
    inspected_state = deepcopy(state) if incomplete else state
    if write and not incomplete:
        CONFORMANCE.assert_observed(root, workbook_observed)
        issues.extend(_execution_read_issues(root, execution_observed))
    try:
        issues = _validate_captured_receipt(
            root, workbook, inspected_state, write and not incomplete,
            stage=stage, key=key, config=config, issues=issues,
            captured_workbook=captured_workbook, workbook_hash=workbook_hash,
            workbook_observed=workbook_observed, comparison_observed=comparison_observed,
            conformance_read_set=conformance_read_set, incomplete_context=incomplete,
            registration_requested=write, execution_observed=execution_observed,
            require_ordinary_method_coverage=require_ordinary_method_coverage,
            candidate_rejections=candidate_rejections,
        )
    except (FileNotFoundError, PermissionError) as exc:
        if not incomplete:
            raise
        issues.append(f"验收来源读取未完成: {exc}")
    if incomplete:
        # Source/policy prerequisites can return before inspecting workbook
        # contents. Diagnose these independent current bytes even in a partial
        # assistant workspace; never infer numerical validity from old State.
        issues.extend(validate_execution_evidence(config, inspected_state, entry, stage))
        try:
            delivered, _ = delivered_stage_config(root, inspected_state, entry, stage)
        except (FileNotFoundError, PermissionError) as exc:
            delivered = None
            issues.append(f"已交付源码读取未完成: {exc}")
        local_issues, negative_analysis, context_diagnostics = _incomplete_workbook_issues(
            captured_workbook, inspected_state, key, stage, config, workbook_observed, delivered,
            require_ordinary_method_coverage=require_ordinary_method_coverage,
        )
        issues.extend(context_diagnostics)
        issues.extend(local_issues)
        if local_issues:
            # A real counterexample in the returned bytes invalidates current
            # use even when those same bytes were accepted historically. Keep
            # historical hashes; no qualification is acquired in this branch.
            context["events"].add("preprocessing_changed" if stage == "preprocessing" else
                                  "analysis_workbook_changed" if stage == "analysis" else "solution_workbook_changed")
            if negative_analysis and _uses_structured_rejection_policy(state):
                context["events"].add("analysis_conclusion_rejected")
        if conformance_read_set is not None:
            CONFORMANCE.merge_read_sets(conformance_read_set, workbook_observed)
        issues.extend(f"验收资料不完整，未写入结果失败: {item}" for item in context["unavailable"])
        if write:
            CONFORMANCE.merge_read_sets(context["observed_sources"], workbook_observed)
            CONFORMANCE.assert_observed(root, context["observed_sources"])
            _preserve_observed_drift(root, state, key, stage, workbook, workbook_hash, context)
            if conformance_read_set is not None:
                CONFORMANCE.merge_read_sets(conformance_read_set, context["observed_sources"])
    return list(dict.fromkeys(issues))


def _validate_captured_receipt(
    root: Path, workbook: Path, state: dict[str, Any], write: bool, *,
    stage: str, key: str, config: dict[str, Any], issues: list[str], captured_workbook: bytes,
    workbook_hash: str, workbook_observed: dict[str, Any], comparison_observed: dict[str, Any],
    conformance_read_set: dict | None, incomplete_context: bool,
    registration_requested: bool, execution_observed: dict[str, Any],
    require_ordinary_method_coverage: bool, candidate_rejections: list[str] | None,
) -> list[str]:
    entry = {} if stage == "preprocessing" else (state.get("subproblems") or {}).get(key, {})
    conformance = {"enabled": False, "observed_sources": {"project": {}, "skill": {}}}
    if stage != "preprocessing":
        conformance = CONFORMANCE.inspect_gate(root, state, key, stage, boundary="receipt", receipt=config)
        if conformance["issues"]:
            if not incomplete_context:
                return list(dict.fromkeys([*issues, *conformance["issues"]]))
            issues.extend(conformance["issues"])
        if conformance["enabled"]:
            conformance["observed_sources"]["project"][workbook.relative_to(root).as_posix()] = workbook_hash
            if conformance_read_set is not None:
                CONFORMANCE.merge_read_sets(conformance_read_set, conformance["observed_sources"])
    project_backend = None
    if stage != "preprocessing":
        execution = state.get("execution") or {}
        has_policy = isinstance(execution, Mapping) and bool(
            {"solver_backend", "solver_backend_selection_reason"} & set(execution))
        if registration_requested or has_policy:
            try:
                project_backend = STAGE_CODE.current_project_backend(state, required=True)
            except STAGE_CODE.StageCodeError as exc:
                return list(dict.fromkeys([*issues, str(exc)]))
        if project_backend is not None:
            if (not is_source_receipt(config.get("run_receipt_version"))
                    or config.get("solver_backend") != project_backend):
                return list(dict.fromkeys([
                    *issues, "项目后端与RUN_RECEIPT后端/协议不一致，不能登记当前工作簿",
                ]))
        if registration_requested:
            field = "code" if stage == "primary" else "result_analysis_code"
            hash_field = "primary_code_sha256" if stage == "primary" else "analysis_code_sha256"
            execution = entry.get("solver_execution") if isinstance(entry, Mapping) else None
            binding = execution.get(stage) if isinstance(execution, Mapping) else None
            if (not isinstance(entry, dict) or not entry.get(field) or not entry.get(hash_field)
                    or not isinstance(binding, Mapping) or not binding.get("bundle_sha256")):
                return list(dict.fromkeys([
                    *issues, f"{stage}缺少当前已交付源码及bundle绑定；历史工作簿不得重新登记",
                ]))
    if stage == "analysis":
        prerequisite_issues = ANALYSIS_PREREQUISITES.analysis_issues(
            root, state, entry, for_receipt=True,
            historical_workbook=workbook if not registration_requested else None,
            require_project_policy=registration_requested,
        )
        if prerequisite_issues:
            if not incomplete_context:
                return list(dict.fromkeys([*issues, *prerequisite_issues]))
            issues.extend(prerequisite_issues)
    issues.extend(validate_execution_evidence(config, state, entry, stage))
    delivered, delivered_issues = delivered_stage_config(root, state, entry, stage)
    issues.extend(delivered_issues)
    issues.extend(validate_run_receipt_binding(config, delivered))
    specification = None
    quality_observed = {"project": {}, "skill": {}}
    if stage == "primary":
        specification, quality_issues, quality_observed = PRIMARY_QUALITY.inspect_gate(
            root, state, key, delivered or {}, receipt=config, enforce_current_sib=registration_requested,
        )
        if quality_issues:
            return list(dict.fromkeys([*issues, *quality_issues]))
        if conformance_read_set is not None:
            CONFORMANCE.merge_read_sets(conformance_read_set, quality_observed)
    scale_plan, _ = inspect_scale_plan(delivered or {})
    if scale_plan is not None:
        issues.extend(scale_evidence_issues(
            captured_workbook, scale_plan, config, approved_specification=specification,
        ))
    if project_backend is not None and delivered is not None and delivered.get("solver_backend") != project_backend:
        return list(dict.fromkeys([
            *issues, "项目后端与已交付RUN_CONFIG后端不一致，不能登记当前工作簿",
        ]))
    modern = (is_source_receipt(config.get("run_receipt_version"))
              or is_source_receipt((delivered or {}).get("run_receipt_protocol_version")))
    full_schema_required = registration_requested or modern
    if stage != "preprocessing" and (full_schema_required or require_ordinary_method_coverage):
        schema_issues, context_valid = _workbook_schema_issues(
            captured_workbook, entry, stage, workbook_observed,
            require_ordinary_method_coverage=require_ordinary_method_coverage,
            ordinary_coverage_only=not full_schema_required, delivered=delivered, receipt=config,
        )
        issues.extend(schema_issues)
        if not context_valid:
            return list(dict.fromkeys(issues))
        if conformance_read_set is not None:
            CONFORMANCE.merge_read_sets(conformance_read_set, workbook_observed)
    role_observation = None
    if modern and delivered is not None:
        try:
            observed = observe_inputs(root, delivered, state)
            issues.extend(observed["issues"])
            if current_config(delivered):
                role_observation = observed
                CONFORMANCE.merge_read_sets(execution_observed, observed["observed_sources"])
                if conformance_read_set is not None:
                    CONFORMANCE.merge_read_sets(conformance_read_set, observed["observed_sources"])
                receipt_inputs = observed
                if current_project(state) and not registration_requested:
                    holder = (state["preprocessing"] if stage == "preprocessing"
                              else entry.get("solver_execution", {}).get(stage, {}))
                    receipt_inputs = accepted_receipt_observation(holder.get("input_members"), observed)
                issues.extend(role_receipt_issues(config, receipt_inputs))
                if stage == "preprocessing":
                    holder = state.get("preprocessing") or {}
                    fingerprint = STAGE_CODE.stage_code_fingerprint(root, root / holder["code"], delivered.get("code_dependencies", []))
                    if config.get("code_bundle_sha256") != holder.get("bundle_sha256") or fingerprint["bundle_sha256"] != holder.get("bundle_sha256"):
                        issues.append("预处理回执与已交付源码束不一致")

        except (OSError, ValueError, TypeError, KeyError) as exc:
            issues.append(f"回执实际输入无法核验: {exc}")
    if stage != "preprocessing":
        binding_issues = STAGE_CODE.validate_stage_binding(
            root, entry, stage, project_backend=project_backend)
        issues.extend(binding_issues)
        if write and project_backend is not None and (delivered_issues or binding_issues):
            return list(dict.fromkeys(issues))
        try:
            ARTIFACT_IDENTITY.canonicalize_entry_hashes(entry)
        except ARTIFACT_IDENTITY.ArtifactIdentityError as exc:
            issues.append(f"artifact identity alias conflict: {exc}")
        if modern:
            execution = entry.get("solver_execution")
            selection = execution.get(stage) if isinstance(execution, Mapping) else None
            expected_bundle = selection.get("bundle_sha256") if isinstance(selection, Mapping) else None
            if not expected_bundle or str(config.get("code_bundle_sha256", "")).lower() != str(expected_bundle).lower():
                issues.append("RUN_RECEIPT代码bundle与已交付源码集合不一致")
        if stage == "analysis" and delivered and delivered.get("primary_workbook_sha256"):
            expected_primary = (entry.get("validated_artifact_hashes") or {}).get("solution_workbook")
            if str(delivered["primary_workbook_sha256"]).lower() != str(expected_primary).lower():
                issues.append("分析配置绑定的主工作簿不是当前accepted版本")

    if stage == "preprocessing":
        passed, quality_issues = preprocessing_passed(captured_workbook)
        issues.extend(quality_issues)
        if write:
            CONFORMANCE.assert_observed(root, workbook_observed)
            issues.extend(_execution_read_issues(root, execution_observed))
            preprocessing = state.setdefault("preprocessing", {})
            accepted = not issues and passed
            preprocessing["status"] = "accepted" if accepted else "rejected"
            preprocessing["quality_status"] = "passed" if accepted else "failed"
            if accepted:
                if role_observation is not None:
                    preprocessing["input_members"] = role_observation["trusted_members"]
                preprocessing["workbook"] = workbook.relative_to(root).as_posix()
                preprocessing["workbook_sha256"] = workbook_hash
                state.setdefault("data", {})["active_source_mode"] = "preprocessed"
                state.setdefault("project", {})["current_phase"] = "solve_validate"
        return list(dict.fromkeys(issues))

    if stage == "primary":
        passed, quality_issues = quality_passed(captured_workbook)
        issues.extend(quality_issues)
        expected_protocol = "" if delivered is None else str(
            delivered.get("primary_quality_protocol_version", "")
        ).strip()
        workbook_protocol = str(config.get("primary_quality_protocol_version", "")).strip()
        if expected_protocol and workbook_protocol != expected_protocol:
            issues.append(
                "主工作簿primary_quality_protocol_version与已交付主求解代码不一致；"
                "不得通过省略标记降级为legacy质量门"
            )
        force_strict = True if current_config(delivered or {}) or expected_protocol or workbook_protocol else None
        numerical_path = Path(SCRIPT_DIR).parent / "core/numerical_verification_contract.yaml"
        numerical_bytes = numerical_path.read_bytes()
        workbook_observed["skill"]["core/numerical_verification_contract.yaml"] = hashlib.sha256(numerical_bytes).hexdigest()
        if conformance_read_set is not None:
            CONFORMANCE.merge_read_sets(conformance_read_set, workbook_observed)
        numerical_passed, numerical_issues, _ = NUMERICAL_VALIDATION.validate_primary_numerical_evidence(
            captured_workbook,
            entry.get("capabilities") or {},
            force_strict=force_strict,
            contract=yaml.safe_load(numerical_bytes),
            approved_specification=specification,
        )
        issues.extend(numerical_issues)
        passed = passed and numerical_passed
        if modern:
            issues.extend(STAGE_CODE.validate_stage_binding(root, entry, stage, project_backend=project_backend))
            issues.extend(ANALYSIS_PREREQUISITES.stage_input_issues(root, state, entry, stage))
        if conformance["enabled"]:
            repeated = CONFORMANCE.inspect_gate(root, state, key, stage, boundary="receipt", receipt=config)
            if repeated["issues"]:
                return list(dict.fromkeys([*issues, *repeated["issues"]]))
            try:
                CONFORMANCE.merge_read_sets(conformance["observed_sources"], repeated["observed_sources"])
                CONFORMANCE.assert_observed(root, conformance["observed_sources"])
                if conformance_read_set is not None:
                    CONFORMANCE.merge_read_sets(conformance_read_set, conformance["observed_sources"])
            except (OSError, ValueError, RuntimeError) as exc:
                return list(dict.fromkeys([*issues, f"conformance receipt read-set conflict: {exc}"]))
        try:
            CONFORMANCE.assert_observed(root, quality_observed)
        except PROJECT_TX.ReadSetConflictError as exc:
            detail = f"{key} PQS: approved framework changed during receipt validation: {exc}"
            return list(dict.fromkeys([*issues, detail]))
        if write:
            CONFORMANCE.assert_observed(root, workbook_observed)
            issues.extend(_execution_read_issues(root, execution_observed))
            old_hash = (entry.get("validated_artifact_hashes") or {}).get("solution_workbook") or (
                entry.get("artifact_hashes") or {}).get("solution_workbook")
            if old_hash and old_hash != workbook_hash:
                STATE_TRANSITIONS.apply_transition(
                    state, event="solution_workbook_changed", source_question=key,
                    contract=load_yaml(Path(SCRIPT_DIR).parent / "core/state_transition_contract.yaml"),
                )
            entry["primary_execution_status"] = "accepted" if not issues and passed else "rejected"
            entry["result_quality_status"] = "passed" if not issues and passed else "failed"
            entry["solution_workbook"] = workbook.relative_to(root).as_posix()
            entry.setdefault("artifact_hashes", {})["solution_workbook"] = workbook_hash
            if not issues and passed:
                validated_hashes = entry.setdefault("validated_artifact_hashes", {})
                validated_hashes["primary_code"] = str(entry.get("primary_code_sha256", "")).lower()
                validated_hashes["solution_workbook"] = workbook_hash
                validated_hashes["data"] = str(entry["data_hash"]).lower()
                entry["validated_data_hash"] = validated_hashes["data"]
                entry["artifact_hashes"]["data"] = validated_hashes["data"]
                _close_verified_layers(entry, {"data", "primary_code", "solution_workbook"})
                entry["status"] = "solved"
                if modern:
                    selection = entry["solver_execution"][stage]
                    selection["validated_bundle_sha256"] = config["code_bundle_sha256"]
                    if role_observation is not None:
                        selection["input_members"] = role_observation["trusted_members"]
                    if conformance["enabled"]:
                        entry["solver_execution"][stage][CONFORMANCE.ACCEPTANCE] = CONFORMANCE.acceptance_binding(
                            conformance["delivery_candidate"], workbook_hash)
    else:
        negative_analysis_issues = []
        comparison_methods = ()
        core_rejections = []
        comparison = COMPARISON.inspect_gate(
            root, state, key, boundary="receipt", config=delivered, receipt=config,
            workbook=workbook, analysis_bytes=captured_workbook)
        CONFORMANCE.merge_read_sets(comparison_observed, comparison["observed_sources"])
        if conformance_read_set is not None:
            CONFORMANCE.merge_read_sets(conformance_read_set, comparison_observed)
        if comparison["enabled"]:
            issues.extend(comparison["issues"])
            comparison_methods = {"model_comparison", "algorithm_comparison", "多模型检验", "同模型多算法检验"}
            if not comparison["issues"]:
                core_rejections = COMPARISON.rejection_events(entry)
        passed, result_status, analysis_issues = analysis_passed(
            captured_workbook, comparison_methods=comparison_methods, ordinary_experiments=(delivered or {}).get(ORDINARY_ROWS))
        if result_status == "redo_required":
            negative_analysis_issues = analysis_issues
        else:
            issues.extend(analysis_issues)
        if core_rejections:
            result_status, passed = "redo_required", False
        if modern:
            issues.extend(STAGE_CODE.validate_stage_binding(root, entry, stage, project_backend=project_backend))
            issues.extend(ANALYSIS_PREREQUISITES.stage_input_issues(root, state, entry, stage))
            issues.extend(ANALYSIS_PREREQUISITES.primary_issues(root, state, entry))
        if conformance["enabled"]:
            repeated = CONFORMANCE.inspect_gate(root, state, key, stage, boundary="receipt", receipt=config)
            if repeated["issues"]:
                return list(dict.fromkeys([*issues, *repeated["issues"]]))
            try:
                CONFORMANCE.merge_read_sets(conformance["observed_sources"], repeated["observed_sources"])
                CONFORMANCE.assert_observed(root, conformance["observed_sources"])
                if conformance_read_set is not None:
                    CONFORMANCE.merge_read_sets(conformance_read_set, conformance["observed_sources"])
            except (OSError, ValueError, RuntimeError) as exc:
                return list(dict.fromkeys([*issues, f"conformance receipt read-set conflict: {exc}"]))
        if write:
            CONFORMANCE.assert_observed(root, workbook_observed)
            issues.extend(_execution_read_issues(root, execution_observed))
            if comparison["enabled"]:
                CONFORMANCE.assert_observed(root, comparison_observed)
        if issues:
            result_status, passed, core_rejections = "failed", False, []
        if write:
            accepted_workbook_hash = workbook_hash
            entry["analysis_execution_status"] = (
                "accepted" if not issues and passed
                else "redo_required" if result_status == "redo_required"
                else "rejected"
            )
            entry["result_analysis_status"] = result_status
            if candidate_rejections is None or (not issues and passed):
                entry["result_analysis_workbook"] = workbook.relative_to(root).as_posix()
                entry.setdefault("artifact_hashes", {})["result_analysis_workbook"] = accepted_workbook_hash
            if not issues and passed:
                validated_hashes = entry.setdefault("validated_artifact_hashes", {})
                validated_hashes["analysis_code"] = str(entry.get("analysis_code_sha256", "")).lower()
                validated_hashes["result_analysis_workbook"] = accepted_workbook_hash
                _close_verified_layers(entry, {"analysis_code", "result_analysis_workbook"})
                entry["status"] = "analyzed"
                if comparison["enabled"]:
                    closure = COMPARISON.action_fragment_closure(state, entry)
                    STATE_TRANSITIONS.mark_claim_fragments_stale(state, key, closure["fragment_ids"])
                if modern:
                    selection = entry["solver_execution"][stage]
                    selection["validated_bundle_sha256"] = config["code_bundle_sha256"]
                    if role_observation is not None:
                        selection["input_members"] = role_observation["trusted_members"]
                    if conformance["enabled"]:
                        entry["solver_execution"][stage][CONFORMANCE.ACCEPTANCE] = CONFORMANCE.acceptance_binding(
                            conformance["delivery_candidate"], workbook_hash)
            elif result_status == "redo_required":
                if core_rejections or _uses_structured_rejection_policy(state):
                    contract_path = Path(SCRIPT_DIR).parent / "core/state_transition_contract.yaml"
                    raw_contract = contract_path.read_bytes()
                    if conformance_read_set is not None:
                        CONFORMANCE.merge_read_sets(conformance_read_set, {"skill": {
                            "core/state_transition_contract.yaml": hashlib.sha256(raw_contract).hexdigest()}})
                    contract = yaml.safe_load(raw_contract)
                    events = {row["event"] for row in core_rejections} or {"analysis_conclusion_rejected"}
                    for event in sorted(events):
                        STATE_TRANSITIONS.apply_transition(
                            state, event=event, source_question=key, contract=contract)
                    if candidate_rejections is not None:
                        candidate_rejections.extend(negative_analysis_issues)
                        candidate_rejections.extend(
                            f"对照实验处置 {row['disposition_id']} 否决了"
                            + ("模型有效性" if row["event"] == "model_validity_rejected" else "核心答案")
                            for row in core_rejections)
                else:
                    entry["artifacts_stale"] = True
                    entry["stale_layers"] = [
                        "result_analysis_workbook", "matlab_script", "figure_bundle", "framework"
                    ]
                    entry["result_summary_status"] = "stale"
                    state.setdefault("project", {})["current_phase"] = "solve_validate"
        if result_status == "redo_required":
            issues.extend(negative_analysis_issues)
    if write and conformance["enabled"] and issues:
        previous = entry.get("solver_execution", {}).get(stage, {}).get(CONFORMANCE.ACCEPTANCE)
        if isinstance(previous, dict):
            previous["applicability"] = "stale"
    return list(dict.fromkeys(issues))


def _close_verified_layers(entry: dict[str, Any], verified: set[str]) -> None:
    entry["stale_layers"] = sorted(set(entry.get("stale_layers", []) or []) - verified)
    entry["artifacts_stale"] = bool(entry["stale_layers"])


def _accepted_workbook(state: dict, problem: str, stage: str) -> tuple[dict, str, str | None]:
    if stage == "preprocessing":
        holder = state.get("preprocessing", {})
        return holder, "workbook", holder.get("workbook_sha256")
    holder = state.get("subproblems", {}).get(question_key(problem), {})
    field = "solution_workbook" if stage == "primary" else "result_analysis_workbook"
    return holder, field, (holder.get("validated_artifact_hashes") or {}).get(field)


def _workbook_bytes(path: Path) -> bytes:
    limit = 32 * 1024 * 1024
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("工作簿超过 32 MiB 读取上限")
    return raw


def _candidate_destination(root: Path, path: Path) -> Path:
    parts = path.relative_to(root).parts
    if (len(parts) != 3 or parts[0] != "_candidates"
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", parts[1])):
        raise ValueError("候选位置应为 _candidates/<run-id>/<标准工作簿名>.xlsx")
    if path.name == "数据预处理结果.xlsx":
        directory = "数据预处理"
    else:
        match = re.fullmatch(r"(问题[一二三四五六七八九十]+)(?:求解结果|结果深化分析)\.xlsx", path.name)
        if not match:
            raise ValueError("无法从候选工作簿名确定小问和阶段")
        directory = match[1] + "求解"
    return PROJECT_TX._guarded_path(root, f"{directory}/{path.name}")


def promote_candidate(root: Path, path: Path, *, write: bool) -> list[str]:
    from runtime_assurance import ProjectStateSnapshot

    root = root.resolve()
    path = _workbook_path(root, path)
    path = PROJECT_TX._guarded_path(root, path.relative_to(root).as_posix())
    official = _candidate_destination(root, path)
    if write:
        state_path = PROJECT_TX._guarded_path(root, PROJECT_TX.STATE_RELATIVE_PATH)
        preflight = ProjectStateSnapshot(root, state_path.read_bytes())
    else:
        preflight = ProjectStateSnapshot.capture(root)
    _reject_retired_workbook_config(root, preflight.payload(), official)
    if write:
        PROJECT_TX.recover_project_transaction(root)
    snapshot = ProjectStateSnapshot.capture(root)
    state = snapshot.payload()
    if state.get("project", {}).get("evidence_format") != "2.0.0":
        return ["该项目未启用当前候选格式"]
    relative = official.relative_to(root).as_posix()
    problem, stage, issues = workbook_identity(root, official)
    if issues:
        return issues
    previous, field, old_hash = _accepted_workbook(state, problem, stage)
    if old_hash and previous.get(field) != relative:
        return ["State 中已验工作簿的位置与晋升目标不一致"]
    observed = {"project": {PROJECT_TX.STATE_RELATIVE_PATH: snapshot.describe()["sha256"],
                            relative: old_hash}, "skill": {}}
    PROJECT_TX._check_read_set(root, observed["project"])
    raw = _workbook_bytes(path)
    receipt, issues = configuration_map(raw)
    if issues:
        return issues
    if receipt.get("run_id") != path.parent.name or str(receipt.get("run_receipt_version")) != "2.0.0":
        return ["候选运行编号或回执版本与本次晋升不符"]
    verified = deepcopy(state)
    rejections: list[str] = []
    issues = _validate_one(root, path, verified, True, conformance_read_set=observed,
                           official=official, captured=raw, candidate_rejections=rejections)
    if issues and not rejections:
        return issues
    writes = []
    if not rejections:
        updated, field, new_hash = _accepted_workbook(verified, problem, stage)
        if new_hash != hashlib.sha256(raw).hexdigest():
            return ["工作簿缺少本次验收摘要"]
        updated[field] = relative
        if new_hash != old_hash or state != verified:
            writes.append((relative, raw))
    CONFORMANCE.assert_observed(root, observed)
    if write and (writes or state != verified):
        PROJECT_TX.commit_project_state(
            root, verified, expected_generation=PROJECT_TX.state_generation(state),
            expected_file_hashes=observed["project"], writes_before_state=writes,
            validators=[CONFORMANCE.skill_validator(observed)],
        )
    return rejections


def discover(root: Path) -> list[Path]:
    current_patterns = (
        "数据预处理/数据预处理结果.xlsx",
        "问题*求解/问题*求解结果.xlsx",
        "问题*求解/问题*结果深化分析.xlsx",
    )
    return sorted({
        path.absolute()
        for pattern in current_patterns
        for path in root.glob(pattern)
    })


def _main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--workbook", type=Path)
    parser.add_argument("--scope", default="results")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    root = args.project_root.resolve()
    state_path = root / "state" / "project_state.yaml"
    if not state_path.is_file():
        raise SystemExit("缺少state/project_state.yaml")
    supplied = _workbook_path(root, args.workbook) if args.workbook else None
    if supplied is not None:
        if supplied.is_relative_to(root) and supplied.relative_to(root).parts[:1] == ("_candidates",):
            try:
                issues = promote_candidate(root, supplied, write=args.write)
            except (OSError, ValueError, KeyError, zipfile.BadZipFile,
                    openpyxl.utils.exceptions.InvalidFileException, PROJECT_TX.ProjectTransactionError) as exc:
                issues = [str(exc)]
            print(yaml.safe_dump({"status": "failed" if issues else "passed",
                                  "checked_workbooks": [supplied.relative_to(root).as_posix()],
                                  "issues": issues, "task_code_executed": False,
                                  "report_persisted": False}, allow_unicode=True, sort_keys=False).rstrip())
            return 1 if args.strict and issues else 0
    from runtime_assurance import ProjectStateSnapshot
    candidate = ProjectStateSnapshot.capture(root).payload() if not args.write else load_yaml(state_path)
    from runtime_assurance import validate_consumed_state_shapes
    validate_consumed_state_shapes(candidate, project_root=root)
    a2_present = any(CONFORMANCE.present(entry) for entry in (candidate.get("subproblems") or {}).values())
    workbooks = [supplied] if supplied is not None else discover(root)
    for workbook in workbooks:
        _reject_retired_workbook_config(root, candidate, workbook)
    comparison_present = any(COMPARISON.present(entry) for entry in (candidate.get("subproblems") or {}).values()) or any(
        path.is_relative_to(root) and COMPARISON.workbook_present(path) for path in workbooks)
    conformance_read_set: dict[str, Any] = {"project": {}, "skill": {}}
    if a2_present or comparison_present:
        from runtime_assurance import ProjectStateSnapshot
        initial_snapshot = ProjectStateSnapshot.capture(root)
        state = initial_snapshot.payload()
        base_generation = PROJECT_TX.state_generation(state)
        conformance_read_set["project"][PROJECT_TX.STATE_RELATIVE_PATH] = initial_snapshot.describe()["sha256"]
    elif args.write and workbooks:
        # Preserve legacy recovery, then bind both parsed State and the write target
        # to the same immutable bytes as every guarded receipt transaction.
        PROJECT_TX.load_state_for_update(root)
        from runtime_assurance import ProjectStateSnapshot
        initial_snapshot = ProjectStateSnapshot.capture(root)
        state = initial_snapshot.payload()
        base_generation = PROJECT_TX.state_generation(state)
        conformance_read_set["project"][PROJECT_TX.STATE_RELATIVE_PATH] = initial_snapshot.describe()["sha256"]
    else:
        state = candidate
        base_generation = PROJECT_TX.state_generation(state)
    original_state = deepcopy(state)
    all_issues: list[str] = [] if workbooks else ["未发现待验收工作簿"]
    checked: list[str] = []
    for workbook in workbooks:
        if not workbook.is_relative_to(root):
            all_issues.append(f"{workbook.name}: 工作簿路径越出项目根目录")
            continue
        issues = validate_one(root, workbook, state, args.write, conformance_read_set=conformance_read_set)
        all_issues.extend(f"{workbook.name}: {item}" for item in issues)
        checked.append(workbook.relative_to(root).as_posix())
    if args.write and workbooks and state != original_state:
        CONFORMANCE.assert_observed(root, conformance_read_set)
        PROJECT_TX.commit_project_state(
            root, state, expected_generation=base_generation,
            expected_file_hashes=conformance_read_set["project"] or None,
            validators=[CONFORMANCE.skill_validator(conformance_read_set)],
        )
    report = {
        "status": "passed" if not all_issues else "failed",
        "checked_workbooks": checked,
        "no_workbooks": not workbooks,
        "issues": all_issues,
        "task_code_executed": False,
        "report_persisted": False,
    }
    print(yaml.safe_dump(report, allow_unicode=True, sort_keys=False).rstrip())
    if all_issues:
        print("\n".join(all_issues))
        return 1 if args.strict else 0
    return 0


def main() -> int:
    from runtime_assurance import ProjectStateShapeError

    try:
        return _main()
    except (ProjectStateShapeError, RUN_CONFIG_PARSER.RetiredConfigError,
            ARTIFACT_IDENTITY.ArtifactIdentityError) as exc:
        print(yaml.safe_dump({
            "status": "failed", "checked_workbooks": [],
            "issues": [str(exc)], "task_code_executed": False, "report_persisted": False,
        }, allow_unicode=True, sort_keys=False).rstrip())
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
