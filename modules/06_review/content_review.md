# Module 06：共用内容审查

本文件承接草稿与终稿共用的内容审查动作；适用时机、分级、返修和交付判定仍读取 [`modules/06_review_delivery.md`](../06_review_delivery.md)。

## 二、题意、框架与局部 stale 审查

核验题目、附件、输出格式、单位和精度；从 current `模型论文框架.md` 恢复模型，按 `core/user_execution_contract.yaml#result_handoff` 读取实际工作簿。模型、结果、图、命题和正文 fragment 的 stale 沿真实依赖检查。

框架应能恢复当前模型身份、Model/Solver/Validator、Formula/Algorithm Trace、Model Construction Rationale、Reduction Provenance、solver precondition、关键参数依据、Terminology/Numeric/Title/Claim 状态、结果和图表证据位置；具体数值回到实际工作簿。每问文件与目录只核对 `core/output_contract.yaml#per_question`。

### Cross-File Assembled Seam Sweep

按[核对装配后的章节交接](../05_writing/paper_writing_protocol.md#核对装配后的章节交接)对照当前稿件、活动模板和已有章节交接记录。draft review 与 final review 均按最终 active physical-file 顺序逐对检查实际邻接；普通边界可无 map 记录，inactive slot 跳过；摘要按最终阅读位置检查。

逐项核对象、符号/术语、真实依赖、claim、重复和 bridge_need；跨阶段依赖及未闭合冲突须有 current 锚点。`bridge_need=required` 要有语义桥，可融入邻近正文；独立小问按自身任务衔接。机器核文件、记录和 stale，语义连续性由实际正文判断。

## 三、公式、模型角色、算法、命题与数值证据审查

按 reasoning Authority 核对 Source → Derivation → Destination、Core Derivation Body Closure 与 Formula Role；按 Protocol 核对 gap、结构选择、适用边界、solver 消费、结果意义和验证边界。数学错误回原阶段修复。

### Question Writing Capability Activation Review

本检查消费 `core/writing_runtime_contract.yaml#per_question_writing_capability_preflight` 与当前项目状态，验证**项目状态是否在该出现时真的激活了相应能力**：

1. Formula Roles：`final_model_relation / key_bridge_relation / supporting_derivation` 与下游作用一致，必要 bridge 与恢复非显然核心推导所需的 supporting derivation 未被 Cleanup 删除；
2. Core Model Summary：`required/inline/not_applicable` 来自显式裁决；
3. Proposition：`planned/current` 激活 reasoning + proposition pack；candidate 审必要性，stale 先处理失效。核心证明按数学作用在正文完整可恢复；篇幅、难度、数量预算和版式不构成外移依据；
4. Algorithm：`stepwise/pseudocode` 按项目事实激活 current Algorithm Trace 与 algorithm-flow pack，并核对真实代码实现及结果/验证证据；`not_needed` 保持简洁呈现；
5. Missing / Stale：关键状态 missing → `needs_adjudication`，stale/review_required 不得通过 Cleanup 降级；
6. **Compact Runtime Boundary**：完整 reasoning、proof pack、algorithm pack 仍条件加载，不恢复开篇全量 preload。

上述 activation 缺口通常为 review_required；若同时造成 Hard 数学/证据错误则 blocking。

### Author Reasoning Semantic Review

按[统一术语并规范引用和行文](../05_writing/paper_writing_protocol.md#统一术语并规范引用和行文)检查实际提出的问题是否得到回答、结论强度是否符合证据。段落作用见[连接段落和章节](../05_writing/paper_writing_protocol.md#连接段落和章节)。明确禁止 `first_person_ratio`、`human_like_score`、`AI_like_score`，不根据作者声音判断身份。

### Formula-Rich Narrative Readability Review

对照[从条件推出关键公式](../05_writing/paper_writing_protocol.md#从条件推出关键公式)，检查连续公式之间的依据、变换和下一步用途。

### Core Derivation Body Closure Review

按 `formula_reasoning_chain.core_derivation_body_closure` 与[从条件推出关键公式](../05_writing/paper_writing_protocol.md#从条件推出关键公式)核对非显然链的正文可恢复性。普通代数可省；模型成立、化简、边界/可行域、solver 前提或主要结论来源缺失时，按既有严重度处理，必要时 blocking。机器不能根据公式数量、篇幅、连接词或 citation 判定推导完整/正确。

### Model Construction & Solution Rationale Review

按 Model Construction Rationale、Reduction Provenance、solver preconditions、Numerical Parameter Rationale 和 Protocol 检查：

- 重要模型能恢复 `current structure → gap → chosen structure → why → applicability → downstream role`；简单直接题允许 not_applicable；
- exact / proven_sufficient / heuristic 的缩减语言匹配证据，**启发式缩域**不得写成等价或严格充分；
- solver 理由与当前结构相关，必要前提可验证；不靠通用算法优点；
- 数值参数有来源/候选/指标/选择规则，但不强制把 03A 参数证据扩成 03B 稳健性；
- **默认不要求独立“模型适用性分析”小节**，适用边界优先就地写；
- 不得由“因为/因此”等连接词判断 rationale 是否完整，**不能仅因标题较长**判标题失败。

## 四、Terminology、Numeric Style 与 Claim Strength 审查

### Terminology

按 current Registry 核对 canonical term、discouraged alias 和 confusable terms。领域术语、自定义指标及专业缩写首次实质出现处应有准确、简短、邻近的含义与本题作用说明，后文复用。解释不足按可读性处理；量、单位、模型类型或算法角色混淆按事实/数学严重度处理。术语等价由人工核实。

### Numeric Style

按 Numeric Profile 和题面/评分要求核精度、单位、百分比/百分点、科学计数法、区间等。摘要、正文直接答案和表格的必要评分精度不能为简洁而降低；图轴可简化但关键证据不可丢位数。

### Claim Strength

结论强度不得超过 Evidence Level / Scope。数值验证、算法一致性、样本观察和启发式搜索不能自动升级为严格证明、全局最优、因果或普适规律；有严格证据时也不必机械弱化成“可能”。

## 五、Title Claim、正文结构与 Paragraph Necessity

Title Claim 中的主方法/机制必须在正文实质使用并有结果证据；标题—摘要—关键词—正文模型口径一致。正文段落按 Paragraph Necessity 判断信息作用，不按字数配额。

问题章节内部二级/三级小节按[按当前模板安排章节](../05_writing/paper_writing_protocol.md#按当前模板安排章节)审查，不改 Template Manifest 一级结构。一级至三级正常可用，正式章节禁止四级及以上；自定义层级不明时人工复核。

三级标题须准确说明当前内容，便于定位研究问题或数学步骤。

小节数量、标题长度、语法、公式数量和必要专业术语本身不判 blocking；实际语义断裂、证据缺失、模板违规或 Hard 冲突按对应严重度处理。

### v7.20/v8.0.1 章节能力保全检查

作为历史能力兼容回归，继续覆盖装饰性引号、solver 入口、Document Length Profile、目标函数位于约束大括号外等既有风险；这些只按当前 Authority 分级。按当前 Protocol/Runtime 检查标题/关键词、摘要逐问闭合、问题重述/分析、假设符号、条件式数据/共享基础、逐问 MODEL→SOLVE→RESULT→VALIDATE、评价/结论/附录、Citation Evidence 与自然学术表达是否按项目事实激活。

## 六、深化分析、图表与结果证据审查

核对图表与结果的 current evidence source，以及验证/深化分析对具体 claim 的支持、修改或否决。按[让图表参与论证](../05_writing/paper_writing_protocol.md#让图表参与论证)检查核心图的决定性特征、依据和题意解释；按 Figure Authority 检查 portfolio 与视觉质量。模型评价不能代替验证。

`figure_table_information_value` 继续作为既有终审 coverage family，不新增新的可读性检查族。人工/混合审阅至少核对：

- 核对同一图号从预登记到首次正文引用的位置；
- 图题/表题是否说明对象、比较内容和范围；
- 轴、图例、colorbar、panel label、行列名、单位和表注是否足以读数；正文是否提炼决定性特征与题意，避免重复 caption/表注；
- 内部 run id、代码变量、文件名和裸符号是否有可读显示名，且保持 canonical term、数据字段和模型含义；
- 指标方向、baseline、时间/场景、样本和统计口径是否按需说明；无量纲量按真实定义标示；
- 可读性调整是否保持 accepted 数值、单位、绝对/相对误差、百分比/百分点、排序规则和 Numeric Profile 精度不变；
- 一张表是否服务明确比较问题；过宽/过密时是否按真实结构拆分并保留字号、单位和精度。

普通可读性缺口记 writing/layout 的 review_required 或 warning；数值、单位、指标定义、官方格式或答案语义错误按既有 Hard 规则处理。机器核显式字段、引用和注册单位冲突，不得仅凭列数、标题长度、指标名或字符串相似度判断语义质量。

## 七、Citation Evidence 与参考文献审查

外部经验参数、外部数据、领域事实、非显然标准定理、既有研究比较具有真实 Citation Evidence；citation key 可解析且实际支持所述范围。本文推导/工作簿结果不得靠外引替代内部证据；机器只校键和结构，不判断文献语义支持是否充分。
