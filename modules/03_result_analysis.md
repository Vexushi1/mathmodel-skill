# 03B 结果深化分析

按 `core/user_execution_contract.yaml#result_handoff` 核对本问已验收的主工作簿。从《模型论文框架.md》读取模型、验证计划、适用边界及跨问依赖。具体数值取自主工作簿。

## 判断本问需不需要深化

正式建模先核对已批准的对照，主动回答三问。哪个参数对答案影响最大？不利条件下方案何时失效？换一种合理结构后答案差多少？分别给出有依据的扰动区间、压力场景和公平对照。数值一致性影响结论时另做算法对照。已有证明能完整回答的，标明推导位置。再核对以下情形。

- 题面、竞赛或用户明确要求参数敏感性、压力场景、替代算法或模型、阈值、异质性、外样本或稳健性检验。
- 验证计划仍有足以改变核心答案的风险，或实际主结果显示边界不清、替代结构可能影响结论、外推风险较高。
- 准备声称算法一致、排名稳定、参数不敏感或跨场景有效，现有证据只覆盖主计算。
- 关键决策贴近约束、事件或策略切换边界，合理的小幅扰动可能改变答案。随机或非凸模型的结论若依赖初值或种子，各自作用也要实际检验。

有必做项或上列任一情形成立，记 `required`。主解合格、答案齐全、适用检验已有证据、重要风险已解决且无待办时，才记 `not_required`，省去独立实验。在 `result_analysis_requirement_reason` 写依据，按执行合同 `analysis_necessity_state_mapping` 同步框架和 State。新增主张时复核，精简行文仍要完成已批准的任务。

## 设计并交付独立实验

冻结主求解入口和源码依赖。按真实主结果建立 `result_analysis_plan`。按 `core/global_preprocessing_contract.yaml` 的 `source_policy`、`question_local`、`paper_evidence_contract`、`downstream_contract` 和 `semantic_governance` 继承数据口径。原始附件按需读取，本问局部变换按批准方法复现，项目级数据从已验统一工作簿读取。独立辅助附件沿用已交付的角色与读法。读取 `问题X求解结果.xlsx` 及需要的前问工作簿。

按 `core/user_execution_contract.yaml#ordinary_analysis_experiments` 逐 ID 冻结检验问题、方法、主张、适用范围、判据、观测行数、关联必答项和失效影响。必需项与探索项分开登记。例如“指定需求下可行”关系到答案，“需求翻倍仍可行”若为额外推断，则只影响适用范围。

按执行合同 `solver_backends`、`code_delivery` 和 `core/output_contract.yaml#per_question.solver_scripts`，用项目选定后端建立独立深化入口。保留原主解，分析配置用唯一可静态读取的 `RUN_CONFIG` 声明 `stage="analysis"`，按当前协议绑定输入、入口和源码。启用 A2 时按 `core/model_code_conformance_contract.yaml#activation.integration` 核对绑定。助手静态检查，用户按 `full_fidelity` 运行，返回 `_candidates/<run-id>/问题X结果深化分析.xlsx`。

## 比较模型或算法

| 实际变化 | 如何比较 |
|---|---|
| 数学结构改变（`model_comparison`） | 选择至少一个有实质结构差异的合理模型。保持题目对象、合法数据来源和共同评价问题，结果写入“多模型检验”。 |
| 同一模型改换算法（`algorithm_comparison`） | 保持数学模型、现实参数、目标及全部硬约束，比较至少两种实际求解方法，结果写入“同模型多算法检验”。 |

同一方程用两种积分算法属于算法比较，加入物理机制可构成模型比较。只换种子、初值、容差或方法名称不构成两种算法。等价变形须映回原模型并复算目标和约束。两种方法数值接近，只能佐证所测范围内的一致性。

### 实施比较

按 `core/model_approval_contract.yaml#analysis_comparison_approval`，用检验 ID 关联 02 登记的对照、比较范围、双审和用户批准。主表验收后，在框架已有的比较节冻结实际对象、输出映射、可用数据划分、评价指标、单位、方向、判据和证据位置。不同目标先映射到同一评价问题；性能比较还需记录预算、硬件及重复条件。比较范围变化只重审该范围和相应分析，改变主模型时才重审主方案。

显式机器验收按 `core/user_execution_contract.yaml#analysis_comparison` 绑定 `analysis_comparison.checks`、框架中本问的比较区块、配置和回执。用运行前计划绑定判据，用真实子运行核对比较结果。

## 验收实验与原始记录

按 `core/workbook_schema.yaml#result_analysis_workbook` 和 `result_handoff` 打开本次候选分析工作簿。逐个检验 ID 连起设计、观测和结论。按所选实验保存参数值、场景变化、结果、单位、可行状态和失败标记。阈值问题要保存临界点前后状态，跨窗口检验要有样本量和指标，误差分解要能查到对象、时间或场景。同模型多算法、多模型对照逐次记录实际设置、实例或重复、指标、必要残差及停止原因。基准与对照指标用共同单位；相对变化或百分点等与原量单位不同时，在同一行填写并显式引用“差异单位”。

逐项复算并核对登记的行数、判据和比较口径。零、布尔假和负面发现都是有效观测。缺行、算错、不可比、事后改判据或缺处置时，按检验 ID 修复复验，保留待办。技术失败不作否定结论。验收工作簿后逐条处理主张。

## 按证据保留、修改或退回结论

在框架中记录证据 ID、方法与来源、检验的主张、实际发现、处置、后续动作及所影响的图文位置。

| 处置 | 动作 |
|---|---|
| `support` | 在本次检验覆盖的对象和变化范围内保留结论。 |
| `modify` | 原题条件下答案成立，扩展范围内策略切换，保留真实的 `False`，报告临界条件和两侧方案，更新相关图文。 |
| `reject` | 撤回被否决的主张。对照更好时说明在哪些条件下胜出。题面要求择优时重查主方案。 |

普通实验与专用比较都按事先登记的影响处理。探索项有效否定同一主张时也按该主张处理。“是否保持”记录原主张能否成立。附加主张失效可完成检验，按证据处置 ID 追踪图文修订。否定题面可行性、正确性或模型依据时记 `redo_required`。

主计算或核心答案有误回 `solve_validate`，项目级公共处理有误回 `data_preprocessing`，模型含义或预处理范围选择有误回 `model_design`。按 `core/state_transition_contract.yaml` 重验受影响的结果、图文和后问。

按 `core/claim_consumption_contract.yaml#activation` 启用结构化退回时，为当前的 `modify` 和 `reject` 填写 `impact_scope`。否决核心答案（`core_answer`）填 `return_stage=solve_validate`；否决模型有效性（`model_validity`）填 `return_stage=model_design`。多项否决同时发生时先修模型。`modify` 或仅涉及 `auxiliary_wording` 的处置只登记影响范围。
