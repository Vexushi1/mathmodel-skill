"""Convert the measured masses in grams to kilograms and preserve each sample ID."""
import sys

sys.dont_write_bytecode = True

import math
import platform

from stage_run import StageRun


RUN_CONFIG = {
    "stage": "preprocessing", "problem_name": "数据预处理", "solver_backend": "python",
    "solver": "unit_conversion", "random_seed": 0, "tolerance": 1e-10,
    "iteration_or_time_limit": "all rows", "expected_workbook": "数据预处理/数据预处理结果.xlsx",
    "run_receipt_protocol_version": "2.0.0", "code_dependencies": [],
    "input_roles": [{"role": "samples", "kind": "raw", "format": "csv", "keys": ["id"],
                     "fields": [{"name": "id", "type": "text", "unit": "1"},
                                {"name": "mass_g", "type": "number", "unit": "g"}]}],
}


def main():
    config = RUN_CONFIG
    run = StageRun(__file__, config)
    rows = run.inputs.values["samples"]
    converted = []
    for sample, grams in rows.itertuples(index=False, name=None):
        if not math.isfinite(grams) or grams < 0:
            raise ValueError(f"Sample {sample} requires a finite nonnegative mass")
        converted.append([sample, grams, grams / 1000])
    if not converted:
        raise ValueError("The measurements contain no samples")
    error = max(abs(kg * 1000 - grams) for _, grams, kg in converted)
    tables = {
        "运行配置": run.receipt(count=len(converted), reason="all_rows_converted", solver_version=platform.python_version()),
        "模型输入": [["id", "mass_g", "mass_kg"], *converted],
        "数据审计": [["数据源", "检查项", "结论", "处理方式"], ["samples", "非负有限克数", len(converted), "逐行换算"]],
        "预处理参数": [["步骤", "参数", "取值", "单位", "依据"], ["克转千克", "除数", 1000, "g/kg", "国际单位制"]],
        "预处理方法证据": [["步骤", "问题证据", "数学方法", "参数依据", "验证方法", "验证结论"],
                      ["单位转换", "mass_g", "mass_g/1000", "1 kg = 1000 g", "逐行逆算", error]],
        "处理前后对比": [["对象", "指标", "处理前", "处理后"], *[[k, "质量(g→kg)", g, kg] for k, g, kg in converted]],
        "绘图数据索引": [["图组", "图作用", "源工作表", "横轴字段"], ["样本质量", "比较样本质量", "模型输入", "id"]],
        "预处理质量门": [["检查项", "是否通过", "证据"], ["最大逆算误差", error <= config["tolerance"], error]],
    }
    return run.write(tables)


if __name__ == "__main__":
    print(main())
