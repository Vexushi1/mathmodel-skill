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
        objective="simulation",
        structures=("stochastic",),
        capabilities=capabilities(
            requires_convergence_diagnostic=True,
            requires_uncertainty_quantification=True,
        ),
        random_seed=run.config["random_seed"],
    )


def preprocess_data(
    raw_data: dict[str, pd.DataFrame],
    config: PipelineConfig,
    audit: AuditLog,
) -> dict[str, pd.DataFrame]:
    raise NotImplementedError("请完成参数校准、场景整理和随机变量分布检查")


def build_features(clean_data: dict[str, pd.DataFrame], config: PipelineConfig) -> dict[str, Any]:
    raise NotImplementedError("请构造状态转移、事件机制、随机输入和停止条件")


def solve_model(features: dict[str, Any], config: PipelineConfig) -> dict[str, Any]:
    """运行配置返回实际 actual_stop_reason、repetitions_or_scenarios 和 solver_version。"""
    raise NotImplementedError(
        "请完成主仿真，并按 Primary Evidence Capture 输出逐次/逐时刻状态、关键事件、重复试验结果、"
        "分位数/区间、当前运行已经产生的收敛trace与必要状态边界证据；"
        "不要只保留最终均值，也不得提前执行属于03B的参数扰动、替代结构或跨seed结论稳定性分析"
    )


def check_constraints(solution: dict[str, Any], config: PipelineConfig) -> pd.DataFrame | None:
    return None


def evaluate_primary_quality(
    context: ModelContext,
    constraints: pd.DataFrame | None,
) -> pd.DataFrame:
    raise NotImplementedError(
        "请检查随机种子、重复次数、收敛、守恒或状态边界、置信区间和可复算性，"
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
