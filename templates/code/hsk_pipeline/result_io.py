"""定位项目根目录、校验工作簿契约并写入主求解与结果深化分析 Excel。"""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
import yaml


# A real package uses its own sibling; legacy flat scripts use the script import root.
# Do not catch ImportError here: a missing dependency inside the sibling must fail.
if __package__:
    from . import workbook_validation as WORKBOOK_VALIDATION
else:
    import workbook_validation as WORKBOOK_VALIDATION

INVALID_SHEET_CHARS = set('[]:*?/\\')
PROBLEM_PATTERN = re.compile(r"问题[一二三四五六七八九十百]+")
QUESTION_DIR_PATTERN = re.compile(r"问题[一二三四五六七八九十百]+求解")
VALID_WORKBOOK_KINDS = {"solution", "result_analysis"}

# BEGIN GENERATED WORKBOOK SCHEMA
# Generated from core/workbook_schema.yaml by scripts/generate_indexes.py.
_FALLBACK_SCHEMA: dict[str, Any] = {'global_rules': {'empty_worksheet_allowed': False},
 'capability_contract': {'allowed': ['has_explicit_constraints',
                                     'requires_feasibility_check',
                                     'requires_equilibrium_residual',
                                     'requires_conservation_residual',
                                     'requires_discretization_check',
                                     'requires_convergence_diagnostic',
                                     'requires_out_of_sample_validation',
                                     'requires_uncertainty_quantification',
                                     'requires_leakage_check',
                                     'requires_calibration_check',
                                     'requires_identifiability_check'],
                         'required_sheets': {'has_explicit_constraints': ['约束违反检查'],
                                             'requires_feasibility_check': ['约束违反检查'],
                                             'requires_equilibrium_residual': ['均衡残差'],
                                             'requires_conservation_residual': ['守恒残差'],
                                             'requires_discretization_check': ['离散精度'],
                                             'requires_convergence_diagnostic': ['收敛诊断'],
                                             'requires_out_of_sample_validation': ['外样本验证'],
                                             'requires_uncertainty_quantification': ['不确定性区间'],
                                             'requires_leakage_check': ['泄漏检查'],
                                             'requires_calibration_check': ['校准结果'],
                                             'requires_identifiability_check': ['可识别性检查']}},
 'solution_workbook': {'common_required_sheets': {'运行配置': {'required_columns': ['项目', '值']},
                                                  '核心指标': {'required_columns': ['指标', '数值'],
                                                           'optional_columns': ['单位',
                                                                                '统计口径',
                                                                                '说明',
                                                                                '值类型',
                                                                                '是否必需',
                                                                                '缺失原因']},
                                                  '数据审计': {'required_columns': ['等级',
                                                                                '检查项',
                                                                                '信息',
                                                                                '处理方式']},
                                                  '主结果质量门': {'required_columns': ['Verification ID',
                                                                                  '检查项',
                                                                                  '是否通过',
                                                                                  '证据',
                                                                                  '判定关系',
                                                                                  '阈值或容差',
                                                                                  '实际值',
                                                                                  '证据工作表',
                                                                                  '阈值来源'],
                                                             'optional_columns': ['单位', '说明']}},
                       'common_recommended_sheets': {'推荐方案': {'required_columns': ['方案'],
                                                              'optional_columns': ['目标值',
                                                                                   '单位',
                                                                                   '排名',
                                                                                   '选择理由']},
                                                     '明细结果': {'required_columns': ['记录键'],
                                                              'optional_columns': ['时间',
                                                                                   '区域',
                                                                                   '对象',
                                                                                   '方案',
                                                                                   '数值',
                                                                                   '单位']},
                                                     '约束违反检查': {'required_columns': ['约束编号',
                                                                                     '约束含义',
                                                                                     '违反量',
                                                                                     '容差',
                                                                                     '是否满足'],
                                                                'optional_columns': ['左端值',
                                                                                     '右端值或界',
                                                                                     '最坏样本或时刻']},
                                                     '均衡残差': {'required_columns': ['主体或均衡',
                                                                                   '残差',
                                                                                   '容差',
                                                                                   '是否满足'],
                                                              'optional_columns': ['Verification '
                                                                                   'ID',
                                                                                   '单位']},
                                                     '守恒残差': {'required_columns': ['守恒量',
                                                                                   '残差',
                                                                                   '容差',
                                                                                   '是否满足'],
                                                              'optional_columns': ['Verification '
                                                                                   'ID',
                                                                                   '单位']},
                                                     '离散精度': {'required_columns': ['离散参数',
                                                                                   '取值',
                                                                                   '目标指标',
                                                                                   '相对变化'],
                                                              'optional_columns': ['验证组',
                                                                                   '用于主判定',
                                                                                   '说明']},
                                                     '收敛诊断': {'required_columns': ['迭代或样本数',
                                                                                   '指标',
                                                                                   '数值',
                                                                                   '判定'],
                                                              'optional_columns': ['用于主判定',
                                                                                   '容差',
                                                                                   '说明']},
                                                     '执行停止证据': {'required_columns': ['迭代或样本数',
                                                                                     '指标',
                                                                                     '数值',
                                                                                     '单位']},
                                                     '外样本验证': {'required_columns': ['划分或窗口',
                                                                                    '指标',
                                                                                    '数值'],
                                                               'optional_columns': ['样本数',
                                                                                    '时间范围',
                                                                                    '基准模型',
                                                                                    '说明']},
                                                     '不确定性区间': {'required_columns': ['指标',
                                                                                     '下界',
                                                                                     '上界'],
                                                                'optional_columns': ['置信水平',
                                                                                     '分位数口径',
                                                                                     '样本数',
                                                                                     '单位',
                                                                                     '统计口径',
                                                                                     '下界单位',
                                                                                     '上界单位',
                                                                                     '下界统计口径',
                                                                                     '上界统计口径']},
                                                     '泄漏检查': {'required_columns': ['检查项',
                                                                                   '是否通过',
                                                                                   '证据']},
                                                     '校准结果': {'required_columns': ['分组或方法',
                                                                                   '预测概率',
                                                                                   '实际频率'],
                                                              'optional_columns': ['样本数',
                                                                                   'Brier分数',
                                                                                   'ECE']},
                                                     '可识别性检查': {'required_columns': ['参数或效应',
                                                                                     '检查方法',
                                                                                     '结论'],
                                                                'optional_columns': ['条件数',
                                                                                     '秩',
                                                                                     '置信区间',
                                                                                     '说明']},
                                                     '预测明细': {'required_columns': ['记录键',
                                                                                   '真实值',
                                                                                   '预测值'],
                                                              'optional_columns': ['时间',
                                                                                   '分组',
                                                                                   '下界',
                                                                                   '上界',
                                                                                   '单位']},
                                                     '误差指标': {'required_columns': ['指标', '数值'],
                                                              'optional_columns': ['数据划分',
                                                                                   '样本数',
                                                                                   '基准值']},
                                                     '综合评分': {'required_columns': ['对象', '综合评分'],
                                                              'optional_columns': ['排名', '等级']},
                                                     '排序结果': {'required_columns': ['对象', '排名'],
                                                              'optional_columns': ['综合评分', '等级']},
                                                     '模型指标': {'required_columns': ['指标', '数值'],
                                                              'optional_columns': ['数据划分', '样本数']},
                                                     '预测或分类结果': {'required_columns': ['记录键',
                                                                                      '真实标签',
                                                                                      '预测标签'],
                                                                 'optional_columns': ['预测概率',
                                                                                      '分组']},
                                                     '空间诊断': {'required_columns': ['诊断项', '数值'],
                                                              'optional_columns': ['显著性', '说明']},
                                                     '参数估计': {'required_columns': ['参数', '估计值'],
                                                              'optional_columns': ['标准误',
                                                                                   '置信区间',
                                                                                   '显著性']},
                                                     '节点结果': {'required_columns': ['节点', '数值'],
                                                              'optional_columns': ['类别', '单位']},
                                                     '边结果': {'required_columns': ['起点', '终点', '数值'],
                                                             'optional_columns': ['容量',
                                                                                  '成本',
                                                                                  '单位']},
                                                     '路径或流结果': {'required_columns': ['路径或流', '数值'],
                                                                'optional_columns': ['起点',
                                                                                     '终点',
                                                                                     '成本',
                                                                                     '单位']},
                                                     '机理分析': {'required_columns': ['对象或机制',
                                                                                   '关系或结论']},
                                                     '状态明细': {'required_columns': ['记录键'],
                                                              'optional_columns': ['状态',
                                                                                   '数值',
                                                                                   '单位']},
                                                     '边界检验': {'required_columns': ['边界条件',
                                                                                   '检验指标',
                                                                                   '结论']},
                                                     '量纲检查': {'required_columns': ['公式或变量',
                                                                                   '量纲',
                                                                                   '结论']},
                                                     '决策变量明细': {'required_columns': ['变量', '取值'],
                                                                'optional_columns': ['单位', '上下界']},
                                                     '方案对比': {'required_columns': ['方案',
                                                                                   '目标值',
                                                                                   '可行性']},
                                                     'Pareto结果': {'required_columns': ['方案',
                                                                                       '目标一',
                                                                                       '目标二']},
                                                     '仿真明细': {'required_columns': ['记录键',
                                                                                   '场景',
                                                                                   '时刻',
                                                                                   '数值']},
                                                     '逐时刻结果': {'required_columns': ['时间', '数值']},
                                                     '逐场景结果': {'required_columns': ['场景',
                                                                                    '指标',
                                                                                    '数值']},
                                                     '重复试验结果': {'required_columns': ['重复编号',
                                                                                     '指标',
                                                                                     '数值']}},
                       'objective_profiles': {'explanation': {'required_any': ['机理分析',
                                                                               '状态明细',
                                                                               '边界检验',
                                                                               '量纲检查']},
                                              'inference': {'required_any': ['模型指标',
                                                                             '参数估计',
                                                                             '预测或分类结果']},
                                              'prediction': {'required_any': ['预测明细',
                                                                              '误差指标',
                                                                              '外样本验证']},
                                              'evaluation': {'required_any': ['综合评分', '排序结果']},
                                              'optimization': {'required_any': ['推荐方案',
                                                                                '决策变量明细',
                                                                                '方案对比',
                                                                                'Pareto结果']},
                                              'simulation': {'required_any': ['仿真明细',
                                                                              '逐时刻结果',
                                                                              '逐场景结果',
                                                                              '重复试验结果']}},
                       'structure_profiles': {'spatial': {'required_any': ['空间诊断', '参数估计']},
                                              'network': {'required_any': ['节点结果',
                                                                           '边结果',
                                                                           '路径或流结果']}}},
 'result_analysis_workbook': {'common_required_sheets': {'运行配置': {'required_columns': ['项目', '值']},
                                                         '分析设计': {'required_columns': ['风险来源',
                                                                                       '分析问题',
                                                                                       '方法',
                                                                                       '指标',
                                                                                       '通过标准'],
                                                                  'optional_columns': ['输入',
                                                                                       '论文作用',
                                                                                       '选择理由',
                                                                                       '检验ID',
                                                                                       '评价协议ID',
                                                                                       '判据ID',
                                                                                       '适用范围',
                                                                                       '必答项']},
                                                         '结论稳定性汇总': {'required_columns': ['核心结论',
                                                                                          '分析方法',
                                                                                          '稳定范围',
                                                                                          '是否保持'],
                                                                     'optional_columns': ['失效边界',
                                                                                          '证据工作表',
                                                                                          '论文位置',
                                                                                          '说明',
                                                                                          '检验ID',
                                                                                          '证据处置ID',
                                                                                          '主张处置',
                                                                                          '影响范围']}},
                              'required_any_sheets': ['参数敏感性',
                                                      '阈值与失效边界',
                                                      '场景压力测试',
                                                      '算法一致性',
                                                      '结构稳健性',
                                                      '异质性分析',
                                                      '误差分解',
                                                      '外样本稳定性',
                                                      '多模型检验',
                                                      '同模型多算法检验'],
                              'ordinary_experiment_protocol': {'version': '1.0.0',
                                                               'observation_statuses': ['completed',
                                                                                        'technical_failure',
                                                                                        'exploratory'],
                                                               'dispositions': ['support',
                                                                                'modify',
                                                                                'reject']},
                              'ordinary_method_sheets': {'参数敏感性': '参数敏感性',
                                                         '阈值与失效边界': '阈值与失效边界',
                                                         '场景压力测试': '场景压力测试',
                                                         '算法一致性': '算法一致性',
                                                         '结构稳健性': '结构稳健性',
                                                         '异质性分析': '异质性分析',
                                                         '误差分解': '误差分解',
                                                         '外样本稳定性': '外样本稳定性',
                                                         'parameter_sensitivity': '参数敏感性',
                                                         'scenario_stress_testing': '场景压力测试',
                                                         'structural_robustness': '结构稳健性',
                                                         'heterogeneity_analysis': '异质性分析'},
                              'comparison_method_sheets': {'model_comparison': '多模型检验',
                                                           '多模型检验': '多模型检验',
                                                           'algorithm_comparison': '同模型多算法检验',
                                                           '同模型多算法检验': '同模型多算法检验'},
                              'sheet_schemas': {'参数敏感性': {'required_columns': ['参数',
                                                                               '基准值',
                                                                               '变化值',
                                                                               '结果指标'],
                                                          'optional_columns': ['变化率',
                                                                               '弹性系数',
                                                                               'Sobol指数',
                                                                               'Morris均值',
                                                                               '单位',
                                                                               '场景']},
                                                '阈值与失效边界': {'required_columns': ['分析对象',
                                                                                 '临界值',
                                                                                 '临界前结论',
                                                                                 '临界后结论'],
                                                            'optional_columns': ['单位',
                                                                                 '搜索方法',
                                                                                 '安全裕度',
                                                                                 '说明']},
                                                '场景压力测试': {'required_columns': ['场景',
                                                                                '变化条件',
                                                                                '结果指标',
                                                                                '是否可行'],
                                                           'optional_columns': ['约束最大违反量',
                                                                                '相对损失',
                                                                                '稳定概率',
                                                                                '说明']},
                                                '算法一致性': {'required_columns': ['算法',
                                                                               '重复编号',
                                                                               '目标值',
                                                                               '是否可行'],
                                                          'optional_columns': ['随机种子',
                                                                               '初值',
                                                                               '运行时间',
                                                                               '最优间隙',
                                                                               '与主结果差异']},
                                                '结构稳健性': {'required_columns': ['替代结构',
                                                                               '核心设定',
                                                                               '结果指标',
                                                                               '与主模型差异'],
                                                          'optional_columns': ['排名相关',
                                                                               '结论是否一致',
                                                                               '说明']},
                                                '异质性分析': {'required_columns': ['分组维度',
                                                                               '分组',
                                                                               '指标',
                                                                               '数值'],
                                                          'optional_columns': ['样本数',
                                                                               '与总体差异',
                                                                               '置信区间',
                                                                               '说明']},
                                                '误差分解': {'required_columns': ['误差来源', '指标', '数值'],
                                                         'optional_columns': ['占比',
                                                                              '分组',
                                                                              '时间范围',
                                                                              '说明']},
                                                '外样本稳定性': {'required_columns': ['划分或迁移场景',
                                                                                '指标',
                                                                                '数值'],
                                                           'optional_columns': ['样本数',
                                                                                '时间范围',
                                                                                '地区',
                                                                                '基准值',
                                                                                '变化率']},
                                                '多模型检验': {'required_columns': ['检验ID',
                                                                               '记录键',
                                                                               '主模型ID',
                                                                               '对照模型ID',
                                                                               '评价协议ID',
                                                                               '实例或场景',
                                                                               '指标',
                                                                               '单位',
                                                                               '主模型数值',
                                                                               '对照模型数值',
                                                                               '差异类型',
                                                                               '差异',
                                                                               '判据ID',
                                                                               '判定'],
                                                          'optional_columns': ['模型族',
                                                                               '对照角色',
                                                                               '结构差异',
                                                                               '数据划分',
                                                                               '重复编号',
                                                                               '随机种子',
                                                                               '可行性',
                                                                               '残差',
                                                                               'gap',
                                                                               '运行时间',
                                                                               '求解器及版本',
                                                                               '停止原因',
                                                                               '子运行ID',
                                                                               '源码位置',
                                                                               '证据位置',
                                                                               '差异单位']},
                                                '同模型多算法检验': {'required_columns': ['检验ID',
                                                                                  '记录键',
                                                                                  '模型ID',
                                                                                  '基准算法ID',
                                                                                  '对照算法ID',
                                                                                  '评价协议ID',
                                                                                  '实例或场景',
                                                                                  '重复编号',
                                                                                  '指标',
                                                                                  '单位',
                                                                                  '基准数值',
                                                                                  '对照数值',
                                                                                  '差异类型',
                                                                                  '差异',
                                                                                  '判据ID',
                                                                                  '判定'],
                                                             'optional_columns': ['随机种子',
                                                                                  '初值',
                                                                                  '计算预算',
                                                                                  '可行性',
                                                                                  '残差',
                                                                                  'gap',
                                                                                  '决策差异',
                                                                                  '运行时间',
                                                                                  '求解器版本',
                                                                                  '停止原因',
                                                                                  '子运行ID',
                                                                                  '源码位置',
                                                                                  '证据位置',
                                                                                  '差异单位']}}}}
# END GENERATED WORKBOOK SCHEMA


def find_project_root(start: Path) -> Path:
    start = Path(start).resolve()
    current = start.parent if start.is_file() else start
    if QUESTION_DIR_PATTERN.fullmatch(current.name):
        return current.parent
    for candidate in (current, *current.parents):
        if (candidate / "模型论文框架.md").is_file() or (candidate / "state" / "project_state.yaml").is_file():
            return candidate
    return start.parent if start.is_file() else current


def result_data_dir(project_root: Path, problem_name: str) -> Path:
    if not PROBLEM_PATTERN.fullmatch(problem_name):
        raise ValueError("problem_name 应为问题一、问题二等中文名称")
    path = Path(project_root) / f"{problem_name}求解"
    path.mkdir(parents=True, exist_ok=True)
    return path


def figure_dir(project_root: Path, problem_name: str) -> Path:
    # 当前活动规则默认不创建图表子目录；MATLAB脚本只打开图窗，用户按需导出。
    return result_data_dir(project_root, problem_name)


def workbook_paths(project_root: Path, problem_name: str) -> tuple[Path, Path]:
    base = result_data_dir(project_root, problem_name)
    return base / f"{problem_name}求解结果.xlsx", base / f"{problem_name}结果深化分析.xlsx"


def matlab_script_path(project_root: Path, problem_name: str, question_number: int) -> Path:
    if question_number < 1:
        raise ValueError("question_number 必须为正整数")
    return result_data_dir(project_root, problem_name) / f"q{question_number}_plot.m"


def _sheet_name(name: str) -> str:
    safe = "".join("_" if ch in INVALID_SHEET_CHARS else ch for ch in str(name)).strip()
    if not safe:
        raise ValueError("工作表名称不能为空")
    return safe[:31]


def validate_answer_sheet_names(answer_sheets: Sequence[str]) -> tuple[str, ...]:
    """Return declared answer names without changing their Excel names."""
    if isinstance(answer_sheets, (str, bytes)):
        raise TypeError("answer_sheets 应为工作表名称序列")
    names = tuple(answer_sheets)
    used: set[str] = set()
    for name in names:
        if not isinstance(name, str):
            raise TypeError("答案工作表名称必须为字符串")
        if _sheet_name(name) != name:
            raise ValueError(f"答案工作表名称必须是合法的最终名称: {name!r}")
        if name.lower() in used:
            raise ValueError(f"答案工作表名称重复: {name}")
        used.add(name.lower())
    return names


def validate_answer_tables(tables: Mapping[str, Any], answer_sheets: Sequence[str]) -> None:
    """Check declared answers against the names that Excel will receive."""
    answers = validate_answer_sheet_names(answer_sheets)
    if not answers:
        return
    missing = [name for name in answers if name not in tables]
    if missing:
        raise ValueError(f"缺少必答结果表: {missing}")
    final_names = [_sheet_name(name) for name in tables]
    if len({name.lower() for name in final_names}) != len(final_names):
        raise ValueError("工作表最终名称存在不区分大小写的冲突")


def _schema_candidates(explicit: Path | None) -> list[Path]:
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    if os.getenv("HSK_WORKBOOK_SCHEMA"):
        candidates.append(Path(os.environ["HSK_WORKBOOK_SCHEMA"]))
    for parent in Path(__file__).resolve().parents:
        candidates.append(parent / "core" / "workbook_schema.yaml")
    return candidates


def load_workbook_schema(schema_path: Path | None = None) -> dict[str, Any]:
    for candidate in _schema_candidates(schema_path):
        if candidate.is_file():
            payload = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            if "solution_workbook" in payload and "result_analysis_workbook" in payload:
                return payload
    return _FALLBACK_SCHEMA


def validate_workbook_tables(
    tables: Mapping[str, Any],
    workbook_kind: str,
    *,
    capabilities: Mapping[str, bool] | None = None,
    schema_path: Path | None = None,
    objective: str | None = None,
    structures: Sequence[str] = (),
    require_quality_passed: bool = True,
    analysis_methods: Sequence[str] = (),
    comparison_plan: Mapping[str, Any] | None = None,
    ordinary_experiments: Sequence[Mapping[str, Any]] | None = None,
) -> list[tuple[str, pd.DataFrame]]:
    if workbook_kind not in VALID_WORKBOOK_KINDS:
        raise ValueError(f"未知工作簿类型: {workbook_kind}")
    return WORKBOOK_VALIDATION.validate_tables(
        tables, workbook_kind, schema=load_workbook_schema(schema_path),
        capabilities=capabilities,
        objective=objective, structures=structures, name_normalizer=_sheet_name,
        require_quality_passed=require_quality_passed,
        analysis_methods=analysis_methods, comparison_plan=comparison_plan,
        ordinary_experiments=ordinary_experiments,
    )


def read_workbook_tables(path: Path) -> dict[str, pd.DataFrame]:
    return WORKBOOK_VALIDATION.read_workbook_tables(Path(path))


def validate_workbook_file(
    path: Path,
    workbook_kind: str,
    *,
    capabilities: Mapping[str, bool] | None = None,
    schema_path: Path | None = None,
    objective: str | None = None,
    structures: Sequence[str] = (),
    require_quality_passed: bool = True,
    analysis_methods: Sequence[str] = (),
    comparison_plan: Mapping[str, Any] | None = None,
    ordinary_experiments: Sequence[Mapping[str, Any]] | None = None,
) -> list[tuple[str, pd.DataFrame]]:
    return WORKBOOK_VALIDATION.validate_workbook_file(
        Path(path), workbook_kind, schema=load_workbook_schema(schema_path),
        capabilities=capabilities,
        objective=objective, structures=structures,
        require_quality_passed=require_quality_passed,
        analysis_methods=analysis_methods, comparison_plan=comparison_plan,
        ordinary_experiments=ordinary_experiments,
    )


def _infer_workbook_kind(path: Path) -> str | None:
    if "结果深化分析" in path.name:
        return "result_analysis"
    if "求解结果" in path.name:
        return "solution"
    return None


def _check_output_path(path: Path) -> None:
    if re.fullmatch(r"问题[一二三四五六七八九十百]+敏感性与鲁棒性结果\.xlsx", path.name, re.IGNORECASE):
        raise ValueError("旧分析工作簿名已退役；使用问题X结果深化分析.xlsx，旧项目按原固定提交运行")
    def retired_directory(candidate: Path) -> bool:
        parts = candidate.parts
        return any(parent == "结果数据表" and PROBLEM_PATTERN.fullmatch(child)
                   for parent, child in zip(parts, parts[1:]))

    if retired_directory(path) or retired_directory(path.resolve()):
        raise ValueError("旧结果数据表目录已退役；使用问题X求解/，旧项目按原固定提交运行")


def write_workbook(
    path: Path,
    tables: Mapping[str, Any],
    *,
    workbook_kind: str | None = None,
    capabilities: Mapping[str, bool] | None = None,
    schema_path: Path | None = None,
    objective: str | None = None,
    structures: Sequence[str] = (),
    require_quality_passed: bool = True,
    analysis_methods: Sequence[str] = (),
    comparison_plan: Mapping[str, Any] | None = None,
    ordinary_experiments: Sequence[Mapping[str, Any]] | None = None,
) -> Path:
    path = Path(path)
    _check_output_path(path)
    kind = workbook_kind or _infer_workbook_kind(path)
    if kind is None and ordinary_experiments is not None:
        kind = "result_analysis"
    if kind is None:
        prepared = WORKBOOK_VALIDATION.prepare_tables(tables, name_normalizer=_sheet_name)
    else:
        prepared = validate_workbook_tables(
            tables, workbook_kind=kind,
            capabilities=capabilities, schema_path=schema_path,
            objective=objective, structures=structures,
            require_quality_passed=require_quality_passed,
            analysis_methods=analysis_methods, comparison_plan=comparison_plan,
            ordinary_experiments=ordinary_experiments,
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=f".{path.stem}.", suffix=".xlsx", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with pd.ExcelWriter(temporary, engine="openpyxl", mode="w") as writer:
            for name, frame in prepared:
                frame.to_excel(writer, sheet_name=name, index=False)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return path
