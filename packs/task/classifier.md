# 题型、结构与验证能力分类器 v2.1

按小问分类，定义见 `core/task_taxonomy.yaml` 完整原文。三个维度分别说明任务目标、有效结构和验证需求，**不直接推出模型名称、算法等级或复杂度**。分类后按 `modules/02_model_design.md` 从题目条件推导结构与化简机会。

## 1. Objective：任务目标

每问选择一个直接交付目标：

- `explanation`：解释机制、推导关系；
- `inference`：估计、检验、关联或因果识别；
- `prediction`：预测未来或未观测样本；
- `evaluation`：评分、排序、分级或综合指数；
- `optimization`：在可行域内选择决策；
- `simulation`：通过状态转移或随机试验生成系统行为。

## 2. Structures：问题结构

按实际需要选择 0–3 项：`physical_mechanism`、`temporal`、`spatial`、`network`、`scheduling`、`game`、`stochastic`、`static_tabular`。

只保留会改变变量、约束、验证或交付的结构。例如，网络可提示检查拓扑、稀疏或分解；物理结构可提示检查守恒、对称或尺度。性质仍须由题面、数据或推导支持。

## 3. Capabilities：必做验证能力

独立判断约束/可行性、均衡/守恒、离散/收敛、外样本、不确定性、泄漏、校准和可识别性需求。它们决定所需验证证据，统一登记在小问顶层 `capabilities`。

`stochastic` 或不确定性需求不自动推出 DRO；`network` 不自动推出 GNN；`temporal` 不自动推出深度时序模型。模型复杂度按真实结构与最小充分性决定。

## 4. 输出格式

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

旧 `classification.capabilities`、`problem_types.primary/secondary` 和 `legacy_task_packs` 作为派生兼容字段，保持与当前三轴分类和顶层 capabilities 一致。

高级方法不是题型标签，也不是默认第二路线。用户明确要求、主模型需要，或高级 comparator 有明确比较目的时，读取 `advanced_method_gate.md` 的完整准入要求。
