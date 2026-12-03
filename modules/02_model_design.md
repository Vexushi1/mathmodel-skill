# Module 02：模型设计、语义闭环、复杂度复审、独立挑战、人工锁模与论文框架

本模块负责把审题结果转成可求解、可验证、可写作的当前模型语义。跨竞赛的公式推理、Model/Solver/Validator 角色、优化模型表达、**Model Construction Rationale**、Algorithm Trace、规则等级、命题预算和 Citation Evidence 由 `core/writing_reasoning_contract.yaml` 唯一定义；Model Challenge 与 Human Model Approval 的唯一行为合同为 `core/model_approval_contract.yaml`；主求解内在数值有效性的字段级规则由 `core/numerical_verification_contract.yaml` 唯一定义。本模块只记录本题实际选择。

## 0. 前置条件

本模块引用的 Authority 均须取得当前来源的适用完整原文，保留前言、父级条件和必要上下文；当前阶段已完整取得时复用，缺段先补读。写作推理合同（WRC）选段同时取得其 `role`、`scope` 与 `rule_governance`。

题意和结构明确后，需要案例参考时读取 `packs/artifact/case_memory_retrieval.md`，按 `case_memory_retrieve` 比较既有模式、条件差异和不可迁移项，记录采用/拒绝理由与本题证据。

只接受 `problem_contract_status=frozen` 的小问。若题意对象、数据角色、约束来源或小问依赖仍存在会改变答案的歧义，退回 Module 01；不得通过代码试错替代审题。

Problem Contract 冻结只回答“题目是什么意思”，不等于模型已获准进入代码阶段。正式任务代码前还必须依次完成当前模型语义闭环、Complexity Sanity、独立 Model Challenge 和用户 Human Model Approval。

## 1. 初始化结构发现、条件驱动化简与主模型生成

本阶段**禁止以“先选模型名、再把题目塞进去”作为默认建模方式**。在提出标准模型类型、正式模型名称或 solver 之前，先回答“题目条件已经替我们解决了多少问题”，把冻结后的 Problem Contract 转成当前小问的数学本体。

### 1.1 问题本体初始化

先区分并登记真正会改变模型的对象：

```text
研究对象 / 索引集合
→ 状态变量 / 决策变量 / 外生输入 / 观测量 / 输出量
→ 定义关系 / 硬条件 / 守恒或不变量
→ 本构或经验关系 / 时空或图结构 / 信息结构 / 随机结构
→ 变量基准、单位、参考系
→ 初始 / 边界 / 终止 / 可行条件
```

特别区分以下语义，不得把它们全部包装成“模型假设”：

- `definition`：定义恒等式、比率或记号关系；
- `hard_condition`：题面明确给出的硬条件；
- `invariant`：守恒量、总量、不变量或恒等约束；
- `constitutive`：本构、经验、响应或拟合关系；
- `observation`：附件/数据直接支持的事实；
- `assumption`：题面未给出、为闭合模型而新增的真实假设；
- `approximation`：数学、物理或统计近似；
- `decision`：可控变量、动作或策略。

若两个同名量采用不同基准、参考系、时间口径或统计口径，应先拆分定义再建模，禁止依赖后文文字补救。

### 1.2 Condition → Consequence：题目条件先转成数学后果

逐条处理会影响模型的题设条件，不停留在“记录条件”，而应尽量形成：

```text
题面条件 / 定义 / 数据事实
→ 数学性质或关系
→ 对变量、状态空间、可行域、计算域或信息集的影响
→ 是否能消元、降维、分解、排序、聚合、缩域或等价变换
```

题目条件优先被视为**潜在的降复杂度信息**，而不只是需要追加给 solver 的约束。典型可利用结构包括但不限于：

- 定义与恒等关系、守恒与不变量；
- 几何/周期/交换对称与等价类；
- 单调性、支配关系、阈值或边界最优；
- 凸性、凹性、拟凸性；
- 可分离性、少量耦合约束、分层/递推结构；
- 排序与 exchange argument；
- 稀疏性、局部性、带状/块带状结构；
- tree / DAG / bipartite / flow / matching 等拓扑；
- 时间/空间尺度、小参数、无量纲关系；
- 最小充分状态、充分统计量；
- 独立性、条件独立、期望线性、确定性等价等概率结构；
- 对数、比值、累计量、势函数、坐标映射、特征分解等等价变量变换；
- “首次、各处、低于、不超过、持续满足”等 predicate / event 结构；
- 决策时点可知信息、先后决策与时间因果。

是否成立必须由题面、数据、定义或数学推导支持，不能仅凭题型标签机械宣告。

### 1.2A 文献证据增强型模型研究（新设计/实质修订时）

本节在 **Problem Contract 冻结与独立结构判断**之后、主模型确定之前执行。先读取 `core/literature_research_contract.yaml` 与 `packs/artifact/literature_research.md` 完整原文，按其步骤研究，再完成本题选择。

1. 首次设计、明确重选模型或数学结构实质修订时，评估本问的外部证据需求；已批准模型的常规代码、结果、绘图和论文编辑沿用已有研究。题意尚未冻结时返回 Module 01。
2. 以独立结构判断形成 Research Brief；有外部证据需求且工具可用、获授权时实际检索，记录来源、访问等级、适配判断和未解决问题。无需外部证据时说明 `not_required` 理由。
3. 将文献候选与 Condition → Consequence 推导比较，记录采用、调整、对照或否决理由。创新主张写清已有结构、本题缺口与待验证机制；关键外部前提尚未核实时，先在 Model Challenge 中修复。
4. 形成 `proposed_model_spec` 后，将本题实际使用的方法、参数来源和 Citation Evidence 写入既有框架；需要显式核验研究报告时，按 Pack 的只读入口检查。

随后继续 §1.3 化简等级、§1.4 最小充分主模型、§1.5 Comparator 和 §1.6 Solver，完成语义闭环、Complexity Sanity、独立双审与用户批准。

### 1.3 化简证据等级

读取 `core/writing_reasoning_contract.yaml` 的 `model_construction_rationale` 完整原文。改变变量集、候选域、状态空间、计算域或维度的化简，按其中 `writing_reasoning_contract.model_construction_rationale.reduction_language` 分级：

```text
exact             = 与原问题严格等价或可逆
proven_sufficient = 已证明保留全部所需最优/临界/可行对象，或至少一个所需最优解
heuristic         = 启发式缩域、近似、surrogate 或经验压缩
```

优先级不是“越简单越好”，而是：在能够保留题目所需信息时，`exact / proven_sufficient` 的结构化简优先于算法升级。`heuristic` 必须保留被舍弃信息、适用边界与后续验证范围，不得因计算成功升级成严格等价。

### 1.4 最小充分主模型

完成条件—后果推导后，先写出**化简后的真实问题**，再构造当前主模型。主模型的默认定义是：

> 在完整回答题意、保留关键机制、满足硬约束、精度与输出要求的前提下，变量、状态、自由度、机制或计算复杂度不能再进一步合理减少而不损失必要信息的当前最小充分模型。

“最小”不等于低级；如果更简单模型会失去题面必要机制、精度、可行域或输出能力，则它不是最小充分模型。更复杂的模型若是满足充分性的最小必要结构，也可以成为主模型。

形成主模型前至少内部回答：

- 哪些变量/状态已被定义、守恒或结构关系消去，为什么；
- 哪些题面条件真正改变了模型；
- 哪些机制必须保留，否则会改变目标量或可行性；
- 哪些看似高级的结构不需要进入主模型，为什么；
- 是否还存在更简单模型可以完整回答；
- 若继续简化，首先会损失哪一项必要信息。

主模型先闭合，之后再登记**标准模型类型**和**正式模型名称**；不得用 solver 名称代替模型本体。

### 1.5 Comparison Envelope：对照模型按信息价值选择

不再要求“每问至少经典稳健 + 高级创新两条路线”。每问必须有一个当前最小充分主模型；对照模型数量为 `0..N`，只在能够回答明确比较问题时保留。

可选 comparator 角色包括：

```text
simple_baseline / high_fidelity / advanced_method / ablation
alternative_structure / upper_bound / lower_bound
deterministic / stochastic / low_dim / high_dim
analytic / numerical / exact / heuristic / independent_solver / stress_model
```

一个 comparator 至少说明：比较目的、它相对主模型增加/删除什么、能提供什么额外信息、为什么不是当前主模型、在哪个阶段产生真实证据。高级模型完全可以作为高保真参照、机制增强、鲁棒/随机对照或先进算法 benchmark，但“更高级”本身不是比较目的。

准备在 accepted 后使用的比较候选，按 `modules/03_result_analysis.md` 的两类定义关联检验 ID、比较问题和范围引用：更换数学模型为 `model_comparison`，保持原数学模型更换求解方法为 `algorithm_comparison`。角色名称不决定检验类型。Module 02 只登记候选规范及范围审查，不伪造尚未存在的具体结果分析计划；accepted 后按真实主结果冻结 required 项与证据。Comparator 的 planned 状态不能替代实际执行和处置；未执行探索候选不得进入正式比较主张。

若 comparator 证明当前主模型遗漏题面必要结构、精度不足或化简不成立，应回到本模块重新定位**缺失的最小必要结构**并形成新的最小充分主模型；不能简单把最复杂模型自动升级为主模型。

准备使用 W-DRO、CVaR、MPEC、Stackelberg、ALNS、GNN、空间杜宾、DML、强化学习、深度学习等作为主模型时，按需加载 `packs/task/advanced_method_gate.md` 的完整准入；作为正式定量 comparator 时也必须说明比较目的、数据/计算可行性和证据边界。

### 1.6 Solver 必须后置且服从结构

只有主模型数学结构已经确定后才选择 solver。先检查解析/半解析关系、专用结构算法、递推/排序/网络流/DP、凸优化、稀疏/带状数值结构、低维确定性数值法；这些不足以满足当前问题时，再升级通用 solver、元启发式或大型学习模型。

最终建模链应优先形成：

```text
题目条件
→ 数学后果
→ 结构化简/分解
→ 化简后的真实问题
→ 最小充分主模型
→ Comparison Envelope（按需）
→ 结构匹配 Solver
```

而不是“问题复杂 → 直接上高级算法”。

按 `core/user_execution_contract.yaml#solver_backends` 在全题数值需求与各问能力审视完成后一次选定项目根求解后端，并在框架全局口径记录后端及理由；各问仍记录自己的数学 solver、适配理由和所需依赖，环境未核验部分如实列出。项目选择与各问求解方案并入现有 Model Approval Brief，不新增审批。纯实现语言改变不进入 SIB；算法、离散方式或数学保证改变仍按当前语义治理处理。

主模型选定后，按 §4.7.1 登记局部建模理由、适用边界和下游作用。

## 2. 数据协议与预处理必要性判定

先取得 `core/global_preprocessing_contract.yaml` 的适用原文，按 `judgment_framework` 审计数据，按 `decision_gate`、`activation` 和 `operation_gate` 判断处理必要性。沿用 Module 01 的字段—含义—单位—粒度—范围—关联键，记录影响当前模型的问题及证据。

需要处理时，按 `method_selection`、`missing_data_policy` 与 `prediction_boundary` 选择方法，再按 `paper_evidence_contract` 登记公式或映射、参数依据、验证与图表证据计划。无真实数据时可模拟，记录生成机制、参数来源和随机种子。

完成审计和当前主模型/对照模型设计后、形成 `proposed_model_spec` 与双审前，按合同字段锁定 `preprocessing_decision`：

- 数据可直接支撑模型：`not_needed`。
- 只有本问需要变换：`question_local`，在本问实现。
- 需要公共变换，或用户明确要求统一数据总表：`project_level`。无需改变观测值时用 `structural`；多问共享数据本身只触发审计。

数据角色、判定与处理口径进入当前模型语义；变更按该合同的 `semantic_governance` 和本模块 §8 更新修订与实际依赖。批准后，`project_level` 进入 Module 03P，其余进入主求解。

## 3. 变量、假设与三轴分类

区分决策变量、状态变量、中间变量、参数、目标、约束和评价指标。变量记录符号、名称、类型、单位、范围、现实含义和代码变量。

假设按必要性而非数量保留。只有实质改变变量、约束、目标、分布、状态转移、近似误差或适用边界的条件才作为假设；题面事实、数据事实、确定性定义和单位约定不伪装成假设。共享假设与局部假设按实际作用分层。

逐问锁定：

1. `classification.objective`：最终直接交付目标，只保留一个；
2. `classification.structures`：真正改变变量、约束、验证或交付结构的特征，最多三个；
3. 顶层 `capabilities`：必须执行的可行性、残差、外样本、不确定性、泄漏、校准或可识别性检查。

`capabilities` 的唯一权威位置是小问顶层。兼容别名存在时必须与顶层一致；旧 `problem_types/legacy_task_packs` 只能由三轴分类派生。

## 4. 题面—数学—代码—输出语义闭环

每个核心对象、条件、变量、约束和输出至少建立以下链条；同一问按 `Qn-REQ-xx` 逐项展开必答量：

```text
题面对象/要求
→ 数学变量、关系、目标或约束
→ 实现变量/函数
→ 工作簿输出或验证证据
```

| 题面来源/需求编号 | 数学层 | 计算层/返回值 | 预期输出位置 | 状态 |
|---|---|---|---|---|
|  |  |  |  | closed / gap |

逐项说明输出的对象、粒度、单位及并列值处理。新增派生量写入现有 SIB `variables` 与相关数学关系/算法语义，用稳定 ID 关联此表；实际文件、工作表、字段、记录键和数值在求解后写入“结果摘要→证据位置”。已定义的量只缺导出时补返回与落表；新增数学量或改变求解含义时按模型变更复审。

Hard gap 包括：

- 题目要求有、代码没有；
- 只返回总量而遗漏逐对象答案，或已计算的必答量未进入返回值与输出；
- 核心代码对象有、数学来源没有；
- 论文隐含约束/变换无法由题意、数据或机制支持；
- 同名不同义；
- 单位、时间/空间粒度或索引断裂。

关键项全部 closed 后，`semantic_closure_status=passed`。

### 4.1 核心 Formula Trace

先读取 `core/writing_reasoning_contract.yaml#formula_reasoning_chain` 完整原文，其中唯一定义 `Source–Derivation–Destination` 与 Formula Role。只登记当前模型的 Core Formula Trace；普通 `routine_algebra` 默认不登记，不因补齐字段扩大公式数量。

| Formula ID | 对应小问 | Role | Source | Depends on | Derivation | Destination | 代码/证据锚点 | 状态 |
|---|---|---|---|---|---|---|---|---|
| F1 | Q1 |  |  |  |  |  |  | closed / gap / stale |

`对应小问` 与 `Role` 必须在模型设计阶段显式登记，使后续 `模型论文框架.md#逐问写作能力预检` 可以直接消费当前 Formula Trace；不得把缺失角色拖到写作阶段再凭上下文猜测。机器只核验字段、来源、依赖、去向和锚点是否存在，不从正则判断数学角色或公式正确性。存在 gap 时不得用代码实现或论文润色补洞。

### 4.2 共享基础与跨问增量

读取 WRC 的 `writing_reasoning_contract.shared_foundation` 与 `cross_question_progression` 完整原文，按实际依赖决定共享基础、允许内容和关系图准入；独立小问明确 `independent`。

| 小问 | 继承结构 | 新增对象/条件 | 新增数学结构 | 困难变化 | 求解变化 |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

本表记录跨问数学增量；solver 的适配与变更理由按 §4.7.2 登记。

### 4.3 数值参数证据计划

读取 WRC 的 `numerical_parameter_evidence` 完整原文，登记影响当前主计算精度、离散近似、搜索分辨率或 solver 停止的参数；题面固定参数只注明来源，不机械比较。

| 参数 | 数学作用 | 候选范围/来源 | 证据指标 | 选择规则 | 最终值状态 |
|---|---|---|---|---|---|
|  |  |  |  |  | pending |

证据指标按本题采用精度、收敛、误差、可行性或计算代价；必要时补记最终值是否改变主结论。

当前主计算正确性所需的网格/步长/容差证据属于 03A/PQS；accepted 后现实参数扰动、场景压力和结论稳健性仍属于 03B。不能因为比较了多个离散值，就把参数选取包装成鲁棒性分析。

### 4.4 Primary Quality Specification（PQS）

读取 `core/numerical_verification_contract.yaml` 完整原文，按当前小问顶层 `capabilities`，在现有 `validation_plan` / 模型论文框架中登记 **Primary Quality Specification**。PQS 只规定当前 locked model 与声明数值方法的最低内在有效性；可行性、残差、离散/收敛、bound/gap/termination 及主预测等协议按该 Authority 适用。

每项至少记录：

```text
PQS ID
→ capability
→ protocol
→ target
→ metric
→ criterion / threshold
→ threshold source
→ evidence worksheet
→ blocking
```

阈值必须在主求解代码生成前有来源，可来自题目/官方精度、数学定义、locked model tolerance、solver tolerance、数值方法精度目标或明确论证的项目标准。禁止先看结果再挑一个刚好能“通过”的阈值。

PQS **不得包含**参数敏感性、现实参数扰动、场景压力、替代算法/结构、多 seed / 多初值结论稳定性、异质性、误差分解、广义外样本稳定性或消融。这些只作为候选风险记录，必须等 `accepted_solution_workbook` 后由 Module 03B 根据真实主结果决定是否进入正式 `result_analysis_plan`。

PQS 决定本次主计算能否 accepted；downstream risk hints 只提示后续深化，不提前执行或写入主求解入口。

### 4.5 Citation Evidence 计划

读取 WRC 的 `citation_evidence` 完整原文，为实际采用的外部经验参数、数据、领域事实、非显然标准定理、方法来源和既有研究比较登记核心 claim。

| Claim ID | 主张/来源对象 | 类型 | Citation Key | 预期正文位置 | 状态 |
|---|---|---|---|---|---|
| C1 |  | method / theorem / parameter / data / domain_fact / prior_comparison |  |  | pending / current / stale |

设计阶段可标 pending，写作前闭合所需外部 claim。方法卡、检索尝试与 Citation Key 不互相替代，保留可定位的原文依据；自身推导与赛题真实数值结果不得以引用替代。

### 4.6 Algorithm Trace 与呈现模式

算法选择后读取 WRC 的 `algorithm_presentation` 完整原文，确定论文呈现模式：

```text
not_needed → 相邻公式 + 简短求解说明即可
stepwise   → 多阶段数学求解流程，控制流不是主要信息
pseudocode → 循环/分支/候选筛选/修复/停止规则本身是方法信息
```

只有 `stepwise` 或 `pseudocode` 才建立 current Algorithm Trace；`not_needed` 不创建装饰性算法框。Trace 至少记录算法作用、输入、核心操作、终止条件、输出、呈现模式与状态，并按需要连接状态/决策变量、循环/分支、Formula、Proposition、Constraint、实际代码和工作簿证据。

内部闭环：

```text
模型结构/已证明性质
→ Algorithm Trace
→ 论文算法步骤
→ 代码真实实现
→ 工作簿结果或验证证据
```

命题若改变候选域、可行保持、阈值或停止条件，把其锚点连到受影响的算法步骤。采用 `stepwise` 或 `pseudocode` 时，取得 `packs/artifact/algorithm_flow.md` 完整原文。

### 4.7 Model / Solver / Validator、建模理由与论文身份字段

读取 WRC 的 `model_solver_validator_roles`、`model_naming`、`optimization_model_expression`、`model_construction_rationale` 和 `solver_justification` 完整原文，登记当前小问的论文身份事实。

每问至少能恢复：

```text
标准模型类型
正式模型名称
Model：数学上求什么
Modeling gap：现有关系还不能判断/表达/优化什么
Model choice rationale：为什么当前数学结构能闭合该 gap
Applicability conditions：当前结构在哪些条件/范围内成立
Key exploitable structure：真正可利用的单调、凸性、对称、边界、分解、低维、可枚举等性质
Reduction provenance：exact / proven_sufficient / heuristic（若发生缩域/降维）
Solver：主求解器/分解求解结构及本题适配理由
Solver preconditions：当前求解真正依赖的结构条件及其作用范围
Validator / baseline / alternative：独立验证角色及 evidence anchor
```

对优化/调度/路径/分配/控制类小问额外登记：

```text
主要决策变量或决策对象
→ objective 的现实含义
→ 核心约束来源
→ 核心模型收束状态
```

正文写“另用某算法”时，须有 `baseline / alternative / validator` 角色和实际 evidence anchor；计划候选按 §1.5 登记，不能冒充已完成对照。

#### 4.7.1 Construction Rationale 记录

对非平凡模型选择、判据、近似、surrogate、结构缩减或后问模型增量，建议在当前 `模型论文框架.md` 中保存以下事实：

```text
current_structure:
modeling_gap:
chosen_structure:
why_this_structure:
applicability_conditions:
limitations_or_failure_boundary:
downstream_role:
```

这些字段是写作事实源，不要求逐字段原样进入论文。简单解析题或直接计算若不存在实质 model choice，可标记 `not_applicable`，不得为填字段制造理由。

#### 4.7.2 Solver Preconditions 与求解递进

solver 第一次使用时只登记当前真正依赖的前提，例如根定位的局部 bracket/事件结构、枚举的候选完整性、梯度法的可用局部变化、分解的原模型映射、局部搜索的初值/邻域范围或启发式的搜索域与 claim scope。不要复制算法全部理论条件。

后问沿用时记录仍支持适配的继承结构与新增变化；更换时说明新增维度、离散性、耦合、非光滑、不确定性或规模怎样使原 solver 不再足够。

若这些前提只能在局部区域成立，则 solver 与最终 claim 的适用范围也只能保持局部；不得把局部搜索或 heuristic 结果升级为全局性质。

#### 4.7.3 问题章节小节规划

读取 WRC 的 `subsection_granularity` 完整原文，记录每问论文小节规划与该状态，防止机械切碎或过度合并。局部标题至少能恢复：

```text
heading
role
independent_task
depends_on
reason_to_separate
main_formula_or_evidence
downstream_use
```

简单优化中“决策变量—目标—约束—汇总”内容很薄时可连续组织；若各自存在独立公式组、关键约束证明、结构化简、参数证据或后文需要明确回指，则允许使用短而清楚的三级标题。标题数量和字数都不是质量指标。

### 4.8 机理/几何结构有效性（按需）

只有当当前小问确实包含几何判定、连续事件、机理约束嵌套优化、多资源协同、候选域缩减或 surrogate / decomposition 时，才把相应要求纳入现有 `semantic_closure`、Complexity Sanity、Model Challenge 和 Human Approval。

#### 4.8.1 Predicate Closure：先闭合“成功/失败到底是什么”

碰撞、遮挡、覆盖、可见、进入/退出、接触、包含、到达等布尔事件必须从自然语言闭合到可计算判据。当前模型至少能恢复：

```text
physical event
→ object domain / active or visible subset
→ reference frame
→ exact mathematical predicate
→ quantifier order
→ line / ray / segment / surface / volume semantics
→ exact or approximate status
→ implementation predicate / evidence anchor
```

不得把无限直线、射线和有限线段默认等价；不得把点、边界、表面和实体默认等价；不得把“对所有对象存在一个资源”与“存在一个资源满足所有对象”默认等价。若模型通过对称性、凸性、可见性、极值原理或临界点把连续对象缩减到活动边界/有限临界集，必须同时登记该缩减的依据。

若存在两个数学上独立、代价合理的等价判据，可规划一个作主判据、另一个作实现交叉复核。**数值一致不能替代等价性证明**；机器只检查声明与 evidence anchor，不从代码或正则自动推断数学等价。

#### 4.8.2 Event Topology / Boundary：先确定事件区间结构，再定位临界时刻

连续时间事件先定义 `I(t)`、`g(t)` 或等价状态关系，再说明事件集合可能是单区间还是多区间。若不能证明只存在一个区间，不得先验把事件写成单个 `[T_s,T_e]`；应允许表示为若干进入/退出区间的并集。

二分、牛顿、单调搜索或其他根定位方法使用前必须给出适用的局部结构：搜索域与 bracket、符号变化/单调性/单峰或相位依据、左右端点更新规则、容差、停止条件以及多次切换时的粗定位/分段策略。全局状态呈 `0→1→0` 或更复杂切换时，“函数连续”本身不足以证明可以在全区间直接二分。

若 event boundary 的 bracket、相位和更新规则是算法的实质信息，应连接 Algorithm Trace；若只是单次直接求根且相邻公式已足够恢复，则保持 `algorithm_presentation=not_needed`，不为形式额外生成伪代码。

#### 4.8.3 Reduction Provenance：缩域必须区分证明与启发式

对改变候选域、搜索空间、活动边界或分解范围的缩减，登记采用的等级及实际证据：

- `exact` 给出与原问题等价/可逆的关系；
- `proven_sufficient` 给出保留至少一个原问题最优解或全部所需临界/可行解的命题、证明或充分性依据；
- 无充分性证明的物理直觉、经验、粗数据或预算缩减标为 `heuristic`，保留被排除区域，设计弃置域反例检查或有限覆盖证据，并在 claim scope 中承认验证范围。可选 coarse grid、Latin Hypercube、Sobol、随机可行采样、边界扫描，具体方法按题型和维度确定；
- heuristic 缩域不得仅因主 solver 在缩域内停止就升级为“全局最优”。其最终 claim strength 继续服从现有 Claim Strength Calibration。

上述弃置域检查若需要题目专属计算，仍受 Human Approval 和 `core/user_execution_contract.yaml` 约束；助手不得为了在审批前“证明 solver 适用”而私自运行赛题代码。

#### 4.8.4 Solver Applicability：由目标/可行域结构决定算法族

solver 选择先使用可证明结构：连续/可微、凸性、单调性、可行域连通性、离散性、事件跳变、单次评价代价和问题规模。对几何判据嵌套、可行域极稀疏、目标大面积零/平台、强非光滑或分段切换的问题，不能只因为决策变量连续就默认局部梯度 NLP 适用。

若解析结构不足以判断，可在 proposed model 中设计一个**条件式 solver applicability probe**，例如记录：

```text
finite evaluation rate
feasible ratio
non-degenerate objective ratio
plateau / zero-mass ratio
local finite-difference activity
jump / nonsmooth evidence
dimension
single-evaluation cost
```

该 probe 是 solver 适配诊断，不是主结果，也不是 03B 的参数敏感性。审批前只能定义 protocol、阈值来源、solver 分支与 fallback，不能由助手执行题目专属数值试跑。若用户批准的是“probe 判据 → solver A/B 分支”的完整条件式策略，则用户本地 full-fidelity 执行可按该已批准策略选择分支；若实际 probe 触发了未在批准语义内的新算法、搜索域或模型修改，则现有 semantic governance 使旧 approval stale，并回到本模块重新审查。

probe 的采样设计、指标解释和分支判据须匹配当前模型尺度、目标定义与数值预算，执行前锁定来源；不得设置跨赛题通用的固定比例、维数或目标阈值来机械决定 DE/GA/PSO/NLP，也不得看完结果后 post-hoc 调整判据以迎合预选 solver。

当有效目标区域和局部变化区域极稀疏、有限差分长期近零或事件判据造成明显跳变时，局部梯度法不得作为唯一主 solver；应优先考虑进一步结构缩域、候选生成、全局/无导数搜索、分解或“全局粗搜 + 局部精修”。

#### 4.8.5 Multi-resource Composition：先声明组合算子和量词

多个资源共同作用时，必须明确真实组合语义，例如：

```text
sum / union / intersection / max / min / forall-exists / exists-forall / custom
```

并写出相应数学关系、重叠/互补/同步/共享约束和量词顺序。时长相加不自动等于区间并集；单资源独立最优不自动等于联合最优；存在合作覆盖时不得把多资源问题静默解耦为多个独立单体。

#### 4.8.6 Surrogate / Decomposition：最终回到原始耦合模型

使用 pairwise capability、松弛、代理目标、分层分解、先分配后连续优化或其他 surrogate / decomposition 时，至少区分：

```text
original model/objective
surrogate or subproblem objective
mapping to full decision
final original-model reevaluation
```

surrogate 可以承担筛选、分配、产生初值或缩域角色，但最终推荐方案原则上必须回到原始目标和全部原始硬约束复算。若规模使完整回算不可行，必须显式保留剩余近似、遗漏耦合和实际 claim scope，不能把 surrogate objective 直接冒充原问题最终目标值。

#### 4.8.7 与 03A / 03B 的边界

当前模型语义和主算法适配性按以下分工衔接 `core/numerical_verification_contract.yaml`：

- 当前精确判据、事件定位精度、当前缩域/solver 策略内部成立所必需的证据，以及当前推荐方案的 original-model 回算，可进入 03A；
- 参数敏感性、现实扰动、压力场景、替代算法/结构、多 seed / 多初值结论稳定性、广义失效边界仍只属于 accepted 后的 03B；
- 不新增工作簿 Schema、Project State 字段或独立结构审查报告。适用信息只写入当前 `模型论文框架.md`、Formula/Algorithm Trace、现有 challenge/approval 和后续真实 evidence anchor。

## 5. 复杂度合理性复审

当前最小充分主模型形成后、进入 Model Challenge 前检查题目复杂度是否被异常压扁。触发复审的典型 flag：

- `unused_problem_conditions`；
- `unused_attachment_fields`；
- `unexpected_dimension_collapse`；
- `unexpected_decoupling`；
- `dynamic_to_static_collapse`；
- `multi_agent_to_independent`；
- `inactive_key_constraints`；
- `downstream_copy`；
- `implausibly_easy_computation`。

出现 flag 不等于模型必错，但必须说明：简化是否来自严格等价/可证明降维/主导机制；删除的耦合、状态、边界和约束依据；未使用字段为何冗余；极端/边界/小规模复核是否支持；是否先利用可解释结构再选择算法。

对 §4.8 适用问题，逐项复查判据、事件、缩域、组合、solver 适配、原模型回算安排及已有证据；finding 复用现有 `review_required/blocking/warning` 治理，不建立新的 machine-state gate。

无法解释则 `complexity_sanity_status=review_required`，不得进入 Model Challenge，更不得进入求解。

## 6. Independent Model Challenge

Problem Contract、语义闭环、Formula Trace、`preprocessing_decision` 与 Complexity Sanity 达到设计要求后，形成 `proposed_model_spec`。取得 `core/model_approval_contract.yaml` 完整原文，按 `model_challenge` 执行两轮独立审查；字段齐全不能代替数学判断。

当前 verdict、required actions 与 residual warnings 写入 `模型论文框架.md`，机器状态写入 `state/project_state.yaml`；不创建 `MODEL_REVIEW_AI.md`、`HUMAN_MODEL_REVIEW.md` 或 `AGENT_RUNS.md`。

### 6.1 Model Reviewer

按 `model_challenge.reviewer_pass` 与 `check_semantics` 做正向适配审查，连接本题证据：

- 按 `required_answer_closure` 逐项核对冻结题意与必答量，检查 §3–§4 的变量、目标、约束、Formula Trace 和预处理口径。
- 按 §1 判断结构化简是否充分利用条件、主模型是否最小充分、comparator 是否回答真实比较问题；按 §4.7 核对建模缺口、理由、适用/失效边界、模型名称与 Model / Solver / Validator 角色。
- 核对最终可计算模型、solver 前提与跨问沿用/变更依据、关键数值参数证据；适用时逐项检查 §4.8 的数学闭环。
- 检查项目后端、求解器与依赖能否支持 full-fidelity 计算，PQS 能否判定当前主计算；候选深化风险应关联核心结论，不以机械堆图代替验证。
- 判断模型能否准确进入论文，必要证明、结构化简、参数证据和 solver stage 是否可恢复，§4.7.3 的小节规划是否避免机械切碎与过度合并。
- 使用外部研究时，按批准合同核对原文方法、本题适配与来源等级；研究记录的格式验证不能代替这些判断。

### 6.2 Devil's Advocate

按 `model_challenge.devils_advocate_pass` 独立反查：

- 从原始题干重新枚举必答量，执行 `output_omission_or_substitution`；寻找会改变答案的合理解释、便利假设、闲置题设/字段和预处理语义损伤或泄漏。
- 同时挑战冗余复杂度与过度简化：是否遗漏精确化简，是否有更简单且充分的 baseline；是否错误解耦、静态化、拆成独立单体，或使关键约束长期无效。
- 对 §4.8 的对象域、量词、事件局部结构、缩域充分性、资源耦合、原模型回算和 solver 搜索信息逐项寻找反例；不得以局部验证、heuristic 或 surrogate 结果冒充全局性质。
- 检查 post-hoc 主质量阈值、把参数敏感性/替代算法等 03B 工作塞入 03A、以 solver 包装模型，以及“显著、全局最优、强鲁棒”等超出证据等级的预设主张。
- 存在文献候选时，质疑近期研究偏好、原文假设与本题边界不一致、数据不可获得和夸大创新。

两次审查必须独立形成结论。若运行环境支持独立子 Agent，可并行；不支持时执行两个分离 review pass，第二次不得以第一次 verdict 为起点。

### 6.3 Challenge Gate

严重度复用现有治理：

- `blocking`：必须回到当前 Module 02 修复，用户不能用“直接批准”绕过；
- `review_required`：必须修复或给出具体、可验证的 justification 后才能继续；
- `warning`：允许保留，但必须进入 Model Approval Brief 的 residual warnings。

只有无 blocking 且所有 `review_required` 已处理后，`model_challenge_status=passed`。否则为 `revision_required`；当当前模型语义变化时旧 challenge 变 `stale`。

## 7. Human Model Approval 与正式锁模

`model_challenge_status=passed` 后，读取 `core/model_approval_contract.yaml#human_approval` 完整原文，按 `approval_brief_fields` 与 `approval_brief_field_semantics` 形成 Model Approval Brief。从当前框架说明：

- 标准模型类型、**modeling gap 与 why-this-structure**、适用/失效边界、最小充分性、结构化简 provenance，以及启用 comparator 的比较目的；
- Solver/Validator 角色、适配理由与 solver preconditions、Algorithm presentation、数值参数证据计划和 PQS 门槛；
- 下一阶段实现范围：项目根唯一后端、各问求解器、依赖核验情况和 residual warnings。

若 §4.8 适用，暴露会改变求解语义的精确判据、事件边界策略、缩域 evidence level、组合算子、条件式 probe/分支和 surrogate→original 回算要求；不适用项不列空字段。

用户必须明确批准当前模型；疑问、继续讨论或沉默不构成批准，按合同示例判断。

批准后，在框架当前审批节保存批准小问、semantic revision、用户原话及消息来源，连同当前模型和两次审查结论一起保存。已有项目状态同步记录：

```text
human_model_approval_status = approved
approved_semantic_revision = current semantic_revision
```

宿主不能直接写项目文件时，交付更新后的完整框架。机器身份字段按实际验证结果填写；普通比赛按 `core/model_approval_contract.yaml#human_approval` 继续，无需先运行仓库检查。

语义关系严格区分：

```text
selected_models
→ proposed_model_spec
→ Model Challenge passed
→ awaiting_model_approval
→ explicit Human Model Approval
→ locked_model_spec
```

`locked_model_spec` 对应用户已批准的当前模型与 semantic revision。尚未取得明确批准时停在 `awaiting_model_approval`。

## 8. 模型语义修订、审批失效与跨问传播

`模型论文框架.md` 只保存当前有效模型。Git 保存历史；`state/project_state.yaml` 记录当前语义修订号、变更类别、依赖、structured identity/text provenance、challenge/approval 状态和 stale。

题意解释、数据范围、变量、参数、假设、目标、约束、预处理、算法语义或小问依赖变化时递增 `semantic_revision`。对 4.8 适用的问题，精确判据、事件拓扑、候选域/缩域依据、组合算子、solver 条件分支或 original-model 回算语义发生实质变化时，应归入现有最贴近的 `constraint / assumption / algorithm / dependency / objective` 等变更类别，而不是为 v7.17 新造 Project State 枚举。

实际模型变化后，旧 `model_challenge_status`、`human_model_approval_status` 与 `locked_model_spec` 变 stale，重新完成受影响的设计、双审与批准。Markdown 排版、纯措辞、图注、公式编号、小节标题压缩、结果位置回填和不改变模型的 LaTeX 文件拆分沿用原批准。

跨会话恢复先读当前模型和保存的批准，核对小问、revision 与实际模型内容，再读取本问所需输入并继续；机器字段缺失不触发重复批准。

在 SIB 的 `dependencies` 中保留每项依赖的选择器，在项目状态的 `depends_on` 中按上游题号和类型登记传播关系。例如 Q2 用到 Q1 同一类型的两个选择器，在状态中只需登记一条对应的边。语义治理和运行时按 `core/state_transition_contract.yaml#dependency_alignment` 核对两处登记；遇到矛盾时，按诊断修正对应依赖后再使用受影响小问的批准。

显式启用机器验收时，`scripts/validate_semantic_governance.py` 先建立当前验证基线，再按批准合同核对已保存的双审和用户批准、恢复对应状态并绑定身份，由 `scripts/validate_model_approval.py` 校验。治理引起的机器 stale 不会删除框架中的批准记录；实际模型变化仍按上段处理。

## 9. 命题与证明规划

命题是全文级决策，不按小问机械分配。读取 WRC 的 `proposition_governance` 与 `proposition_downstream_consequence` 完整原文，确定本题命题及证明作用。

**全文正文正式命题最多 4 个，不设超额豁免。** 先筛选真正需要单列命题的性质；如果规划超限，合并同质命题或将普通性质改为连续推导，只有不影响正文主论证闭环的技术细节才考虑进入附录。核心命题及其必要证明不能因预算外移或被删掉；旧 `proposition_budget_status` / `proposition_budget_reason` 仅为历史记录，不能替代调整正文规划。

命题 ID 使用 `P1, P2, ...` 作内部稳定追踪编号，历史编号无需因删改重排为 P1--P4，但正文正式命题总数仍不得超过 4 个。正式论文按章节显示“命题 4.1、命题 6.2”等。

每个保留命题记录前提/定义域、结论、证明等级、建模作用、下游计算作用、数值复核、失效边界和状态。数值复核不能替代证明。显式证明请求或命题计划非零时，取得 `packs/artifact/proposition_proof.md` 完整原文。

模型、参数、约束或定义域变化时逐个复核相关命题，不再成立则 stale。

## 10. `模型论文框架.md`

`proposed_model_spec` 形成后按 `templates/model/model_paper_framework.md` 建立或更新项目根目录 `模型论文框架.md`，保存当前模型、双审结论及批准记录；用户批准后更新为 `locked_model_spec`。SIB 内嵌于框架，机器身份解析复用 `scripts/semantic_identity.py`。

研究检索发生在正式框架创建之前时，不能凭聊天历史冒充已经落盘的当前证据。框架一旦按既有规则创建，只保存本题采纳的可核查外部方法、对应原始条件、被拒的关键路线理由和必要 Citation Evidence；没有采纳价值的候选文献不机械入框架，更不得把 DOI/检索日期并入 SIB 数学身份。

它只承担**项目级长期工作记忆**：当前题意口径、当前 SIB、数据、变量、标准模型类型与正式模型名称、Model Construction Rationale 与 applicability boundary、Model/Solver/Validator 角色、Formula Trace、Algorithm Trace、参数证据、Primary Quality Specification、accepted 后候选深化风险、跨问依赖、Model Challenge、Human Approval 当前状态、写作选择、小节颗粒度与标题规划、命题、Citation Evidence、逐问结果摘要与 claim evidence level/scope、图表映射。v9.3 以后还应保存本题**实际改变模型结构**的高价值 Condition → Consequence / Reduction 事实、当前模型为什么达到最小充分，以及已启用 comparator 的 comparison purpose；不得把通用结构原语清单复制进项目框架。

框架模式与事实维护按 `core/output_contract.yaml#model_paper_framework`：

- `compact`：日常单问迭代，保留共享事实、各问模型/结果、图表证据链和待办；
- `full`：跨聊天交接、整篇 DOCX/LaTeX、终审和提交，在同一份事实上增加论文整体组织、命题规划、跨问综合和同步检查。

读取规则：

1. 继续某一问前读取当前模型、双审结论、用户批准记录、结果摘要和必要依赖；
2. 普通单问迭代不强制加载整份大框架；resolver / reading plan 已给出 targeted read 时只消费当前任务所需片段；
3. 新聊天恢复、跨问综合、整篇写作和终审读取完整 current 框架；
4. 框架过期时按实际模型和结果更新受影响内容，再继续下游工作；
5. 具体数值从真实工作簿读取，交接见 `core/user_execution_contract.yaml#result_handoff`。

写入规则：

- 只保留当前有效口径和项目选择，历史由 Git 保存；
- SIB 保存本问实际数学定义；显式机器验收时通过共享 parser/canonicalizer 建立身份；
- 口径变化时替换受影响内容，不堆“旧方案—新方案”历史；
- Model Reviewer / Devil's Advocate 只保存当前 verdict、required actions 与 residual warnings，不保存长篇历史对话；
- 设计阶段结果摘要为 pending，不填未求解数字；
- Condition → Consequence / Reduction 只保存**本题实际采用且会改变模型、可行域、状态空间或 solver 结构**的高价值项目事实，不保存通用结构检索清单；
- 最小充分性只保存当前主模型、为什么仍然充分以及“继续简化首先损失什么”；若 comparator 未启用，可记录 not_applicable，不机械制造对照路线；
- comparator 只有存在真实 comparison question 时才登记 comparison purpose；baseline / alternative / validator 只有存在真实 artifact 时才进入框架；
- Model Construction Rationale 只保存当前 structure、gap、选择理由、适用条件/边界和下游作用；
- Algorithm Trace 只记录真实求解结构、角色与锚点，不复制求解源码或通用算法定义；
- 优化题保存 objective 现实含义与主决策对象，使摘要和正文无需从聊天记忆重建“优化什么”；
- 小节规划保存真实独立任务、依赖和拆分理由，不保存“每问固定四个小节”之类模板；
- 对 4.8 适用的问题，只保存本题实际采用的判据、事件/缩域/组合/solver 适配/原模型回算语义及证据锚点；
- PQS 只保存本题选择的主数值有效性规格和阈值来源，不复制 `core/numerical_verification_contract.yaml` 的通用规则；
- accepted 后候选深化风险只作导航，不在主求解前生成具体分析结果；
- 通用命题、证明、语言、排版规则不写入框架；
- 交付前核对当前模型、审查与批准记录，并保存完整框架。

模型、双审、批准与论文组织从当前框架恢复；项目状态登记修订、依赖及实际机器验证结果；数值从真实工作簿读取。

## 11. 机理图合同

本节形成逻辑 artifact `mechanism_contracts`。早期只建立合同和占位，不直接生成正式机理图。合同至少说明：

- 需要解释的题目对象、过程、几何/物理关系或决策结构；
- 支撑该图的核心 Formula / Constraint / Proposition anchor；
- 图中必须出现的变量、状态、方向、边界或事件；
- 明确不应进入图中的次要变量、装饰信息或未批准机制；
- 评委需要从图中确认什么，以及无图时哪一段机制最难恢复。

S/A 级机理图必须绑定核心公式、约束、命题或已批准的结构关系。若 4.8 的 line/ray/segment、活动边界、临界状态、量词作用域、多资源协同、移动边界或参考系仅靠文字难以恢复，应优先把该关系纳入 `mechanism_contracts`，而不是另画与题目无关的通用流程图。

Figure Evidence 选择、draw.io 生成/验证及正式图形审查见 `modules/04_figure_evidence.md`。

## 阶段门槛

进入项目级预处理或主求解前分两层闭合：

1. **设计完整性**：Problem Contract 已冻结；Condition → Consequence 已形成，可利用的 exact / proven_sufficient reduction 已优先处理，heuristic 保留证据边界；当前主模型已说明为什么达到最小充分以及继续简化首先会损失什么；Comparator Envelope 若启用，已有真实 comparison question。§2–§5 的数据口径、三轴分类、变量/目标/约束、论文身份与建模理由、`preprocessing_decision`、语义闭环、Formula/Algorithm Trace、数值参数计划、Primary Quality Specification 和 Complexity Sanity 均闭合；当前 semantic revision、命题与 Citation Evidence 计划已登记；solver 选择发生在结构化简和主模型闭合之后。§4.8 的适用项进入现有闭环，不适用项明确 `not_applicable`；
2. **审批完整性**：按 `core/model_approval_contract.yaml#human_approval` 核对当前模型的双审结论与用户批准，保存对应记录。

设计完成后向用户提交 Model Approval Brief 和当前框架，等待明确批准；批准后形成 current `locked_model_spec`。若 `preprocessing_decision=project_level`，进入 Module 03P；否则进入主求解。

最终 current 设计链至少形成 `route_comparison`、`selected_models`、`proposed_model_spec`、`model_challenge`、`human_model_approval`、`locked_model_spec`、`preprocessing_decision`、`semantic_closure`、`formula_reasoning_chain`、`complexity_sanity_check`、`proposition_plan`、`citation_evidence_plan`、含 PQS 与 downstream risk hints 的 `validation_plan`、适用时的 `mechanism_contracts`，并按 §10 保存 current framework；未闭环不得以代码试错代替建模。
