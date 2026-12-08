# 03B 结果深化分析

按 `core/user_execution_contract.yaml#result_handoff` 核对本问已验收的主工作簿。从《模型论文框架.md》读取模型、验证计划、适用边界及跨问依赖。具体数值取自主工作簿。

## 判断本问需不需要深化

对照题目与准备写入论文的结论，逐项检查：

- 题面、竞赛或用户明确要求参数敏感性、压力场景、替代算法或模型、阈值、异质性、外样本或稳健性检验。
- 验证计划仍有足以改变核心答案的风险，或实际主结果显示边界不清、替代结构可能影响结论、外推风险较高。
- 准备声称算法一致、排名稳定、参数不敏感或跨场景有效，现有证据只覆盖主计算。
- 关键决策贴近约束、事件或策略切换边界，合理的小幅扰动可能改变答案。随机或非凸模型的结论若依赖初值或种子，各自作用也要实际检验。

任一情形成立，记 `required`。只有主结果数值质量通过、直接答案可由当前计算得出、重要风险已关闭且论文主张限于已有证据时，记 `not_required`。将具体理由写入 `result_analysis_requirement_reason`，同步框架与 State。此时直接使用已验结果，省去深化脚本、工作簿、图和小节。后来新增稳定性主张时重新判断。状态见执行合同 `analysis_necessity_state_mapping`。

## 设计并交付独立实验

冻结主求解入口和源码依赖。按真实主结果建立 `result_analysis_plan`。按 `core/global_preprocessing_contract.yaml` 的 `source_policy`、`question_local`、`paper_evidence_contract`、`downstream_contract` 和 `semantic_governance` 继承数据口径。原始附件按需读取，本问局部变换按批准方法复现，项目级数据从已验统一工作簿读取；未覆盖的独立辅助附件按 `code_delivery.auxiliary_inputs` 绑定。读取 `问题X求解结果.xlsx` 及需要的前问工作簿。

同一方法可以检验不同主张。例如分别检验“运距变化是否影响成本”和“需求波动是否改变选址”。按 `core/user_execution_contract.yaml#ordinary_analysis_experiments` 给每项实验分配独立检验 ID，在运行前记录方法、分析问题、目标主张、是否必需、判据和预期证据。一个实验可以有多行扰动结果。

按执行合同 `solver_backends`、`code_delivery` 和 `core/output_contract.yaml#per_question.solver_scripts`，用项目选定后端建立独立深化入口。保留原主解，分析配置用唯一可静态读取的 `RUN_CONFIG` 声明 `stage="analysis"`，按当前协议绑定输入、入口和源码。启用 A2 时按 `core/model_code_conformance_contract.yaml#activation.integration` 核对绑定。助手静态检查，用户按 `full_fidelity` 运行，返回同目录的 `问题X结果深化分析.xlsx`。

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

按 `core/workbook_schema.yaml#result_analysis_workbook` 和 `result_handoff` 打开实际分析工作簿。逐个检验 ID 连起设计、观测和结论。按所选实验保存参数值、场景变化、结果、单位、可行状态和失败标记。阈值问题要保存临界点前后状态，跨窗口检验要有样本量和指标，误差分解要能查到对象、时间或场景。同模型多算法、多模型对照逐次记录实际设置、实例或重复、指标、必要残差及停止原因。基准与对照指标用共同单位；相对变化或百分点等与原量单位不同时，在同一行填写并显式引用“差异单位”。

分别核对每项必需实验和探索项。零、布尔假和负面发现都是有效观测。缺设计、缺实质观测、缺处置或必需实验技术失败时，按检验 ID 指出缺项，整份回执验收为 `rejected/failed`，补齐后再判断。身份不符或数据不可比时先解决相应问题。验收一份工作簿后，仍要逐条处理其中的结论。

## 按证据保留、修改或退回结论

在框架中记录证据 ID、方法与来源、检验的主张、实际发现、处置、后续动作及所影响的图文位置。

| 处置 | 动作 |
|---|---|
| `support` | 在本次检验覆盖的对象和变化范围内保留结论。 |
| `modify` | 按实测的范围、阈值、排序或置信度改写结论，更新受影响的图文后再使用。 |
| `reject` | 撤回被否决的主张。附加表述只修改关联图文；核心答案、模型有效性或关键可行性被否决时，设 `redo_required` 并退回相应阶段。 |

普通必需实验在“结论稳定性汇总”记录“是否保持=False”时触发 `redo_required`。探索项处置自己的主张；若与必需实验登记的主张完全相同，完整观测的否定也触发核心回退。比较得到不同结果时，按共同判据核对这项差异究竟推翻哪条主张。技术失败不作否定结论。

确定返工位置：主计算的数值或核心答案有误，回 `solve_validate`；项目级公共处理有误，回 `data_preprocessing`；原先判为无需处理或仅本问处理的决定有误，或模型含义有误，回 `model_design`。按 `core/state_transition_contract.yaml` 标记受影响的结果与图文，取得新证据后再使用。

按 `core/claim_consumption_contract.yaml#activation` 启用结构化退回时，为当前的 `modify` 和 `reject` 填写 `impact_scope`。否决核心答案（`core_answer`）填 `return_stage=solve_validate`；否决模型有效性（`model_validity`）填 `return_stage=model_design`。多项否决同时发生时先修模型。`modify` 或仅涉及 `auxiliary_wording` 的处置只登记影响范围。
