"""Read scalar-equation inputs and preserve the declared scenario grid."""
import sys

sys.dont_write_bytecode = True

import json
import math
import platform

from stage_run import StageRun

RUN_CONFIG = {
    "stage": "preprocessing", "problem_name": "数据预处理", "solver_backend": "python",
    "solver": "validate_model_inputs", "random_seed": 2026, "tolerance": 1e-10,
    "iteration_or_time_limit": "all rows", "expected_workbook": "数据预处理/数据预处理结果.xlsx",
    "run_receipt_protocol_version": "2.0.0", "code_dependencies": [],
    "input_roles": [{"role": "samples", "kind": "raw", "format": "csv",
                     "fields": [{"name": "coefficient", "type": "number", "unit": "1"},
                                {"name": "right_hand_side", "type": "number", "unit": "1"},
                                {"name": "sensitivity_coefficients", "type": "text", "unit": "1"}]}],
}


def main():
    run = StageRun(__file__, RUN_CONFIG)
    row, = run.inputs.values["samples"].to_dict("records")
    coefficient, rhs = row["coefficient"], row["right_hand_side"]
    grid = json.loads(row["sensitivity_coefficients"])
    assert coefficient and grid and 0 not in grid
    assert all(type(v) in (int, float) and math.isfinite(v) for v in [coefficient, rhs, *grid])
    tables = {
        "运行配置": run.receipt(count=1, reason="all_rows_checked", solver_version=platform.python_version()),
        "模型输入": [["coefficient", "right_hand_side", "sensitivity_coefficients"],
                     [coefficient, rhs, json.dumps(grid)]],
        "数据审计": [["数据源", "检查项", "结论", "处理方式"], ["samples", "有限值与非零系数", "通过", "保留原值"]],
        "预处理参数": [["步骤", "参数", "取值", "单位", "依据"], ["字段校验", "记录数", 1, "行", "标量模型"]],
        "预处理方法证据": [["步骤", "问题证据", "数学方法", "参数依据", "验证方法", "验证结论"],
                      ["字段校验", "a*x=b", "有限值与非零校验", "可解条件", "逐项检查", True]],
        "处理前后对比": [["对象", "指标", "处理前", "处理后"], ["model", "系数", coefficient, coefficient]],
        "底层数据": [["对象", "值"], ["model", coefficient]],
        "绘图数据索引": [["图组", "图作用", "源工作表", "横轴字段"], ["输入核对", "核对系数", "底层数据", "对象"]],
        "预处理质量门": [["检查项", "是否通过", "证据"], ["模型输入完整", True, len(grid)]],
    }
    return run.write(tables)


if __name__ == "__main__":
    print(main())
