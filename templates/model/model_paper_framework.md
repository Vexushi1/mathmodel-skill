# 模型论文框架

只保留当前有效项目事实、选择、状态与证据位置。具体数值从实际标准工作簿按 `core/user_execution_contract.yaml#result_handoff` 核对，身份与依赖记入 State。写作前按[确认本轮写作输入](../../modules/05_writing/paper_writing_protocol.md#确认本轮写作输入)取本问记录。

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

登记易混术语及对应符号。

| Term ID | 标准术语 | 定义 | 量纲/单位 | 允许简称 | 不建议别名 | 易混术语 | 对应符号 | 适用范围 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| T1 |  |  |  |  |  |  |  |  | current / stale |

### Numeric Profile

展示精度按题面或官方要求，未指定时默认两位小数。特殊精度填依据，保留工作簿原值。

| Metric ID | 标准指标 | 符号 | 单位 | 展示形式 | 摘要精度 | 正文精度 | 表格精度 | 提交/决策精度 | 评分精度依据 |
|---|---|---|---|---|---|---|---|---|---|
| N1 |  |  |  | decimal / percent / scientific / interval |  |  |  |  | prompt / official / reviewer / model_resolution |

- 单位间距、百分比、区间与科学计数法约定：

### 各问依赖关系

| 小问 | 直接目标 | 隐含目标 | 依赖前问 | 依赖类型 | 继承/新增结构与困难 | 原 solver 是否仍适用及理由 | 输出交付 | 当前状态 |
|---|---|---|---|---|---|---|---|---|
| Q1 |  |  |  | data / parameter / model / result / independent |  | not_applicable / remains_sufficient / becomes_insufficient |  |  |

### 共享基础与跨问增量

- 共享基础状态：`不需要 / 首次使用处定义 / 独立章节`
- 涉及小问：
- 真正共享的对象/状态/方程/概率或网络结构：
- 最终章节名与位置（若单列）：

共用公式、算法、参数和出处只填一次。逐问引用已有 ID 或参数符号，有变化才增补。

### 核心公式 Trace

公式角色与推导按 `core/writing_reasoning_contract.yaml#formula_reasoning_chain` 记录，多问共用时注明各问。

| Formula ID | 对应小问 | Role | Source | Depends on | Derivation | Destination | 代码/证据锚点 | 状态 |
|---|---|---|---|---|---|---|---|---|
|  |  | final_model_relation / key_bridge_relation / supporting_derivation |  |  |  |  |  | closed / gap / stale |

### Algorithm Trace

只登记采用 stepwise 或 pseudocode 的算法，注明实际角色与代码位置。

| Algorithm ID | 小问 | 角色 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | 代码锚点 | 呈现模式 | 状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  | stepwise / pseudocode | current / stale |

### 数值参数依据

| 参数 | 对应小问 | 数学/数值作用 | 候选范围/来源 | 证据指标 | 选择规则 | 最终取值 | 对主结论影响（若相关） |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  | pending | pending / not_applicable |

### Citation Evidence

登记实际采用的外部来源。

| Claim ID | 主张/来源对象 | 类型 | Citation Key | 正文位置 | 状态 |
|---|---|---|---|---|---|
|  |  | method / theorem / parameter / data / domain_fact / prior_comparison |  |  | pending / current / stale / not_required |

### 逐问写作能力预检

逐问写正文前填写。上游事实改变时更新受影响项。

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

- 实际检验及支持范围：
- 标题在摘要、关键词和正文中的对应位置：

### 当前写作选择

- 正文总体结构、共享基础与跨问递进：
- 各问题章节二级/三级小节规划见逐问登记。特殊结构例外及依据：
- 选用的推导、证明、算法、检验及证据位置：
- Template Override（无则写 `none`），按当届模板登记指令来源、修改范围、文件及合规影响：

### 命题与证明规划

- 当前计划命题数：0
- 全文正文正式命题上限：4
- 当前命题状态：`not_assessed / planned / current / stale`

| 命题ID | 对应小问 | 名称与类型 | 前提/定义域 | 核心结论 | 证明等级 | 下游模型/计算作用 | 失效边界 | 状态 |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  | A / B / C |  |  | candidate / current / stale / removed |

### 正文章节与交付映射

| 题目要求 | 论文位置 | 核心模型/公式 | Algorithm | 命题 | 求解代码 | 工作簿/工作表 | 图表 | Citation | 本问答案 |
|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |

### Paper Fragment Dependency Map

标明片段依赖和实际源码。逐片核对 current 或 stale。

| Fragment ID | 类型 | 范围 | 依赖对象 | 正文/摘要锚点 | LaTeX 源码文件（可选） | 状态 |
|---|---|---|---|---|---|---|
| paper.abstract.q1 | abstract_claim | Q1 | Q1.result_summary |  | `final_latex/frontmatter/abstract.tex` | current / stale / not_applicable |

### Chapter Handoff Map

只登记待追踪的跨文件依赖或未闭合问题，无需追踪时留空。按实际启用的模板文件核对章节顺序。

| Seam ID | Profile | Source File | Target File | Source Closure | Carry Forward | Open Gap / Entry Reason | Consistency Anchors | Bridge Need | Status |
|---|---|---|---|---|---|---|---|---|---|

## 各问模型与结果

每问复制一节。当前模型口径与结果摘要之间保留本问完整数学定义及 SIB。数学含义改变时更新 revision、复审和批准。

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
- semantic revision：`1`
- semantic change categories：`initial_design / problem_definition / data_scope / variable / parameter / assumption / objective / constraint / preprocessing / algorithm / dependency`
- 核心模型收束：`required / inline / not_applicable`
- 算法流程呈现：`not_needed / stepwise / pseudocode`
- Writing Capability Preflight：`pending / current / needs_adjudication / review_required / stale / not_applicable`
- 问题章节二级/三级小节计划：
- 小节颗粒度：`pending / compact / justified_expanded / review_required`
- 优化目标摘要闭合：`not_applicable / pending / passed`
- 关联 Algorithm ID：
- 关联命题：
- 关联 Paper Fragment：

#### 当前模型口径

<!-- SIB SLOT（Semantic Identity Block）：在本节填写本问完整模型定义。 -->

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

记录改变变量、可行域或算法选择的条件。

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

**Model Construction Rationale**

- 现有条件、建模缺口与选择理由：
- 适用条件、失效边界及下游用途：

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

- 采用的化简及证据、舍弃范围、边界反例和复审结论：

**机理/几何结构有效性（按需）**

仅有几何判据或连续事件时，按[几何与物理判据](../../packs/task/mechanism.md#几何与物理判据)和[连续事件的边界定位](../../packs/task/mechanism.md#连续事件的边界定位)，补入本问实际使用的判据、公式 ID、适用域、进出边界、停止精度及证据位置。

**模型挑战与人工锁模**

- Model Reviewer verdict 与 required actions：
- Devil's Advocate verdict、核心反例/风险与 required actions：
- Residual warnings：
- 批准小问与 semantic revision：
- 用户批准原话与来源：
- Model Approval Brief：批准的模型、求解与输出范围，所用求解器、依赖和待核条件：
- 当前模型状态：`proposed_model_spec / locked_model_spec / stale`

**数值参数证据**

| 参数 | 数学/数值作用 | 候选范围/来源 | 证据指标 | 选择规则 | 最终值 | 主结论影响（若相关） |
|---|---|---|---|---|---|---|
|  |  |  |  |  | pending | pending / not_applicable |

**求解与验证方案**

- Solver（主求解算法/分解求解结构）：
- Solver 首次使用的本题适配理由：
- Solver preconditions：`required property → current evidence → local/global scope → invocation`：
- Validator / baseline / alternative：
- 代码实现锚点：
- 初始化/随机种子与容差（引用参数登记；无 Trace 时补充终止条件）：
- 主求解质量标准及预设阈值（PQS）：启用批准绑定时填 SIB 的 `extensions.primary_quality_specification`。
- 03B accepted 后才执行的候选深化风险：

**本问 Algorithm Trace（按需）**

共享算法填已有 ID；本问实现填“代码实现锚点”。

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

- 主要 Model / Solver / Validator 角色及适用范围（引用上述模型或算法 ID）：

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

- 残差或可行性、最优界与实际搜索范围：
- 检验支持的参数、事件与失效边界：

**可入文答案表述**

直接答案、决定性数值、适用范围：

**证据位置**

从实际已验工作簿填表，按需求编号定位答案。

| 证据类型/需求编号 | 文件 | 工作表/函数/命题/图号/citation key | 关键字段、记录键、指标与单位 |
|---|---|---|---|
| 主求解代码 |  |  |  |
| 求解工作簿 / Q1-REQ-01 |  |  |  |
| 深化分析工作簿 |  |  |  |
| Algorithm |  |  |  |
| 命题 |  |  |  |
| 图表 |  |  |  |
| Citation |  |  |  |

#### 03B比较计划与证据

有比较时按 `modules/03_result_analysis.md` 填写本问记录。

- 比较范围、共同评价与判据：
- 两次审查、用户批准原话及来源：

显式机器验收使用 `HSK_ANALYSIS_COMPARISON_BEGIN/END Qn`，关联 `analysis_comparison.checks`。

| 检验ID | 类型 | required / exploratory及依据 | 比较问题／目标主张 | 对象／共同评价／判据引用 | 真实工作簿选择器 | Evidence ID／处置／后续动作 |
|---|---|---|---|---|---|---|
|  | model_comparison / algorithm_comparison |  |  |  |  |  |

#### 论文与图表映射

先填本问论证用途和预期位置，写作时回填实际章节，按[让图表参与论证](../../modules/05_writing/paper_writing_protocol.md#让图表参与论证)登记引用。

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

每图用一个图号登记真实源表、精确唯一表头、绘图程序（如 `问题一求解/q1_plot.m`）和实际导出文件。尚未导出或入文的对应列留空，记录待办。机理图登记模型依据和可编辑源。普通表格沿用已有表标识及来源。

| 图号 | DOCX/LaTeX 图注 | 图型/作用 | 源工作簿 | 工作表/精确唯一表头 | 绘图程序 | 导出文件 | 正文支撑判断 | 正文引用位置 |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |

## 待办与缺口

记录缺少的材料、尚待运行或查看的图、影响范围及完成判据。

| 优先级 | 待办项 | 影响范围 | 前置条件/数据 | 完成判据 | 状态 |
|---|---|---|---|---|---|
| P0 |  |  |  |  |  |

## 同步检查

核对本次交付范围内的模型版本与批准、必答项与实表、图号与正文引用。问题记入“待办与缺口”，限于实际受影响的小问或片段。

| 检查范围 | 核对的文件或记录 | 发现与处置 | 当前状态 |
|---|---|---|---|
|  |  |  |  |
