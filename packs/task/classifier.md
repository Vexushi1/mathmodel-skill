# 按小问判定任务和结构

先写出本问要交付什么，再按[题型定义](../../core/task_taxonomy.yaml)记录目标、结构和验证需要。用[模型设计](../../modules/02_model_design.md)判断怎样利用这些条件。

## 记录三个维度

- **目标** `classification.objective`。选一个直接交付目标。解释机理用 `explanation`，统计推断用 `inference`，预测未观测量用 `prediction`，评分或排序用 `evaluation`，选择可行决策用 `optimization`，由状态转移或试验生成系统行为用 `simulation`。
- **结构** `classification.structures`。选 0–3 项会改变变量、约束、验证或交付的条件。可选物理、时间、空间、网络、调度、博弈、随机和静态表格结构，名称见题型定义。例如，网络中的容量和流守恒影响可行路径。
- **验证** `capabilities`。按需要在小问顶层记录约束、可行性、均衡、守恒、离散、收敛、外样本、不确定性、泄漏、校准和可识别性。已有分类兼容字段按题型定义与现行字段对应。

按目标和实际结构读取相应题型手册。用户要求高级方法、主模型确需或有具体比较问题时，再读[高级方法的适用条件](advanced_method_gate.md)。

## 示例

```yaml
问题一:
  classification:
    objective: prediction
    structures: [temporal, spatial]
    confidence:
      objective: 0.94
      temporal: 0.86
      spatial: 0.78
  capabilities:
    has_explicit_constraints: false
    requires_feasibility_check: false
    requires_equilibrium_residual: false
    requires_conservation_residual: false
    requires_discretization_check: false
    requires_convergence_diagnostic: false
    requires_out_of_sample_validation: true
    requires_uncertainty_quantification: true
    requires_leakage_check: true
    requires_calibration_check: false
    requires_identifiability_check: false
  reason:
    objective: 输出未观测时空单元的目标变量
    temporal: 使用滞后与滚动验证
    spatial: 邻接和距离改变解释变量关系
```
