# Module 03A：主求解代码交付

按项目根 `execution.solver_backend` 和 `core/output_contract.yaml#per_question.solver_scripts`，在 `问题X求解/` 生成本问主求解入口。助手生成并静态检查代码，用户运行题目数值代码。

交付前读取当前 `模型论文框架.md` 的“当前有效口径”、本问“当前模型口径/求解与验证方案/模型挑战与人工锁模”及前问依赖，恢复模型和输入；具体数据按 `core/user_execution_contract.yaml#result_handoff` 核对。按 `core/model_approval_contract.yaml#human_approval` 接续对应模型版本的双审与用户批准；尚未批准时回到 Module 02，停在 `awaiting_model_approval`。

恢复项目唯一求解后端，按 resolver 映射读取该语言模板。后端缺失、冲突或仍为 `auto` 时先解决选择问题，再交付。读取执行合同 `code_delivery` 原文，按当前适用协议绑定配置、回执、入口 SHA 和源码 bundle；工程检查按 `core/code_quality_contract.yaml` 执行，并报告 MATLAB 原生分析的实际覆盖。

## 数据事实源分流

读取 `core/global_preprocessing_contract.yaml` 的 `source_policy`、`question_local`、`paper_evidence_contract` 和 `downstream_contract` 原文，按 `preprocessing_decision` 确定输入：

| 判定 | 本问数据入口与动作 |
|---|---|
| `not_needed` | 读取原始附件，保留原始数据 |
| `question_local` | 读取原始附件，执行本问数学层已定义的局部变换 |
| `project_level` | 读取已验收的 `数据预处理/数据预处理结果.xlsx`，复用公共处理口径 |

各入口检查字段、维度、单位、NaN/Inf、主键和索引。局部实质变换保存方法、参数、验证依据和绘图底层数据。

`project_level` 先经 Module 03P 静态检查、用户 `full_fidelity` 运行和工作簿验收；`预处理质量门` 通过后交付依赖它的主求解代码。其他两态无需建立 `数据预处理/` 或统一工作簿。统一工作簿替代 `state.preprocessing.covered_raw_sources` 中的源；未覆盖的独立辅助附件按执行合同 `code_delivery.auxiliary_inputs` 登记和读取。

## 必答结果闭环

按框架需求编号连接必答量、数学定义、计算返回值和实际输出。逐站峰值、全部峰值时刻与全网总量分别计算、返回和保存；证明题连接推导与论文位置；需要新增场景计算的要求进入 03B 方法表。

逐项检查“计算 → 返回 → 组表 → 写出”。完整 Python 管线用 `answer_sheets=("站点峰值", ...)` 声明答案表；直接使用 IO 包时先调用 `validate_answer_tables(tables, answer_sheets)`，再调用 `write_workbook`；自包含入口和 MATLAB `sheets` 列表列入实际答案。表名、字段、对象键和单位对应框架预期输出。

返回后按题面独立确定的对象集合核对实际工作簿，检查字段、数值、时刻和全部并列解；未触发事件记录状态与原因。提交模板按实际行键、列名和显示精度填写。已有完整轨迹而缺汇总时补导出；缺必要状态时重跑受影响计算。实际证据位置回填框架结果摘要。

## Primary Evidence Capture：保存本次主计算的证据

生成入口前，结合 locked model、三轴分类、Formula/Algorithm Trace 和题面要求，列出本次计算自然产生、用于解释、绘图、验证或复现的证据：

- 决策、状态、控制量、目标分项，以及逐对象、逐时刻、区域、节点、边和网格明细；
- 路径、流量、覆盖、资源占用、作业起止、调度状态及约束值、违反量、裕量、active/binding 状态和最坏位置；
- 当前算法的候选可行解、Pareto candidate、最优解演化、objective/gap/residual/feasibility 和收敛 trace；
- 逐样本真实值、预测值/标签、概率、残差、合法区间、样本分组和时空键；
- 机理或几何轨迹、位置、距离、角度、临界事件、边界状态，以及丢失后需昂贵重算的有用中间量。

按 `core/workbook_schema.yaml` 复用适用表，不设固定表数：

| 证据 | 既有工作表示例 |
|---|---|
| 通用明细与动态状态 | `明细结果`、`状态明细`、`逐时刻结果`、`仿真明细` |
| 网络与流 | `节点结果`、`边结果`、`路径或流结果` |
| 预测与误差 | `预测明细`、`预测或分类结果`、`误差指标` |
| 决策与候选方案 | `决策变量明细`、`方案对比`、`Pareto结果` |
| 约束与机制 | `约束违反检查`、`均衡残差`、`守恒残差` |
| 数值过程与停止 | `收敛诊断`、`离散精度`、`执行停止证据` |

需要独立答案表时，在主输出中声明表名和字段。保存有解释、验证或复现价值的实际记录，略去纯调试噪声。

### 03A / 03B 硬边界

判断依据是：**是否需要改变当前主计算的输入、参数、现实场景、seed、初值、算法、模型结构或验证窗口，再执行一次计算？**

- 本次已产生的状态属于 `current-run capture`，在 03A 保存。
- 改变条件来检验结论属于 `alternative-world analysis`，在 03B 执行，与耗时长短无关。

主算法定义内必需的多起点或多随机种子仍属于一次主求解。它们不直接证明跨起点、跨算法的结论稳定性。03A 可保存不改变主结果语义的 warm-start、候选池或固定中间矩阵，供后续分析使用。

Evidence Capture 增加结果保留粒度，不改变 Primary Quality Specification，也不因绘图需求增加主质量门的 blocking 条件。

## 主求解质量检查：核对当前计算是否可接受

读取 `core/numerical_verification_contract.yaml` 原文，执行 Module 02 已登记的 Primary Quality Specification（PQS）。检查当前 locked model 和数值方法下的内在有效性：适用的约束、等式/均衡/守恒残差、离散精度、收敛、bound/gap/termination，以及主预测所需的外样本、泄漏、校准、可识别性和最低不确定性精度。

**不得把参数敏感性、压力场景、替代算法/结构、多 seed/初值稳健性、阈值扩展搜索、异质性、误差分解或广义外样本稳定性写入主求解质量门。** 这些检验在主工作簿核对后进入 03B。

| 当前主计算质量（03A） | 改变条件检验结论（03B） |
|---|---|
| 当前答案所需的步长、网格和分辨率 | 物理或模型参数变化 |
| 当前 Monte Carlo 估计的样本精度 | 多 seed 下策略或排名稳定性 |
| 当前求解器的 stop status、bound、gap | MILP 与 ALNS/GA/greedy 等算法比较 |
| 主预测必需的一次合法 OOS 验证 | 跨窗口、年份、地区或迁移场景稳定性 |

新主求解保留 v7.14 严格轨迹：`主结果质量门` 用 `Verification ID / 判定关系 / 阈值或容差 / 实际值 / 证据工作表 / 阈值来源` 关联底层证据；`离散精度`、`收敛诊断` 用 `用于主判定` 标记决定验收的行。普通路径的 `primary_quality_protocol_version=1.0.0`；启用已批准 PQS 绑定时，按执行合同 `approved_primary_quality` 使用 `1.1.0` 和对应回执身份。

返回后按 `result_handoff` 独立核对判据和实际证据。v7.13 历史工作簿保持只读兼容；旧项目重新进入主求解时生成当前严格轨迹。

## 执行顺序

1. 在 Module 02 完成题意、模型路线/输入需求比较和 `preprocessing_decision`，闭合数学语义、PQS 与复杂度复审。
2. 完成 Independent Model Challenge 和 Human Model Approval，保存对应模型、revision 与用户批准。
3. 按 `preprocessing_decision` 分流，准备当前数据，生成所选主求解入口及 Evidence Capture 输出。
4. 助手静态检查执行配置与代码工程质量，交付用户本地 `full_fidelity` 运行。
5. 用户返回 `问题X求解结果.xlsx`，按 `result_handoff` 核对答案、运行配置与数值证据。
6. 核对后冻结所选主求解入口及声明的源码依赖，进入 Analysis Necessity Gate；`required` 时建立 `result_analysis_plan` 并进入 03B，`not_required` 时记录理由。

入口包含数据读取与检查、模型与求解器、适用 PQS 和停止证据、实际状态明细、结果整理、中文工作簿输出及主函数。新脚本使用一个静态可读的 `RUN_CONFIG`；任务配置、继承的完整计算政策、实际运行事实和历史配置兼容按已读取的 `code_delivery` 执行。默认不另建 YAML、运行说明或校验报告。

实现变量、函数、目标项、约束、阈值、预处理和输出须回溯到当前数学层。若需改变核心变量、目标/约束、预处理判定、公共处理或算法语义，先递增 `semantic_revision`、更新 `semantic_change_categories`，将旧双审、批准和 `locked_model_spec` 标为 stale，按原因回退 03P/02，重新审查并取得对应批准。后续分析使用独立入口；主模型需改时显式回退并传播 stale，再验收新主结果。

### 可选 A2 一致性绑定

本问本阶段显式启用 A2 时，按 `core/model_code_conformance_contract.yaml#activation.integration` 完成交付、回执与同步中的一致性绑定。
