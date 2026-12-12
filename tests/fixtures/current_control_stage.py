"""Generate control-plane workbook cases from actual role reads and source receipts."""
import json
import platform

from stage_run import StageRun

RUN_CONFIG = {
    "stage": "primary", "problem_name": "问题一", "solver_backend": "python",
    "run_receipt_protocol_version": "2.0.0", "code_dependencies": [],
    "input_roles": [{"role": "samples", "kind": "raw", "format": "csv",
                     "fields": [{"name": "value", "type": "number", "unit": "1"}]}],
    "solver": "control_fixture", "random_seed": 2026, "tolerance": 1e-8,
    "iteration_or_time_limit": "all rows", "expected_workbook": "问题一求解/问题一求解结果.xlsx",
}
SOURCE_MARKER = 0
CONTROL_CAPABILITIES = {}


def read_values(value):
    if isinstance(value, bytes):
        return [float(json.loads(value).get("objective", 1.0))]
    return list(value["value"])


def main():
    run = StageRun(__file__, RUN_CONFIG)
    rows = read_values(run.inputs.values["samples"])
    total = sum(rows)
    if RUN_CONFIG["stage"] == "primary":
        tables = {
            "主结果质量门": [["Verification ID", "检查项", "是否通过", "证据", "判定关系",
                        "阈值或容差", "实际值", "证据工作表", "阈值来源"],
                       ["PQ-Q1-01", "完整主计算", True, "基础证据", "bool_true",
                        True, True, "基础数值证据", "solver_tolerance"]],
            "基础数值证据": [["检查项", "数值"], ["full_fidelity", len(rows)]],
            "核心指标": [["指标", "数值"], ["输入value汇总", total]],
            "推荐方案": [["方案"], ["A"]],
            "数据审计": [["等级", "检查项", "信息", "处理方式"],
                       ["Info", "samples/value", f"实读 {len(rows)} 条有限值", "保持原值"]],
        }
        if CONTROL_CAPABILITIES.get("has_explicit_constraints") or CONTROL_CAPABILITIES.get("requires_feasibility_check"):
            tables["约束违反检查"] = [["约束编号", "约束含义", "违反量", "容差", "是否满足"], ["C1", "容量", 0.0, 1e-8, True]]
            tables["主结果质量门"].append(["PQ-Q1-02", "约束检查", True, "逐行违反量", "<=", 1e-8, 0.0,
                                         "约束违反检查", "solver_tolerance"])
        if CONTROL_CAPABILITIES.get("requires_out_of_sample_validation"):
            tables["外样本验证"] = [["划分或窗口", "指标", "数值"], ["测试集", "MAE", 0.1]]
            tables["主结果质量门"].append(["PQ-Q1-03", "外样本MAE", True, "维护表MAE", "<=", 1.0, 0.1,
                                         "外样本验证", "justified_project_criterion"])
        count = len(rows)
    else:
        tables = {
            "分析设计": [["风险来源", "分析问题", "方法", "指标", "通过标准", "检验ID"]],
            "参数敏感性": [["参数", "基准值", "变化值", "结果指标", "检验ID", "观测状态"]],
            "结论稳定性汇总": [["核心结论", "分析方法", "稳定范围", "是否保持", "检验ID", "主张处置", "证据工作表"]],
        }
        experiments = RUN_CONFIG.get("ordinary_experiments", [])
        for row in experiments:
            method, identifier = row["method"], row["id"]
            tables["分析设计"].append(["参数", row["target"], method, "目标值", "结论保持", identifier])
            tables["结论稳定性汇总"].append([row["claim"], method, "0.9--1.1", True, identifier, "support", method])
            if method == "参数敏感性":
                tables["参数敏感性"].append(["p", 1.0, 1.1, 2.0, identifier, "completed"])
            elif method == "算法一致性":
                tables.setdefault("算法一致性", [["算法", "重复编号", "目标值", "是否可行", "检验ID", "观测状态"]])
                tables["算法一致性"].append(["A", 1, total, True, identifier, "completed"])
        if not experiments:
            tables["分析设计"].append(["参数", "自定义分析", "自定义", "目标值", "结论保持"])
            tables["参数敏感性"].append(["p", 1.0, 1.1, 2.0])
            tables["结论稳定性汇总"].append(["方案A", "自定义", "0.9--1.1", True])
        count = len(experiments)
    tables = {name: content for name, content in tables.items() if len(content) > 1}
    tables["运行配置"] = run.receipt(count=count, reason="control_fixture_completed", solver_version=platform.python_version())
    return run.write(tables)


if __name__ == "__main__":
    print(main())
