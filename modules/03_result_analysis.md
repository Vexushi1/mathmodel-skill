# Module 03B：条件式独立结果深化分析代码

主工作簿核对后，按 `core/user_execution_contract.yaml#result_handoff` 接续结果，执行本问 Analysis Necessity Gate。制定计划前读取当前 `模型论文框架.md` 的模型、验证方案、结果摘要、适用/失效边界和跨问依赖；数值从实际主工作簿核对。

本模块检验改变参数、场景、seed、初值、算法、结构或验证窗口后的结论，**不得被主求解质量门提前吸收**。主算法定义内必需的多起点或多随机种子可在 03A 完成；检验这些条件改变后结论是否稳定，则进入本模块。

读取 `core/global_preprocessing_contract.yaml` 的 `source_policy`、`question_local`、`paper_evidence_contract`、`downstream_contract` 和 `semantic_governance` 原文。配合已核对主结果，继承当前数据入口：

- `not_needed`：读取必要原始数据；
- `question_local`：读取原始数据，复现本问数学层已定义的局部变换；
- `project_level`：读取已验收的统一预处理工作簿，复用公共口径。它替代 `state.preprocessing.covered_raw_sources` 中的源；未覆盖的独立辅助附件按执行合同 `code_delivery.auxiliary_inputs` 登记和读取。

## 一、Analysis Necessity Gate

生成 03B 代码前给出 `required / not_required`。以下任一条件成立时，判定 `required`：

- 题目、竞赛要求或用户明确要求参数敏感性、鲁棒性、压力场景、替代算法/结构、阈值、异质性、外样本或稳定性检验；
- `validation_plan` 中存在主结果得到后才能检验、且会影响核心答案或论文主张的 residual risk；
- 正文准备声称结果“稳定、鲁棒、不敏感、跨场景有效、算法一致、结构选择不影响结论”等，而主工作簿只证明当前计算世界；
- 核心决策/排名/阈值紧贴约束、事件或切换边界，轻微合理扰动可能改变题目答案；
- 随机、非凸、多起点或启发式方法的**结论稳定性**本身是需要证明的对象，而不是主算法一次运行的内部组成；
- 真实主结果暴露出异常敏感、边界不清、替代结构可疑或需要外推的高风险信号。

同时满足下列条件时，判定 `not_required`：主结果内在数值有效性通过；直接答案不依赖改变条件的检验；`validation_plan` 没有未关闭的重要 03B 风险；正文主张限于当前计算范围。记录非空 `result_analysis_requirement_reason`，同步状态和框架待办；时间不足或主结果表面正常不能代替判断。

`not_required` 时不生成 03B 代码、工作簿、分析图或正文小节，也不据此声称已通过稳健性检验。新增“稳定、鲁棒、跨场景有效、替代算法一致”等主张时重新判断。状态按执行合同 `analysis_necessity_state_mapping` 记录，下游按 `result_handoff` 取用对应证据。

## 二、执行规则

Gate=`required` 时，读取执行合同 `solver_backends`、`code_delivery` 原文，继承项目唯一后端，按输出 Authority 命名独立深化入口。配置和回执使用当前适用版本，覆盖普通路径、合法辅助输入及显式启用的执行规模协议；各路径按合同条件选择。

1. 冻结主求解入口及源码依赖，用真实主结果建立 `result_analysis_plan`，为每项检验登记 target claim、判据和预期证据。
2. 交付独立 analysis 程序，读取当前数据、已核对的 `问题X求解结果.xlsx` 和必要前问标准工作簿。
3. 助手静态检查，用户本地 `full_fidelity` 运行，返回同目录 `问题X结果深化分析.xlsx`。
4. 按 `result_handoff` 核对工作簿，逐项给出 `support / modify / reject`，回填结果并完成对应动作。

独立深化入口保持可复现，不复制或改写主求解主链。新脚本只定义一个静态可读 `RUN_CONFIG`，设 `stage="analysis"` 并绑定当前输入；源码 bundle、入口 `code_sha256` 和回执对应本次分析。继承的完整计算政策、实际运行事实和旧配置兼容按 `code_delivery` 执行。深化阶段单独记录状态，保留主阶段身份。

### 同一方法内的多项检验

普通方法的运行前清单见 `core/user_execution_contract.yaml#ordinary_analysis_experiments`。例如，同一问要分别检验成本对运距和需求的敏感性，交付源码时应为两者各登记一个检验 ID、分析问题和目标主张。每个必需 ID 都须在返回工作簿中连到自己的设计、实质观测和主张处置。一个 ID 可有多行不同扰动的观测，具体表列见 `core/workbook_schema.yaml#result_analysis_workbook`。

零、布尔假和推翻预期的数值都可以是有效观测。普通方法的必需实验若在`结论稳定性汇总`中记录`是否保持=False`，按现行验收进入`redo_required`。独立探索项只处理自己的附加主张；若它与必需实验登记了完全相同的主张，完整观测给出的否定也触发核心回退。

逐 ID 列出缺失设计、观测或处置。必需实验技术失败，或缺少其设计、观测、处置时，整份回执验收为`rejected/failed`；先补齐证据，再完成结论判定与状态回退，不能把已记录的负结果写成工具已完成回退。图文使用已有证据支持的范围。重新提出旧稳健性主张时回到对应实验；历史验收身份仅说明当时接受的字节。

## 三、按需多模型检验与同模型多算法检验

两类新检验沿用本模块的 Analysis Necessity Gate、独立 analysis 入口、项目唯一 backend 和现有处置，不要求每问两个模型。

| 类型 | 保持与改变的对象 | 专项证据表 |
|---|---|---|
| `model_comparison` | 保持题目对象、合法数据事实源和共同评价问题；比较至少一个有实质数学差异的合理模型 | `多模型检验` |
| `algorithm_comparison` | 保持原始数学模型、现实参数、目标和硬约束；比较至少两个不同真实求解方法 | `同模型多算法检验` |

同算法换 seed、初值、容差或函数名不单独计为多算法；不同模型名字不证明模型不同。同一方程改变离散或积分算法通常属于求解方法变化，增加物理机制才可能属于模型变化。等价 reformulation 必须保留原模型映射与回算。两模型一致只提供指定范围内的交叉佐证；不同模型产生差异也不自动否决主模型。

Module 02 的 Comparator 按具体比较问题关联稳定检验 ID。在框架结果摘要后的现有比较节保存数学／算法范围、共同评价、双审结论和用户批准，服从 `core/model_approval_contract.yaml#analysis_comparison_approval`。比较范围变化只失效该范围及 analysis 链，主模型真正变化才处理主批准与结果。

主工作簿核对后，在该节冻结本次具体检验、对象引用、共同评价、判据和预期证据位置。`required` 项逐项执行并记录真实证据及 disposition；`exploratory` 项记录实际完成情况。明确题目／用户要求和未关闭核心风险继续列为必需项，技术失败时记录缺项及后续动作。

显式运行比较验收工具时，按 `core/user_execution_contract.yaml#analysis_comparison` 填写 `analysis_comparison.checks`、独立 `HSK_ANALYSIS_COMPARISON_BEGIN/END Qn` marker 和配置／回执绑定；计划摘要排除实际结果和运行后处置。普通比较沿用上面的框架记录与真实工作簿交接。

每次真实子运行保留模型／算法、实例或重复、指标、单位、实际设置、停止原因及必要可行性／残差／时间；表列与绘图交接由 `core/workbook_schema.yaml` 定义。共同评价须声明输出映射、因果合法划分、单位、方向和判据；不同目标函数不能直接相减。性能主张还需要适用预算、硬件和重复记录。只写固定比较数字或“通过”不构成执行证据。

`单位` 标记基准与对照指标；相对变化、改进比例或百分点等差异单位与指标单位不同时，必须在同一行明确填写 `差异单位`，并由该差异 selector 显式引用。非空 `差异单位` 不能被普通单位 selector 忽略；空可选列不触发单位推断。机器只对该字面单位作有限转换，不从运算名称补造单位，也不放宽其他指标的单位冲突规则。

有效的负比较结果属于实验发现。技术失败、缺行、不可比数据或身份不符不能冒充 `reject` 或已完成。`modify` 或附加 claim 的 `reject` 可完成检验，但关联正文保持 stale，直到具体动作完成；核心答案／模型有效性 `reject` 按现有核心否证规则 `redo_required` 并回退。

## 四、Analysis Evidence Disposition

每项证据关联具体 target claim，并给出一种处置：

- `support`：主张在该检验范围内保持。
- `modify`：修改主张的区间、阈值、置信度、排序、边界或文字；依赖的正文在同步前保持 stale。
- `reject`：撤回或重写被否决的主张。核心答案、核心结构或关键可行性被否决时，设 `redo_required` 并按原因回退；附加主张被否决时，处理对应图文。

先核对实验是否完成，再判断主张能否保留。普通方法按第二节逐项验收，专用比较按第三节处置；accepted不代表所有主张获support。正文完成对应修改后再使用。

显式采用 B2 `1.4.0/enforce_latex_text_and_figure_chain` 或 `1.5.0/enforce_selected_paper_claim_chain` 时，current 的 `modify/reject` 还必须记录 `impact_scope`，不得从 `target_claim` 或 `required_action` 自由文本猜测。`reject/core_answer` 精确声明 `return_stage=solve_validate`；`reject/model_validity` 精确声明 `return_stage=model_design`；`auxiliary_wording` 和 `modify` 不得携带 `return_stage`。若多个否证并存，`model_design` 优先。

每项记录 Evidence ID、method/source、target claim、disposition、key finding、required action 和 paper/figure anchor；B2 1.4.0/1.5.0 current modify/reject 另记 impact scope，核心 reject 另记 return stage。正文说明检验对象、变化范围、支持或否决的主张及处理结果。

## 五、Analysis Evidence Capture：深化分析必须保留可复查的底层结果

分析工作簿保存本次实际产生、足以复核结论和绘图的细粒度证据。按参数、场景、seed、算法、区域、阈值或样本保留结果，不只给摘要判断。

典型底层结构包括：

- `参数值 × 结果指标 × 可行状态`，必要时附基准值、变化率、弹性或统计量；
- `场景ID × 变化条件 × 结果指标 × 是否可行/失败标记`；
- `算法 × 实例/重复编号 × 目标值 × 运行时间 × 可行性 × gap`；
- `seed/初值 × 结果 × 排名/策略 × 是否保持主结论`；
- `区域/对象 × 参数/场景 × 响应`；
- 阈值扫描中的当前值、临界前/后状态、策略切换、约束激活和失效标记；
- 外样本稳定性中的窗口/年份/地区/迁移场景、样本量、指标和相对变化；
- 误差分解中的误差来源、对象/时间/场景与对应数值，而不是只给总占比。

已有更细记录时保留能支撑正文、Figure、QA 或复现的层级，略去纯调试噪声。图表使用实际实验数据。

## 六、数据与模型边界

沿用已批准的数据处理，局部实质变换按预处理合同的 `paper_evidence_contract` 保存方法、参数、验证和绘图底层证据。

若深化分析发现公共数据处理口径本身导致结论不稳定，且当前为 `project_level`，应回退 `data_preprocessing`；若发现 `not_needed/question_local` 的判定本身错误，则回退 `model_design` 修改 `preprocessing_decision`；若发现模型语义问题，则回退 `model_design`；若仅主求解数值质量不足，则回退 `solve_validate`。任何回退都必须按依赖传播下游 stale。

默认不生成独立运行配置、运行说明或校验报告。

### 可选 A2 一致性绑定

本问本阶段显式启用 A2 时，按 `core/model_code_conformance_contract.yaml#activation.integration` 完成交付、回执与同步中的一致性绑定。
