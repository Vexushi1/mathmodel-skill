"""Compute the declared QR/SVD comparison from actual role inputs."""
import sys

sys.dont_write_bytecode = True

from io import BytesIO
import json
import random

import numpy as np
import openpyxl
from comparison_numerics import fit_polynomial
from stage_run import StageRun

RUN_CONFIG = {'stage': 'analysis',
 'problem_name': '问题一',
 'solver_backend': 'python',
 'solver': 'explicit_qr_svd_comparison',
 'random_seed': 2026,
 'tolerance': 1e-10,
 'iteration_or_time_limit': 'direct',
 'code_dependencies': [],
 'run_receipt_protocol_version': '2.0.0',
 'primary_workbook': '问题一求解/问题一求解结果.xlsx',
 'primary_workbook_sha256': '__ACCEPTED_PRIMARY_SHA256__',
 'expected_workbook': '问题一求解/问题一结果深化分析.xlsx',
 'input_roles': [{'role': 'model', 'kind': 'raw', 'format': 'bytes'}],
 'analysis_comparison_plan_sha256': '__APPROVED_COMPARISON_SHA256__'}


def holdout_index(payload):
    scenarios = payload["scenarios"]
    if scenarios.count("holdout") != 1:
        raise ValueError("Expected exactly one holdout scenario")
    if len(scenarios) != len(payload["evaluation_t"]) or len(set(scenarios)) != len(scenarios):
        raise ValueError("Every declared evaluation point needs one unique scenario")
    return scenarios.index("holdout")


def primary_tables(config, payload):
    holdout = holdout_index(payload)
    coefficients, predictions, residual = fit_polynomial(payload["train_t"], payload["train_y"], 2, "QR", payload["evaluation_t"])
    rows = [[f"prediction-{i}", "prediction", float(value), "dimensionless", scenario, "prediction"]
            for i, (scenario, value) in enumerate(zip(payload["scenarios"], predictions))]
    rows.extend([[f"coefficient-{i}", "coefficient", float(value), "dimensionless", f"coefficient-{i}", "coefficient"]
                 for i, value in enumerate(coefficients)])
    errors = np.polynomial.polynomial.polyval(payload["train_t"], coefficients) - payload["train_y"]
    passed = residual <= config["tolerance"]
    return {
        "核心指标": [["指标", "数值"], ["留出预测", predictions[holdout]], ["正规方程残差", residual]],
        "数据审计": [["等级", "检查项", "信息", "处理方式"], ["info", "有限成对样本", "完整原始训练和评价点", "只读检查"]],
        "主结果质量门": [["Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差", "实际值", "证据工作表", "阈值来源"],
                        ["PQ-Q1-01", "最小二乘正规方程残差", passed, "从完整训练设计矩阵重算", "abs<=", config["tolerance"], residual, "均衡残差", "solver_tolerance"]],
        "均衡残差": [["主体或均衡", "残差", "容差", "是否满足"], ["X.T*(X*c-y)=0", residual, config["tolerance"], passed]],
        "误差指标": [["指标", "数值", "数据划分", "样本数"], ["RMSE", float(np.sqrt(np.mean(errors**2))), "训练集", len(errors)]],
        "状态明细": [["记录键", "状态", "数值", "单位", "实例或场景", "指标"], *rows],
    }


def analysis_tables(primary, config, payload):
    holdout = holdout_index(payload)
    book = openpyxl.load_workbook(BytesIO(primary), read_only=True, data_only=True)
    try:
        rows = [row for row in _records(book["状态明细"]) if row["指标"] == "prediction"]
        by_scenario = {row["实例或场景"]: row["数值"] for row in rows}
        if len(by_scenario) != len(rows) or set(by_scenario) != set(payload["scenarios"]):
            raise ValueError("Expected one primary prediction per declared scenario")
        baseline = [float(by_scenario[scenario]) for scenario in payload["scenarios"]]
    finally:
        book.close()
    _, linear, linear_residual = fit_polynomial(payload["train_t"], payload["train_y"], 1, "QR", payload["evaluation_t"])
    _, svd, svd_residual = fit_polynomial(payload["train_t"], payload["train_y"], 2, "SVD", payload["evaluation_t"])
    model_rows, algorithm_rows = [], []
    for i, scenario in enumerate(payload["scenarios"]):
        model_difference, algorithm_difference = linear[i] - baseline[i], svd[i] - baseline[i]
        if i == holdout:
            model_rows.append(["CMP-Q1-01", f"model-{i}", "MODEL-Q1-01", "MODEL-Q1-02", "EVAL-Q1-01", scenario,
                               "prediction", "dimensionless", baseline[i], linear[i], "difference", model_difference,
                               "CRIT-CMP-Q1-01", abs(model_difference) >= payload["model_difference_threshold"], linear_residual, f"QR/NumPy {np.__version__}", "decomposition_completed"])
        algorithm_rows.append(["CMP-Q1-02", f"algorithm-{i}", "MODEL-Q1-01", "ALGO-Q1-01", "ALGO-Q1-02", "EVAL-Q1-02", scenario,
                               1, "prediction", "dimensionless", baseline[i], svd[i], "difference", algorithm_difference,
                               "CRIT-CMP-Q1-02", abs(algorithm_difference) <= config["tolerance"], svd_residual, f"SVD/NumPy {np.__version__}", "decomposition_completed"])
    model_kept = bool(model_rows[0][13])
    algorithm_kept = all(row[15] for row in algorithm_rows)
    return {
        "分析设计": [["风险来源", "分析问题", "方法", "指标", "通过标准", "检验ID", "判据ID"],
                     ["模型结构", "二次项是否影响共同留出预测", "多模型检验", "prediction", "预设留出差异下界", "CMP-Q1-01", "CRIT-CMP-Q1-01"],
                     ["求解方法", "同一二次模型QR与SVD是否一致", "同模型多算法检验", "prediction", "预设数值容差", "CMP-Q1-02", "CRIT-CMP-Q1-02"]],
        "多模型检验": [["检验ID", "记录键", "主模型ID", "对照模型ID", "评价协议ID", "实例或场景", "指标", "单位", "主模型数值", "对照模型数值", "差异类型", "差异", "判据ID", "判定", "残差", "求解器及版本", "停止原因"], *model_rows],
        "同模型多算法检验": [["检验ID", "记录键", "模型ID", "基准算法ID", "对照算法ID", "评价协议ID", "实例或场景", "重复编号", "指标", "单位", "基准数值", "对照数值", "差异类型", "差异", "判据ID", "判定", "残差", "求解器版本", "停止原因"], *algorithm_rows],
        "结论稳定性汇总": [["核心结论", "分析方法", "稳定范围", "是否保持", "检验ID", "证据工作表"],
                           ["此案例二次项影响留出预测", "多模型检验", "声明的共同留出点", model_kept, "CMP-Q1-01", "多模型检验"],
                           ["同模型预测对QR/SVD一致", "同模型多算法检验", "全部声明评价点", algorithm_kept, "CMP-Q1-02", "同模型多算法检验"]],
    }


def _records(sheet):
    rows = list(sheet.iter_rows(values_only=True))
    return [dict(zip(rows[0], row)) for row in rows[1:]]


def main():
    config = RUN_CONFIG
    run = StageRun(__file__, config)
    primary = config["stage"] == "primary"
    if config["solver"] != ("explicit_qr" if primary else "explicit_qr_svd_comparison") or config["iteration_or_time_limit"] != "direct":
        raise ValueError("Use the declared direct decomposition")
    random.seed(config["random_seed"])
    payload = json.loads(run.inputs.values["model"])
    tables = primary_tables(config, payload) if primary else analysis_tables(run.primary, config, payload)
    tables["运行配置"] = run.receipt(count=1 if primary else 2, reason="all_declared_decompositions_completed", solver_version=np.__version__)
    return run.write(tables)


if __name__ == "__main__":
    print(main())
