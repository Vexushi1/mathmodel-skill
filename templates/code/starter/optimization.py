from __future__ import annotations

import sys

sys.dont_write_bytecode = True

from typing import Any

import pandas as pd

from hsk_pipeline import (
    AuditLog,
    ModelContext,
    PipelineConfig,
    REQUIRED_CAPABILITIES,
    run_primary_pipeline,
)
from stage_run import StageRun

RUN_CONFIG = {
    "stage": "primary", "problem_name": "问题一", "solver_backend": "python",
    "solver": "__SOLVER__", "random_seed": 2026, "tolerance": 1e-8,
    "iteration_or_time_limit": "__STOP_LIMIT__",
    "expected_workbook": "问题一求解/问题一求解结果.xlsx",
    "run_receipt_protocol_version": "2.0.0", "code_dependencies": [],
    "input_roles": [{"role": "observations", "kind": "raw", "format": "csv"}],
}
FRAMEWORK_SECTION = "### Q1：__QUESTION_NAME__"


def capabilities(**enabled: bool) -> dict[str, bool]:
    unknown = sorted(set(enabled) - REQUIRED_CAPABILITIES)
    if unknown:
        raise ValueError(f"未知 capability: {unknown}")
    values = {name: False for name in REQUIRED_CAPABILITIES}
    values.update(enabled)
    return values


def build_config(run: StageRun) -> PipelineConfig:
    project_root = run.root
    return PipelineConfig(
        project_root=project_root,
        framework_path=project_root / "模型论文框架.md",
        framework_section=FRAMEWORK_SECTION,
        problem_name=run.config["problem_name"],
        objective="optimization",
        structures=(),
        capabilities=capabilities(
            has_explicit_constraints=True,
            requires_feasibility_check=True,
        ),
        random_seed=run.config["random_seed"],
    )


def preprocess_data(
    raw_data: dict[str, pd.DataFrame],
    config: PipelineConfig,
    audit: AuditLog,
) -> dict[str, pd.DataFrame]:
    raise NotImplementedError("请依据题意实现清洗、单位统一和关联键检查")


def build_features(clean_data: dict[str, pd.DataFrame], config: PipelineConfig) -> dict[str, Any]:
    raise NotImplementedError("请构造决策变量索引、目标系数和约束参数")


def solve_model(features: dict[str, Any], config: PipelineConfig) -> dict[str, Any]:
    """运行配置返回实际 actual_stop_reason、repetitions_or_scenarios 和 solver_version。"""
    raise NotImplementedError(
        "请完整求解主模型，并按 Primary Evidence Capture 保留本次运行已经真实产生且有解释/绘图价值的数据："
        "核心指标、推荐方案、决策变量、目标分项、逐对象/逐时刻状态、候选可行解或Pareto candidate、"
        "路径/资源占用、求解轨迹等按实际存在输出；不得为了绘图额外执行参数敏感性、替代算法、场景压力或多seed稳定性。"
        "同时按完整运行配置与实际终止信息生成运行配置表"
    )


def check_constraints(solution: dict[str, Any], config: PipelineConfig) -> pd.DataFrame | None:
    raise NotImplementedError("请按约束编号输出违反量、容差、是否满足，并尽量保留实际值、裕量、active/binding状态和最坏位置")


def evaluate_primary_quality(
    context: ModelContext,
    constraints: pd.DataFrame | None,
) -> pd.DataFrame:
    raise NotImplementedError(
        "请检查求解器终止、可行性、最优间隙或停止条件、数值收敛和可复算性，"
        "返回 Verification ID、检查项、是否通过、证据、判定关系、阈值或容差、实际值、证据工作表和阈值来源"
    )


def main() -> None:
    run = StageRun(__file__, RUN_CONFIG)
    config = build_config(run)
    result = run_primary_pipeline(
        config,
        run=run,
        load_data_hook=run.inputs.load_tables,
        preprocess_hook=preprocess_data,
        build_features_hook=build_features,
        solve_hook=solve_model,
        constraint_hook=check_constraints,
        quality_hook=evaluate_primary_quality,
    )
    print(result.solution_path)


if __name__ == "__main__":
    main()
