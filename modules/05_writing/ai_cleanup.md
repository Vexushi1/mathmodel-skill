# Module 05C：AI 语言润色与模板感清除

本模块是 **draft_semantic_review 已闭合之后的普通自然语言润色消费者**，整理空泛、重复和机械表达。正文及 Paragraph Necessity 按 `modules/05_writing/paper_writing_protocol.md`，作者表达按 `paper_writing_protocol.md#7.3-作者视角与建模解释`，数学与证据按 `core/writing_reasoning_contract.yaml`，LaTeX 载体按 `modules/05_writing/latex.md`。**Skill 负责原则，脚本负责穷举**。

先消费已解决的 draft review findings；有未解决 blocking/review_required 时返回 draft review。局部修改默认只读当前目标 fragment 与直接依赖；只有跨问依赖、Title/Abstract、assembled seam、真实 Terminology/Numeric/Claim 冲突或 final review 需要时才扩大范围。

## A. Integrity / Hard boundary

**本阶段数学与事实只读。以下内容均逐字保留，包括显示格式与既定位置：**

- **摘要**：AI Cleanup 不得修改摘要。
- **公式与中文推导**：内联、行间与 LaTeX math 环境中的符号、上下标、运算方向、变量、关系、编号、标签、单位和精度；文字中的前提→变换→结论、定义、关键近似、约束来源、初边值、误差、solver precondition 与 Reduction Provenance。四类公式 `final_model_relation`、`key_bridge_relation`、`supporting_derivation`、`routine_algebra` 同样保留。
- **证明与算法**：planned/current Proposition、Proof、stepwise/pseudocode Algorithm Trace，公式来源、推导、命题证明、伪代码及求解细节，以及步骤、停止条件、限定条件与推理次序。
- **核心数值与全部数字**：包括非关键说明数字、目标值、阈值、baseline、accepted 数值、单位、绝对/相对误差、百分比/百分点、Numeric Profile 和答题精度。不舍入、不重写、不改变显示格式；不改计算或 accepted 工作簿。
- **术语与主张**：Terminology Registry、canonical term、首次准确解释、Citation Evidence、BibTeX key、Title Claim、结论、证据等级和 current/stale 状态。
- **结构与图表实体**：章标题、小节名称及层级、目录顺序、文件边界、caption、表头、行列、坐标轴、图例、标签与交叉引用命令。标题与章节层级保持原状，Merge / Split 交上游写作或审查处理。

这些保护同样适用于承载数学前提、适用条件和推理的中文句子；即使认为形式等价，也保留原文。保护范围按当前项目事实确定，用户本轮没有再次提到这些能力时仍有效。

## B. Evidence closure

`model_establishment_solution_narrative`、Formula Roles、Core Derivation Body Closure Test 和 Paper Writing Protocol §11 的裁决沿用前置写作与审查结果。代码能复现不能替代数学论证，数值实验不能成为数学证明，启发式结果按现有证据范围表述，不能升级为全局最优。

发现数学、模型命名、求解顺序、数值、图表、引用、Title Claim 或逻辑缺口时，在原有 review finding 中记录位置和问题，返回对应 Authority；只报告给上游。保留真实 `support / modify / reject` 结果，新增计算和 03B 证据按原阶段处理。

## C. Style & Necessity

### C1. 普通自然语言去模板化

仅编辑普通自然语言的表达层。用 **Keep / Compress / Re-subject / Delete** 整理可与保护内容分离的过渡句、纯冗余句、语序，以及已被当前结果、图表或引用支持的结果说明。保持对象、数值、范围、条件、比较基准、指标方向、引用范围与 Claim Strength 不变；原研究对象、事实、语气、结论强度和上下文指向均保留。原文自然且准确时 Keep。

按 Paragraph Necessity、Model Rationale 与 Detail Allocation 的已有结论，压缩套话、重复预告、机械导航和无当前用途的算法百科。信息过载的长句只在可分离且不含推理依赖时调整。按信息作用决定删改，不按字数、句数、公式数或“像不像 AI”删文。本文/本问/该模型、第一人称与连接词不是禁词；按逻辑功能处理，不按词表机械清除。“本文不是……而是……”等制造无必要冲突的句子可改成已有证据支持的直接叙述；不替作者编造理由、团队经历、失败试验或机制。

无事实作用的道歉前缀可以删除。例如“遗憾的是，该方法在测试集 B 上的 MAE 比基线高 12%”，只删除“遗憾的是”，保留对象、指标、基线、差异方向与数值。真实负面结果、题目要求的指标比较、统计状态、未完成事项、适用边界和失效范围保持原意及位置；必要限定词保留其作用，不补造指标或验证。删改会影响事实、限定或主张时 Keep 并报告。

### C2. 段落与结果附近的纯语言

压缩已有完整表达后的重复衔接、逐格复述表格、逐点读图和重复 caption 的话术。核心图表的结果、现象、范围、条件、当前作用和唯一一次必要解释均保留；空间/网络图、机理/几何图等按 Protocol / Figure Authority 的实际证据角色处理。句数、句序与词语按内容确定。

图题/表题负责识别对象和范围；caption、轴、图例、表头、数据显示及表格拆分由前置写作或绘图阶段处理。标题或章节问题按 Protocol §2、§3.1 报告上游。

### C3. 不确定性与回退

保护内容与普通语言混在一句且无法分离时，保留原文并记录位置。公式、证明、引用、数值或证据冲突返回原写作、数学、数据或 Review 阶段，按原有修正与批准流程处理。

## D. Optional machine diagnostics

正式 LaTeX 审计使用 `scripts/audit_latex_project.py`。现有 `scripts/audit_paper_prose.py`、`scripts/audit_v8_writing_surface.py` 只定位结构或表面风险；机器审计不得自动重写正文。标题字符数、字数、句数、公式数、连接词、代词频率和算法名不能证明模型理由完整、数学正确性、参数最优性、术语语义等价或物理/统计准确性；citation key 不能证明语义支持。不得使用 `first_person_ratio`、`human_like_score`、`AI_like_score` 判断作者身份或将表面自然度定为 Hard 错误。

改动后用现有 draft/final Review 与版本对照核对 A 节全部保护对象及中文推理，确认必要信息和 Claim Strength 保持；发现误改即回退。LaTeX 源码有真实文字变更时，更新编译与当前 PDF 检查。沿用现有项目状态、批准和审查记录，不增加逐句哈希台账或用户本地 checker。
