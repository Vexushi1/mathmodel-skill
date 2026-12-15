"""Solve the frozen sensitivity experiment using the accepted primary workbook."""
import sys

sys.dont_write_bytecode = True

from io import BytesIO
import json
import math
import platform
import random

import openpyxl
from stage_run import StageRun

RUN_CONFIG = {'stage': 'analysis',
 'problem_name': '问题一',
 'solver_backend': 'python',
 'solver': 'analytic_parameter_sweep',
 'random_seed': 2026,
 'tolerance': 1e-10,
 'iteration_or_time_limit': 3,
 'code_dependencies': [],
 'run_receipt_protocol_version': '2.0.0',
 'primary_workbook': '问题一求解/问题一求解结果.xlsx',
 'primary_workbook_sha256': '__ACCEPTED_PRIMARY_SHA256__',
 'expected_workbook': '问题一求解/问题一结果深化分析.xlsx',
 'ordinary_experiments': [{'id': 'SENS-Q1-SIGN',
                           'method': 'parameter_sensitivity',
                           'target': '系数扰动后解是否始终为正',
                           'claim': '声明的系数范围内解保持正值',
                           'impact_scope': 'core_answer',
                           'criterion': '基准及全部场景的解均为正',
                           'evaluation_scope': '全部声明的系数场景及基准',
                           'requirement_ref': 'Q1-REQ-01',
                           'expected_rows': 3},
                          {'id': 'SENS-Q1-CHANGE',
                           'method': 'parameter_sensitivity',
                           'target': '系数扰动是否改变已验收解',
                           'claim': '至少一个声明场景的解偏离基准超过容差',
                           'impact_scope': 'core_answer',
                           'criterion': '至少一个场景 |x-x0| > RUN_CONFIG.tolerance',
                           'evaluation_scope': '全部声明的系数场景及基准',
                           'requirement_ref': 'Q1-REQ-02',
                           'expected_rows': 3}],
 'input_roles': [{'role': 'model', 'kind': 'raw', 'format': 'bytes'}]}


def records(path, sheet_name):
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book[sheet_name].iter_rows(values_only=True)
        headers = next(rows, ())
        if not headers or None in headers or len(set(headers)) != len(headers):
            raise ValueError(f"Missing or duplicate headers in {sheet_name}")
        return [dict(zip(headers, row)) for row in rows]
    finally:
        book.close()


def number(value):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError(f"Expected a finite real number, got {value!r}")
    return value


def model_inputs(snapshot, config):
    value = snapshot.values["model"]
    if isinstance(value, bytes):
        row = json.loads(value)
    else:
        row, = value.to_dict("records")
        row["sensitivity_coefficients"] = json.loads(row["sensitivity_coefficients"])
    coefficient = number(row["coefficient"])
    grid = [number(value) for value in row["sensitivity_coefficients"]]
    if not coefficient or not grid or 0 in grid or len(grid) != config["iteration_or_time_limit"]:
        raise ValueError("Use all declared nonzero coefficient scenarios and a nonzero baseline coefficient")
    rhs = number(row["right_hand_side"])
    if "constraints" in snapshot.values:
        rhs += number(json.loads(snapshot.values["constraints"])["right_hand_side_offset"])
    return coefficient, number(rhs), grid


def analysis_tables(config, coefficient, baseline, grid, values):
    tolerance = number(config["tolerance"])
    if tolerance <= 0:
        raise ValueError("Use a positive tolerance")
    delta = [number(abs(value - baseline)) for value in values]
    checks = {
        "SENS-Q1-SIGN": ("x", "基准及全部场景的解均为正", values, baseline > 0 and all(value > 0 for value in values)),
        "SENS-Q1-CHANGE": ("|x-x0|", "至少一个场景 |x-x0| > RUN_CONFIG.tolerance", delta, max(delta) > tolerance),
    }
    plans = config["ordinary_experiments"]
    if len(plans) != len(checks) or {plan["id"] for plan in plans} != set(checks):
        raise ValueError("Experiment declarations must match the implemented parameter checks")
    design = [["风险来源", "分析问题", "方法", "指标", "通过标准", "检验ID", "适用范围", "必答项"]]
    detail = [["参数", "基准值", "变化值", "结果指标", "检验ID", "观测状态"]]
    summary = [["核心结论", "分析方法", "稳定范围", "是否保持", "检验ID", "证据工作表", "主张处置", "影响范围", "证据处置ID"]]
    domain = f"a in [{min(grid):.17g}, {max(grid):.17g}]"
    for position, plan in enumerate(plans, 1):
        test_id = plan["id"]
        if plan["method"] != "parameter_sensitivity":
            raise ValueError("The experiment must name the implemented parameter sensitivity method")
        metric, criterion, observations, kept = checks[test_id]
        design.append(["系数变化", plan["target"], "参数敏感性", metric, criterion, test_id,
                       plan["evaluation_scope"], plan["requirement_ref"]])
        detail.extend(["a", coefficient, a, value, test_id, "completed"] for a, value in zip(grid, observations))
        action_id = f"E{position}" if not kept and plan["impact_scope"] == "auxiliary_wording" else ""
        summary.append([plan["claim"], "参数敏感性", domain, kept, test_id, "参数敏感性", "support" if kept else "reject",
                        plan["impact_scope"], action_id])
    return {"分析设计": design, "参数敏感性": detail, "结论稳定性汇总": summary}


def main():
    config = RUN_CONFIG
    run = StageRun(__file__, config)
    if config["solver"] != "analytic_parameter_sweep":
        raise ValueError("Instantiate the actual analytic solver")
    random.seed(config["random_seed"])
    primary = BytesIO(run.primary)
    matches = [row["数值"] for row in records(primary, "核心指标") if row["指标"] == "解"]
    if len(matches) != 1:
        raise ValueError("The accepted primary workbook must contain exactly one solution")
    baseline = number(matches[0])
    coefficient, rhs, grid = model_inputs(run.inputs, config)
    values = [number(rhs / a) for a in grid]
    tables = analysis_tables(config, coefficient, baseline, grid, values)
    tables["运行配置"] = run.receipt(count=len(grid), reason="all_scenarios_completed", solver_version=platform.python_version())
    return run.write(tables)


if __name__ == "__main__":
    print(main())
