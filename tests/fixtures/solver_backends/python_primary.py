"""Solve the scalar fixture and return a current candidate workbook."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import json
import math
import platform
import random

from stage_run import StageRun

RUN_CONFIG = {}


def model_input(run):
    value = run.inputs.values["model"]
    if isinstance(value, bytes):
        payload = json.loads(value)
    else:
        payload, = value.to_dict("records")
    coefficient, right_hand_side = payload["coefficient"], payload["right_hand_side"]
    if "upstream" in run.inputs.values:
        values = dict(run.inputs.values["upstream"].itertuples(index=False, name=None))
        right_hand_side = values["解"]
    if "constraints" in run.inputs.values:
        auxiliary = json.loads(run.inputs.values["constraints"])
        right_hand_side += auxiliary["right_hand_side_offset"]
    return coefficient, right_hand_side


def main():
    code = Path(__file__).resolve()
    config = RUN_CONFIG
    run = StageRun(code, config)
    root = run.root
    random.seed(config["random_seed"])
    coefficient, right_hand_side = model_input(run)
    assert coefficient != 0 and all(type(v) in (int, float) and math.isfinite(v)
                                   for v in (coefficient, right_hand_side))
    solution = right_hand_side / coefficient
    residual = abs(coefficient * solution - right_hand_side)
    passed = math.isfinite(solution) and residual <= config["tolerance"]
    receipt = run.receipt(count=1, reason="direct_solve_completed", solver_version=platform.python_version())
    sheets = {
        "运行配置": receipt,
        "核心指标": [("指标", "数值"), ("解", solution), ("绝对方程残差", residual)],
        "数据审计": [("等级", "检查项", "信息", "处理方式"), ("info", "有限输入", "已验证", "只读检查")],
        "主结果质量门": [("Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差",
                       "实际值", "证据工作表", "阈值来源", "单位"),
                    ("PQ-Q1-01", "方程残差", passed, "原系数回代", "abs<=", config["tolerance"],
                     residual, "均衡残差", "solver_tolerance", "1"),
                    ("PQ-Q1-02", "输出齐备", True, "主输出", "bool_true", True, True,
                     "核心指标", "mathematical_definition", None)],
        "均衡残差": [("主体或均衡", "残差", "容差", "是否满足", "单位"),
                  ("a*x=b", residual, config["tolerance"], passed, "1")],
        "状态明细": [("记录键", "状态", "数值", "单位"), ("0001", "解", solution, "无量纲")],
    }
    assert passed
    candidate = run.write(sheets)
    print(json.dumps({"actual_python_execution": True, "python_version": platform.python_version(),
                      "answer": solution, "candidate": candidate.relative_to(root).as_posix(),
                      "code_sha256": run.source["code_sha256"], "status": "passed"}))


if __name__ == "__main__":
    main()
