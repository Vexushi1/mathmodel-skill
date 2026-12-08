# 模型论文框架

> 本文件只保留**当前有效项目事实、选择、状态与证据位置**。历史由 Git 保存。
> 写每问前取本表的有效模型、批准及证据位置，按[确认本轮写作输入](../../modules/05_writing/paper_writing_protocol.md#确认本轮写作输入)核对。LaTeX 装配见 `modules/05_writing/latex.md`。
> 具体数值从实际标准工作簿按 `core/user_execution_contract.yaml#result_handoff` 核对；机器身份与校验状态记录在 `state/project_state.yaml`。

- 项目：`__PROJECT__`
- 竞赛与题号：`__COMPETITION_AND_PROBLEM__`
- 框架版本：`v0.8-project-memory`
- 框架模式: full
- 当前阶段：`审题 / 模型设计 / 求解 / 验证 / 绘图 / 写作 / 终审`
- 最近同步：`__LAST_SYNC_SCOPE__`
- 最近同步时间：`__ISO_DATETIME__`
- 当前状态：`current / stale`

## 当前有效口径

### 全项目数值实现

- 项目求解后端：
- 项目后端选择理由：

### 题目对象与核心关系

- 研究对象：
- 核心问题：
- 显式约束：
- 隐含约束：
- 禁止假设：
- 统一单位与精度：
- 核心答案是否属于高精度评分项：`yes / no / unknown`
- 若 yes，题目/评委/竞赛要求的小数位或有效位数：

### 全局数据协议

| 数据源 | 文件/工作表 | 字段与单位 | 时间/空间粒度 | 关联键 | 数据角色 | 当前处理口径 |
|---|---|---|---|---|---|---|
|  |  |  |  |  | 输入/标定/验证/边界/结果观测 |  |

### 全局符号、参数与共享假设

| 符号/参数 | 类型 | 含义 | 单位 | 当前值/范围 | 来源与有效边界 |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

### Terminology Registry

> 只登记本项目真正会反复使用、容易混淆或与符号强绑定的技术术语。

| Term ID | 标准术语 | 定义 | 量纲/单位 | 允许简称 | 不建议别名 | 易混术语 | 对应符号 | 适用范围 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| T1 |  |  |  |  |  |  |  |  | current / stale |

### Numeric Profile

> 题目明确要求的数值精度按题目或已核验官方格式；未明确要求时，论文数值默认保留小数点后两位（摘要、正文与表格口径一致）。这里仅登记展示精度，不改变 accepted 原始数值和计算精度；特殊精度在 Numeric Profile 中注明题面或官方依据。

| Metric ID | 标准指标 | 符号 | 单位 | 展示形式 | 摘要精度 | 正文精度 | 表格精度 | 提交/决策精度 | 评分精度依据 |
|---|---|---|---|---|---|---|---|---|---|
| N1 |  |  |  | decimal / percent / scientific / interval |  |  |  |  | prompt / official / reviewer / model_resolution |

- 单位间距约定：
- 百分比与百分点口径：
- 科学计数法约定：
- 均值 ± 标准差格式：
- 置信区间格式：
- 坐标/时间/优化变量的题面特殊精度要求：

### 各问依赖关系

| 小问 | 直接目标 | 隐含目标 | 依赖前问 | 依赖类型 | 继承/新增结构与困难 | 原 solver 是否仍适用及理由 | 输出交付 | 当前状态 |
|---|---|---|---|---|---|---|---|---|
| Q1 |  |  |  | data / parameter / model / result / independent |  | not_applicable / remains_sufficient / becomes_insufficient |  |  |

### 共享基础与跨问增量

- 共享基础状态：`不需要 / 首次使用处定义 / 独立章节`
- 涉及小问：
- 真正共享的对象/状态/方程/概率或网络结构：
- 最终章节名与位置（若单列）：

各问的继承与变化记入“各问依赖关系”。下列公式、算法、参数和引用表只填共享事实；单问新增或改变的条目填在本问，同一事实用已有 ID 或参数符号关联。两种框架模式均保留这些事实，维护约定见 `core/output_contract.yaml#model_paper_framework`。

### 核心公式 Trace

> 角色和来源—推导—去向按 `core/writing_reasoning_contract.yaml#formula_reasoning_chain` 填写；对应小问列写实际使用范围，如 `Q1/Q2`。

| Formula ID | 对应小问 | Role | Source | Depends on | Derivation | Destination | 代码/证据锚点 | 状态 |
|---|---|---|---|---|---|---|---|---|
|  |  | final_model_relation / key_bridge_relation / supporting_derivation |  |  |  |  |  | closed / gap / stale |

### Algorithm Trace

> 仅为 `stepwise/pseudocode` 登记真实算法。角色填写实际的 `solver / validator / baseline / alternative`。实际步骤、Formula / Proposition / Constraint 锚点、输出和终止条件记在同一行；涉及事件定位、弃置域检查或原模型回算时写清对应步骤。
> 共享定义的小问格列出实际使用的 Qn，各问分别关联该 ID 并填写本问代码。旧单问十二列及“Python 锚点”表头继续可读。

| Algorithm ID | 小问 | 角色 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | 代码锚点 | 呈现模式 | 状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  | stepwise / pseudocode | current / stale |

### 数值参数依据

| 参数 | 对应小问 | 数学/数值作用 | 候选范围/来源 | 证据指标 | 选择规则 | 最终取值 | 对主结论影响（若相关） |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  | pending | pending / not_applicable |

### Citation Evidence

> 只登记需要外部来源的核心 claim；本文自己的推导和工作簿结果不靠外部引用替代证据。

| Claim ID | 主张/来源对象 | 类型 | Citation Key | 正文位置 | 状态 |
|---|---|---|---|---|---|
|  |  | method / theorem / parameter / data / domain_fact / prior_comparison |  |  | pending / current / stale / not_required |

### 逐问写作能力预检

> 只记录本项目每一问在正式写正文前的能力裁决与激活结果。`missing` 不得静默解释为 `not_applicable/not_needed`；若上游事实变化，应将受影响预检状态标为 `stale` 并重新裁决。

| 小问 | Formula Roles | Core Model Summary | Proposition / Proof | Algorithm Presentation | 需加载的条件资源 | Full Reasoning | Preflight Status |
|---|---|---|---|---|---|---|---|
|  |  | required / inline / not_applicable / missing | not_assessed / candidate / planned / current / stale / removed / missing | not_needed / stepwise / pseudocode / missing |  | yes / no / adjudicate | current / needs_adjudication / review_required / stale / not_applicable |

## 论文整体框架

### 论文题目候选

1. 
2. 

- 选定题目：

#### Title Claim Gate

| Claim ID | 标题核心主张 | 类型 | 对应小问 | 正文锚点 | 结果证据 | 摘要位置 | 关键词链接 | 状态 |
|---|---|---|---|---|---|---|---|---|
| TC1 |  | research_object / main_method / core_mechanism / core_contribution |  |  |  |  |  | pending / current / stale |

### 摘要组织

- 总述：研究背景、具体问题、主要模型：
- 每问摘要信息闭合：

| 小问 | 任务/对象 | 标准模型类型/正式模型 | 目标或决定性条件/核心约束 | 主 solver / solution structure | validator/真实检验证据及边界 | 决定性数值/区间 | 直接判断 | Claim Evidence Level |
|---|---|---|---|---|---|---|---|---|
| Q1 |  |  |  |  | not_applicable /  |  |  | PROVEN / VERIFIED_NUMERIC / COMPARATIVE / OBSERVED / HEURISTIC |

- 综合检验：
- 每问摘要保留的决定性数值/区间/阈值：
- 优化类小问的摘要是否明确“优化什么”：
- 模型名称是否能识别标准数学类型：
- Model / Solver / Validator 是否未混写：
- 摘要核心答案是否按 Numeric Profile 保留评分所需精度：
- 摘要 claim strength 是否与证据等级一致：
- 标题核心主张是否在摘要中得到真实反映：
- 关键词是否与选定标题及正文主模型一致：

### 当前写作选择

> 这里只记录**本项目的实际选择**，不抄写通用规则。

1. 正文总体结构：
2. 共享基础与跨问递进：
3. 假设、数据说明与预处理位置：
4. 公式推导重点与普通代数压缩范围：
5. 各问 Model Construction Rationale / applicability 的实际落点：
6. 各问核心模型收束状态：`required / inline / not_applicable`：
7. 各问算法流程呈现状态：`not_needed / stepwise / pseudocode`：
8. 各问 Model / Solver / Validator 角色、关键 solver preconditions 与首次算法说明位置：
9. 各问题章节二级/三级小节规划：
10. 求解、结果、局部验证和深化证据布局：
11. 命题/证明、Citation Evidence、Terminology 与 Numeric Profile 的使用位置：
12. 特殊结构例外（独立结论、对象图、问题关系图等）及依据：
13. CUMCM HSK 版式调整 Template Override（无则写 `none`）：`template_id / instruction_source / override_scope / affected_files / reason / official_compliance_impact / status`：
14. 各问 Writing Capability Preflight 的最近裁决与待补状态：

### 命题与证明规划

- 当前计划命题数：0
- 全文正文正式命题上限：4（不设超额豁免；旧预算说明仅供历史读取）
- 当前命题状态：`not_assessed / planned / current / stale`

| 命题ID | 对应小问 | 名称与类型 | 前提/定义域 | 核心结论 | 证明等级 | 下游模型/计算作用 | 失效边界 | 状态 |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  | A / B / C |  |  | candidate / current / stale / removed |

### 正文章节与交付映射

| 题目要求 | 论文位置 | 核心模型/公式 | Algorithm | 命题 | 求解代码 | 工作簿/工作表 | MATLAB 图表 | Citation | 本问答案 |
|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |

### Paper Fragment Dependency Map

> 用于局部 stale 传播。`paper_framework.sync_status=current` 只表示本框架已同步记录当前状态，不代表下面所有 fragment 都 current。进入模块化 LaTeX 写作后，可为 fragment 记录对应物理源码文件；旧单文件项目或尚未进入 LaTeX 阶段时允许留空。

| Fragment ID | 类型 | 范围 | 依赖对象 | 正文/摘要锚点 | LaTeX 源码文件（可选） | 状态 |
|---|---|---|---|---|---|---|
| paper.abstract.q1 | abstract_claim | Q1 | Q1.result_summary |  | `final_latex/frontmatter/abstract.tex` | current / stale / not_applicable |

### Chapter Handoff Map

> 可选的 **writing-only** 项目记忆：只在真实跨文件依赖、未闭合语义冲突或需要跨阶段恢复数学/证据承接时登记 actual active physical-file seam。普通叙事、摘要→问题重述和结构尾部直接在 draft/final review 检查，不必逐边登记；**没有需要追踪的 seam 时允许空表**。不复制通用规则，不取代 Paper Fragment Dependency Map，**不属于模型语义哈希区**。旧项目原有行可继续读取，下次模块化 LaTeX 写作仅按真实需要增量维护；单文件论文可记为 `not_applicable`。

| Seam ID | Profile | Source File | Target File | Source Closure | Carry Forward | Open Gap / Entry Reason | Consistency Anchors | Bridge Need | Status |
|---|---|---|---|---|---|---|---|---|---|

- 顺序来源：当前 Template Manifest 的 `paper_skeleton.ordered_slots + activation`。
- 仅在确需持续追踪时登记 actual active adjacency；空表不是跳过全文邻接审查的理由，未闭合真实依赖仍须修复。inactive conditional file 不得出现在 current map。
- `cross_question_increment` 只在真实 dependency 存在时使用；独立小问使用普通 `narrative` 或记录无继承。
- 纯 handoff wording、桥接句、术语统一、重复删除和 seam status 更新不递增 `semantic_revision`，不使 `locked_model_spec` stale，也不触发 Model Approval 或 03A 重算。
- 上游模型、结果或依赖真实变化时，只将引用相关锚点的 seam 与 paper fragment 标为 stale，不机械使全文 stale。

## 各问模型与结果

> 每个小问复制一份以下结构。`#### 当前模型口径` 到 `#### 结果摘要` 之间属于语义哈希区；题意、变量、参数、假设、目标、约束、预处理、算法语义或依赖变化时递增 `semantic_revision`。
> 本问公式、算法、数值参数和引用表只填新增或改变的条目，继承共享条目时引用已有 ID 或参数符号。SIB 仍保存本问完整数学定义；旧项目沿原语义区读取，不批量套换本模板。

### Q1：__QUESTION_NAME__

- 主/次题型：
- capability：
- 标准模型类型：
- 正式模型名称（可含题目专属机制）：
- 当前状态：`audited / designed / solved / analyzed / validated / written / completed`
- 结果摘要状态：`pending / current / stale`
- Problem Contract：`pending / frozen / stale`
- 语义闭环：`pending / passed / stale`
- 公式推理链：`pending / passed / stale`
- Model Construction Rationale：`not_applicable / pending / passed / stale`
- 复杂度复审：`pending / passed / review_required`
- Model Challenge：`pending / passed / revision_required / stale`
- Human Model Approval：`pending / approved / revision_required / stale`
- Approved semantic revision：
- Semantic identity schema version：`pending / 1.0.0`
- Semantic identity status：`pending / current / stale`
- Approved semantic identity hash：
- Legacy approved semantic hash（只读兼容）：
- semantic revision：`1`
- semantic change categories：`initial_design / problem_definition / data_scope / variable / parameter / assumption / objective / constraint / preprocessing / algorithm / dependency`
- 核心模型收束：`required / inline / not_applicable`
- 算法流程呈现：`not_needed / stepwise / pseudocode`
- Writing Capability Preflight：`pending / current / needs_adjudication / review_required / stale / not_applicable`
- 主要 Model / Solver / Validator 角色：
- 优化目标摘要闭合：`not_applicable / pending / passed`
- 问题章节二级/三级小节计划：
- 小节颗粒度：`pending / compact / justified_expanded / review_required`
- 关联 Algorithm ID：
- 关联命题：
- 关联 Citation Claim：
- 关联术语 Term ID：
- 关联 Numeric Metric ID：
- 关联 Paper Fragment：

#### 当前模型口径

<!-- SIB SLOT（Semantic Identity Block）：填写当前模型的完整结构化定义。显式机器验收时用 scripts/semantic_identity.py 校验；普通接续按模型批准合同读取当前模型与批准记录。 -->

**题意口径（Problem Contract）**

| 项目 | 当前冻结口径 | 来源/推导依据 |
|---|---|---|
| 研究对象 |  |  |
| 输入与给定条件 |  |  |
| 待求输出 |  |  |
| 显式约束 |  |  |
| 隐含约束 |  |  |
| 不允许的简化 |  |  |

**Condition → Consequence / Reduction Summary**

> 只登记本问实际采用、且会改变模型结构、变量/状态空间、可行域、计算域或 solver 结构的高价值条件—后果关系；不复制通用结构检索清单。

| ID | 题面条件 / 定义 / 数据事实 | 数学后果 | Reduction Provenance | 下游作用 |
|---|---|---|---|---|
| R1 |  |  | exact / proven_sufficient / heuristic / not_applicable |  |

**Minimal Sufficiency**

- 当前最小充分主模型：
- 为什么已经充分：
- 若继续简化首先损失的必要信息：
- 未进入主模型的机制/自由度及理由：

**Comparator Envelope（按需）**

- 状态：`not_applicable / active`
- comparator 数量：`0..N`

| Comparator | role | comparison question | 相对主模型的额外/删减结构 | evidence target | 当前状态 |
|---|---|---|---|---|---|
|  | simple_baseline / high_fidelity / advanced_method / ablation / alternative_structure / bound / independent_solver / stress_model |  |  |  | proposed / planned / evidenced / rejected / not_applicable |

**数据与局部处理**

- 输入数据：
- 使用字段/单位/粒度：
- `preprocessing_decision` 对本问的作用：
- 本问专属变换及参数（如有）：

**变量、假设与模型**

| 符号 | 类型 | 含义 | 单位/范围 | 实现变量 |
|---|---|---|---|---|
|  |  |  |  |  |

- 标准模型类型：
- 题目专属模型名称：
- Model（数学上求什么）：
- 本问共享假设继承：
- 本问局部假设：
- 主要决策变量/决策对象（优化题）：
- 当前目标/评价指标：
- 目标函数现实含义（优化题）：
- 当前约束与边界：

**Model Construction Rationale（非平凡选择按需；简单直接计算可 not_applicable）**

- Current structure：当前已经掌握的对象、关系或条件：
- Modeling gap：当前仍不能判断/表达/优化什么：
- Chosen structure：为闭合 gap 引入的模型、判据、状态关系或近似：
- Why this structure：为什么它能闭合当前 gap：
- Applicability conditions：当前结构成立的题意、机制、数据、数学性质、尺度/维度或近似条件：
- Limitations / failure boundary：在哪些条件变化下需要重建或降级 claim：
- Downstream role：进入哪个公式、目标、约束、solver、结果或验证：
- Reduction provenance（若有）：`exact / proven_sufficient / heuristic / not_applicable`
- Reduction proof/evidence anchor 与弃置域风险（若适用）：

$$
\text{在此写入当前有效模型。}
$$

| Formula ID | Role | Source | Depends on | Derivation | Destination | 状态 |
|---|---|---|---|---|---|---|
|  | final_model_relation / key_bridge_relation / supporting_derivation |  |  |  |  | closed / gap / stale |

**题面—数学—代码—输出闭环**

按Skill 中 `modules/02_model_design.md` 的「把必答项落实到计算和证据」逐行填写，引用 SIB 中对应数学量的稳定 ID。

| 题面对象/要求（需求编号） | 数学变量、关系、目标或约束 | 实现变量/函数与返回值 | 预期工作簿输出/验证位置 | 状态 |
|---|---|---|---|---|
| Q1-REQ-01： |  |  |  | closed / gap |

**结构化简与复杂度复审**

- 未使用条件/字段及理由：
- 可证明等价、降维、候选域或分解：
- 高级算法前利用的结构：
- 极端/边界/小规模复核：
- 复审结论：`passed / review_required`

**机理/几何结构有效性（按需；不适用时写 not_applicable）**

- 适用状态：`not_applicable / applicable`
- Physical event / 成功失败事件：
- Object domain 与 active / visible subset：
- Reference frame：
- 精确数学判据与 Formula ID：
- 量词顺序：
- 几何对象语义：`line / ray / segment / boundary / surface / volume / custom`
- 判据状态：`exact / approximate`；若 approximate，近似来源与误差边界：
- 等价实现交叉检查（若有）：主判据 / 独立判据 / 证据锚点：
- Event function / indicator（若有）：
- Event topology：`single_interval / multi_interval / unknown_before_localization / not_applicable`
- 临界事件 bracket / 局部结构 / 左右更新 / 容差（若有）：
- Reduction provenance：`exact / proven_sufficient / heuristic / not_applicable`
- 缩域/活动边界依据与 Proposition / Formula anchor：
- heuristic 弃置域与反例检查 protocol（若有）：
- Multi-resource composition：`sum / union / intersection / max / min / forall-exists / custom / not_applicable`
- 重叠、互补、同步、共享约束与量词说明：
- Solver applicability：解析结构结论 / 关键风险：
- 条件式 solver probe（若需要）：`protocol → criterion → solver branch → fallback`：
- Surrogate / decomposition：`not_applicable / applicable`
- surrogate/subproblem objective 与 original objective 的区别：
- full decision 恢复与 original-model reevaluation 要求：
- 当前结构有效性证据锚点：

**模型挑战与人工锁模**

- Model Reviewer verdict 与 required actions：
- Devil's Advocate verdict、核心反例/风险与 required actions：
- Residual warnings：
- 批准小问与 semantic revision：
- 用户批准原话与来源：
- Model Approval Brief：研究对象、selected model、标准模型类型、核心变量、objective、关键约束、必答量及关键计算条件、Model Construction Rationale、applicability boundary、preprocessing_decision、结构化简与 provenance、solver/validator 角色、solver preconditions、algorithm presentation、关键数值参数证据、被否决路线理由、下一阶段实现范围；若机理/几何结构有效性适用，摘要暴露真正改变求解语义的判据、事件边界、缩域 evidence level、组合算子、条件式 solver 分支和 original-model 回算要求。
- 当前模型状态：`proposed_model_spec / locked_model_spec / stale`

**数值参数证据**

| 参数 | 数学/数值作用 | 候选范围/来源 | 证据指标 | 选择规则 | 最终值 | 主结论影响（若相关） |
|---|---|---|---|---|---|---|
|  |  |  |  |  | pending | pending / not_applicable |

**求解与验证方案**

- Solver（主求解算法/分解求解结构）：
- Solver 首次使用的本题适配理由：
- Solver preconditions：`required property → current evidence → local/global scope → invocation`：
- Solver applicability 的解析/条件式 probe 依据（若适用）：
- Validator / baseline / alternative：
- 各验证算法的角色与 evidence anchor：
- 代码实现锚点：
- 初始化/随机种子与容差（引用参数登记；无 Trace 时补充终止条件）：
- 03A 当前主计算必须闭合的检验：启用批准绑定时，将机读条目写入本问当前模型口径的 SIB `extensions.primary_quality_specification`，按 `core/numerical_verification_contract.yaml#primary_quality_specification` 在 Model Approval Brief 展示。说明性文字可保留在这里。
- 03B accepted 后才执行的候选深化风险：
- 多方法数值一致性指标：
- 多方法结构一致性指标：

**本问 Algorithm Trace（按需）**

当前关联算法的代码写入上方“代码实现锚点”；同问其他算法在各自 Trace 行填写，旧单问行内锚点继续可读。共享算法引用已有 ID，不重复填表；`not_needed` 的直接计算写在 Solver 简述中。

| Algorithm ID | 小问 | 角色 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | 代码锚点 | 呈现模式 | 状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  | stepwise / pseudocode | current / stale |

**本问问题章节导航计划**

| Heading | Role | Independent task | Depends on | Reason to separate | Formula / Evidence anchor | Downstream use |
|---|---|---|---|---|---|---|
|  | model / solve / result / validation |  |  |  |  |  |

- 按[按当前模板安排章节](../../modules/05_writing/paper_writing_protocol.md#按当前模板安排章节)记录本问实际标题。

**本问理论与引用证据**

- 命题及下游作用：
- 外部参数/定理如何映射到本问：

| Claim ID | 主张/来源对象 | 类型 | Citation Key | 正文位置 | 状态 |
|---|---|---|---|---|---|
|  |  | method / theorem / parameter / data / domain_fact / prior_comparison |  |  | pending / current / stale / not_required |

#### 结果摘要

**模型与算法**

- 当前有效标准模型类型：
- 当前有效模型/关键结构：
- Model Construction Rationale 与适用边界的一句项目事实摘要（若适用）：
- 主 Solver / 求解方式：
- Solver preconditions / 适配范围摘要：
- Validator / baseline / alternative：
- 算法流程在正文的呈现方式与 Algorithm ID：

**核心结果**

- 目标值/误差/概率/预测结果：
- 关键决策变量或主要分类结果：
- 关键区间、拐点、排序或推荐方案：
- 单位与数值精度：
- 核心答案评分精度：`not_applicable / prompt_defined / official_defined / reviewer_defined / project_high_precision`
- 摘要与正文直接答案应保留的小数位：
- Headline Claim Evidence Level：`PROVEN / VERIFIED_NUMERIC / COMPARATIVE / OBSERVED / HEURISTIC`
- Headline Claim Scope：

**深化证据处置**

| Evidence ID | 方法/来源 | 目标主张 | Disposition | 关键结论 | 后续动作 | 正文/图表锚点 |
|---|---|---|---|---|---|---|
| E1 |  |  | support / modify / reject |  |  |  |

**验证与边界**

- 最大约束违反量/残差/误差：
- 最优性间隙或理论界：
- 多算法/多初值数值一致性：
- 结构结论一致性：
- 数值参数稳定性：
- 敏感区间/失效阈值：
- heuristic 缩域/事件定位/原模型回算的实际验证范围（若适用）：
- “未发现更优”等数值结论的实际搜索/验证范围：

**可入文答案表述**

用两至四句记录可直接进入摘要和本问结果末段的当前答案，包含决定性数值、判断和必要边界。论文数值有题面精度要求时按要求展示，未明确要求时默认两位小数；accepted 原始数据保持不变。措辞必须与 Headline Claim Evidence Level 和实际 Scope 一致，不把启发式/有限验证结果升级成严格证明或全局最优。

**证据位置**

深化分析工作簿仅在 Analysis Necessity Gate=`required` 且 03B 已验收时登记为可用来源；Gate=`not_required` 不要求该文件存在，也不代表已验证稳定性。

按需求编号登记实际答案位置、记录键与单位。

| 证据类型/需求编号 | 文件 | 工作表/函数/命题/图号/citation key | 关键字段、记录键、指标与单位 |
|---|---|---|---|
| 主求解代码 |  |  |  |
| 求解工作簿 / Q1-REQ-01 |  |  |  |
| 深化分析工作簿 |  |  |  |
| Algorithm |  |  |  |
| 命题 |  |  |  |
| MATLAB 图 |  |  |  |
| Citation |  |  |  |

#### 03B比较计划与证据

选用 `model_comparison / algorithm_comparison` 时，在本节记录比较范围、双审与批准，规则见 Module 03B。显式机器验收使用独立 `HSK_ANALYSIS_COMPARISON_BEGIN/END Qn` marker；比较记录留在主语义区之后。

- 当前范围引用／审查与批准：
- 共同评价与保持／改变条件：
- 规范中的模型／算法 ID 及真实实现位置：
- 当前冻结计划引用：`analysis_comparison.checks`；这里只保留人可读投影，不建立第二份可编辑机器清单。

| 检验ID | 类型 | required / exploratory及依据 | 比较问题／目标主张 | 对象／共同评价／判据引用 | 真实工作簿选择器 | Evidence ID／处置／后续动作 |
|---|---|---|---|---|---|---|
|  | model_comparison / algorithm_comparison |  |  |  |  |  |

同模型声明应引用已审查的数学投影与算法定义；不同模型对照应说明实质结构差异与共享缺陷。未运行、技术失败和有效负结果分别记录，不能从表名或一致数值推断已验证。

#### 论文与图表映射

本表只记录同一 Figure ID 在本问的用途和论文位置；正式图注、来源、绘图程序、导出文件与正文引用统一填入下方“图表证据链”。绘图程序按实际后端登记，例如 `问题一求解/q1_plot.m`。

“论文位置”在预登记期记录对应小问／共享范围和预期论证功能，具体小节未定时说明原因，例如“问题一／求解精度依据；具体小节写作时确定”；写作时落实当前实际章节／小节标题路径。“正文引用位置”在正文未写时留空，实际入文后才记录真实引用锚点。具体处置见[让图表参与论证](../../modules/05_writing/paper_writing_protocol.md#让图表参与论证)。。

| Figure ID | 本问用途 | 论文位置 |
|---|---|---|
|  |  |  |

## 综合检验与跨问判断

### 多方法一致性

- 数值一致性：
- 结构结论一致性：
- 若冲突，当前处理：

### 敏感性与鲁棒性总览

- 

### 深化证据处置总览

| Evidence ID | 小问 | 目标主张 | Disposition | required_action | 下游 stale/更新范围 | 当前状态 |
|---|---|---|---|---|---|---|
|  |  |  | support / modify / reject |  |  | current / stale / resolved |

### 公式、模型角色、算法、参数、引用、术语与数字复核

按下方“同步检查”逐项复核。发现的问题写入“待办与缺口”，对应事实在原登记处更新。

### 标题—摘要—关键词一致性

- Title Claim 是否全部 current，标题主方法是否在至少一个核心问题中实际使用并有结果证据：
- 摘要是否真实反映标题主张：
- 关键词是否与选定标题和正文实际主模型一致：

### 命题与理论边界复核

- 当前命题数量：
- 全文正文正式命题是否不超过 4 个，调整组织后必要证明是否完整：
- 命题条件是否覆盖实际计算参数，数值结果是否落在理论界内：
- 是否存在 stale 命题：

### 模型适用边界与主要误差来源

- 

## 图表证据链

字段绑定遵循 `core/workbook_schema.yaml#matlab_handoff.field_resolution`：使用精确唯一表头，期望列位置仅作漂移警告；来源只登记当前图实际需要且已验收的工作簿，不强制同时读取主结果与 03B。单位及真实存在的记录键、配对/排序依据登记在对应 Figure Contract；没有真实配对键时不借行序制造配对。

“导出文件”只登记实际产生的文件，未导出时留空；预定名称留在图表计划中。caption、支撑判断和邻近正文引用按同一 Figure ID 与实际入文图片核对，人工调整后同步受影响登记。

本节是同一 Figure ID 的唯一正式九列登记，逐问映射只回指本表。未实际入文时“正文引用位置”留空，待定用途及待运行／预览／导出事项记入现有待办，不由写作自动升级为入文批准。普通表格沿用已有表标识、来源和实际正文引用。

显式启用 B2 Figure 身份绑定的工作簿驱动结果图，可将“正文引用位置”记为当前活动源码的 `final_latex/...tex:物理行号`，供只读字面引用核对。普通项目沿用原登记方式；身份匹配不证明图片批准对当前字节仍有效或图像语义正确。

| 图号 | DOCX/LaTeX 图注 | 图型/作用 | 源工作簿 | 工作表/精确唯一表头 | 绘图程序 | 导出文件 | 正文支撑判断 | 正文引用位置 |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |

## 待办与缺口

绘图脚本静态检查通过而用户尚未运行、调整或导出时，在本表记录剩余操作，不将其写成已完成的图形验收。需要写入项目状态时，可在 `subproblems[].execution_note` 追加明确标注为 MATLAB 绘图的事实说明，保留原有主求解/03B 执行事实；不得用绘图状态覆盖 `primary_execution_status` 或 `analysis_execution_status`。

`artifacts.figures` 记录实际图文件，`artifacts.approved_figures` 仅按既有入文批准流程记录用户确认的真实文件；静态检查不自动产生批准。`paper_framework.sync_status=current` 仅表示框架已同步当前事实，不表示全部图已运行、外观已确认或已批准；脚本/图片变化后的 hash 与 stale 继续服从现有同步和状态转换规则。

| 优先级 | 待办项 | 影响范围 | 前置条件/数据 | 完成判据 | 状态 |
|---|---|---|---|---|---|
| P0 |  |  |  |  |  |

## 同步检查

- [ ] 每个已进入模型设计的小问均已冻结 Problem Contract；
- [ ] 题面—数学—代码—输出不存在关键 gap；
- [ ] Formula Trace 的来源—推导—去向闭合，角色区分 `final_model_relation / key_bridge_relation / supporting_derivation`，关键 bridge 可恢复；`gap/stale` 已阻断受影响的下游；
- [ ] 每问 Writing Capability Preflight 已裁决公式角色、模型收束、命题、算法和条件资源，状态为 `current/not_applicable`；缺失先裁决，过期先更新事实；
- [ ] `required` 模型收束已呈现最终可计算关系，`inline/not_applicable` 有明确裁决；planned/current Proposition 落实正文/附录规划，`stepwise/pseudocode` 算法按状态加载原文并在正文呈现；
- [ ] 每问标准模型类型、正式模型名称及 Model / Solver / Validator 角色已记录；
- [ ] 非平凡模型选择说明当前结构、建模缺口、选择理由、适用条件、失效边界和下游用途；简单直接计算可标 `not_applicable`；
- [ ] 优化类小问的决策对象、目标含义和约束明确，摘要闭合目标、主求解方式、结果与直接回答；
- [ ] 高级算法前已检查结构化简；缩减的 `exact / proven_sufficient / heuristic` 与实际依据和正文措辞一致，heuristic 保留弃置域、反例检查和 claim scope；
- [ ] 适用的机理/几何判据已闭合对象域、量词顺序、line/ray/segment/边界/实体语义及代码/证据锚点；
- [ ] 连续事件已记录区间拓扑、局部 bracket、端点更新、容差和停止条件，根定位符合已确认的局部结构；
- [ ] 多资源的组合算子、重叠、互补、同步、共享约束和量词顺序符合真实机制；
- [ ] solver 首次使用有结构适配理由和关键 preconditions，覆盖实际目标与可行域性质；其他算法有明确角色与真实证据；
- [ ] 条件式 solver probe 按已批准策略选择分支；出现未批准的新算法语义时回到 Module 02 审查；
- [ ] surrogate / decomposition 已计划或完成 original-model reevaluation；不能完整回算时写清残余近似、遗漏耦合与 claim scope；
- [ ] 算法按需要选择 `not_needed/stepwise/pseudocode`；后两者的 Algorithm Trace 为 current，公式/命题/约束、代码、输出和终止条件与当前求解链一致；
- [ ] 共享基础只定义一次，后问写真实增量；沿用或更换 solver 均说明结构依据；
- [ ] 小节按独立数学任务组织，已处理碎片化和过度合并；标题与导航按[按当前模板安排章节](../../modules/05_writing/paper_writing_protocol.md#按当前模板安排章节)核对。
- [ ] 关键数值参数有作用、候选范围/来源、精度、收敛或验证证据和选择规则；
- [ ] 复杂度异常信号已经解释；
- [ ] semantic revision 与 stale 传播正确；
- [ ] 交付范围内小问的当前模型、双审结论与用户批准对应，按 `core/model_approval_contract.yaml#human_approval` 接续；
- [ ] Paper Fragment Dependency Map 按真实依赖传播；模块化 LaTeX 项目的 current/stale fragment 有可追踪的源码文件；
- [ ] 已求解小问均有 current 结果摘要，具体数值已回工作簿复核；
- [ ] Headline Claim Evidence Level / Scope 与摘要和正文措辞一致；
- [ ] Numeric Profile 覆盖核心答案和提交结果；论文显示采用题面或已核验官方精度，其余默认两位小数，保留整数与科学计数法用法，工作簿原值保持；
- [ ] 多方法验证同时检查适用的数值与结构结论；
- [ ] 每项深化分析已标记 support / modify / reject，并完成对应后续动作；
- [ ] 数值图已连接实际来源、所选绘图后端的程序、正文引用和支撑判断；机理图与普通表格按各自来源和登记核对；
- [ ] 正式图名由 DOCX/LaTeX caption 承担，图内无整体 `title/suptitle/sgtitle`；
- [ ] 需外部来源的核心 Citation Claim 有 current citation key 与正文位置；Terminology Registry 的术语、别名、易混术语和符号一致；
- [ ] 上方标题—摘要—关键词与命题边界复核已完成，必要核心证明在正文完整可恢复；
- [ ] 按 Paragraph Necessity Test 合并或删除无用途背景、算法百科、空泛适用性、重复数字和总结；
- [ ] 本文件只保存项目事实和当前选择，没有复制通用写作/排版规则；
- [ ] 本次正式交付同时附带完整最新版 `模型论文框架.md`。
