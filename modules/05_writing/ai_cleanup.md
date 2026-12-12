# Module 05C：润色普通文字

初稿语义审查通过后，读已处理的发现；还有未解决 blocking/review_required 时，回到初稿审查。局部修改默认只读当前目标 fragment 与直接依赖。跨问依赖、摘要或标题、装配后的衔接、术语数值或主张冲突、终审需要时，再扩大范围。段落衔接见[连接段落和章节](paper_writing_protocol.md#连接段落和章节)，普通行文见[术语、引用和表达](paper_writing_protocol.md#统一术语并规范引用和行文)。

## 逐字保留的内容

本阶段数学与事实只读。以下内容均逐字保留，包括显示格式与既定位置：

- **摘要、标题与结构。** 保留摘要全文、章标题、小节名称及层级、文件边界、caption、表头、行列、坐标轴、图例、标签与交叉引用命令。结构问题交回[章节写作](paper_writing_protocol.md#按当前模板安排章节)。
- **公式与中文推导。** 包括内联、行间与 LaTeX math 环境中的符号、上下标、运算方向、编号、单位和精度，及中文的前提→变换→结论、定义、关键近似、约束来源、初边值、误差、solver precondition 与 Reduction Provenance。四类公式 `final_model_relation`、`key_bridge_relation`、`supporting_derivation`、`routine_algebra` 同样保留。
- **证明与求解。** 保留公式来源、推导、命题证明、伪代码及求解细节，包括 planned/current 命题和 stepwise/pseudocode Algorithm Trace 的前提、步骤、推理顺序、停止条件与下游作用。
- **全部数值。** 包括非关键说明数字、阈值、baseline、目标值、单位、绝对/相对误差、百分比/百分点和既定精度。不舍入、不重写、不改变显示格式；沿用 accepted 工作簿及 Numeric Profile。
- **术语、引用和结论。** 保留 Terminology Registry 的 canonical term 与首次准确解释、Citation Evidence、BibTeX key、Title Claim、证据等级及 current/stale 状态。

承载数学前提、适用条件和推理的中文句子，即使认为形式等价，也保留原文。保护内容与普通语言混在一句且无法分离时，保留原文并记录位置。

## 修改可分离的普通文字

普通段落可保留、压缩、调换主语或删去纯赘句（Keep / Compress / Re-subject / Delete）。原文自然且准确时 Keep。模型选择、机制和解释只用现有证据。删去重复预告、逐格报数、重复题注和与本题无关的算法介绍，留下关键趋势、范围、条件及图表在本问中唯一必要的解释。第一人称和连接词按句中作用处理。

例如“遗憾的是，该方法在测试集 B 上的 MAE 比基线高 12%”，只删除“遗憾的是”，保留对象、指标、基线、差异方向与数值。按[本问结果与检验](paper_writing_protocol.md#给出结果并检验结论)核对证据。真实负面结果、题目要求的指标比较、未显著结果、未做的检验和失效范围均保留。数值实验保留其已检范围，启发式结果只写已有证据支持的最优性。删改会改变原意或证据强度时 Keep 并报告。

## 复核与回退

在原有 review finding 中记录位置和问题，将公式、推理、数值、引用或主张争议交还原阶段。数学与证据争议按 `core/writing_reasoning_contract.yaml` 处理。对照改前原文复查上述内容，误改处回退。保留实际 `support / modify / reject` 结果；新增计算回到相应阶段。

正式 LaTeX 审计由 `scripts/audit_latex_project.py` 执行。写作审计只标出需人工复读的句段，凭原文与证据判断；词频和句长不能用来判作者身份或语义正确性。按原有项目状态与批准推进。LaTeX 源码有真实文字变更时，重新编译并检查当前 PDF。
