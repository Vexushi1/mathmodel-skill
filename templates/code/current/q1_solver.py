"""Solve a*x=b and verify the equation residual at the returned solution."""
import sys

sys.dont_write_bytecode = True

import json
import math
import platform

from stage_run import StageRun


RUN_CONFIG = {
    "stage": "primary", "problem_name": "问题一", "solver_backend": "python",
    "solver": "direct_linear_equation", "random_seed": 0, "tolerance": 1e-10,
    "iteration_or_time_limit": "direct", "expected_workbook": "问题一求解/问题一求解结果.xlsx",
    "run_receipt_protocol_version": "2.0.0", "code_dependencies": [],
    "input_roles": [{"role": "model", "kind": "raw", "format": "bytes"}],
}


def main():
    config = RUN_CONFIG
    run = StageRun(__file__, config)
    model = run.inputs.values["model"]
    if isinstance(model, bytes):
        row = json.loads(model)
    else:
        row, = model.to_dict("records")
    coefficient, rhs = row["coefficient"], row["right_hand_side"]
    if "constraints" in run.inputs.values:
        rhs += json.loads(run.inputs.values["constraints"])["right_hand_side_offset"]
    if not coefficient or not all(type(v) in (int, float) and math.isfinite(v) for v in (coefficient, rhs)):
        raise ValueError("Use finite a and b with nonzero a")
    solution = rhs / coefficient
    residual = abs(coefficient * solution - rhs)
    tolerance = config["tolerance"]
    passed = math.isfinite(solution) and residual <= tolerance
    tables = {
        "运行配置": run.receipt(count=1, reason="direct_solve_completed", solver_version=platform.python_version()),
        "核心指标": [["指标", "数值"], ["解", solution], ["绝对方程残差", residual]],
        "数据审计": [["等级", "检查项", "信息", "处理方式"], ["info", "系数与右端项", "实读有限值", "直接求解"]],
        "主结果质量门": [["Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差", "实际值", "证据工作表", "阈值来源", "单位"],
                     ["PQ-Q1-01", "方程残差", passed, "根据原系数与返回解逆算", "abs<=", tolerance, residual, "均衡残差", "solver_tolerance", "1"]],
        "均衡残差": [["主体或均衡", "残差", "容差", "是否满足", "单位"], ["a*x=b", residual, tolerance, passed, "1"]],
        "状态明细": [["记录键", "状态", "数值", "单位"], ["0001", "解", solution, "无量纲"]],
    }
    if "execution_scale_plan" in config:
        tables["重复试验结果"] = [["重复编号", "指标", "数值"], ["1", "解", solution]]
    return run.write(tables)


if __name__ == "__main__":
    print(main())
