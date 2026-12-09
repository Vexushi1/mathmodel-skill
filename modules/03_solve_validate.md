# 03A 主求解与结果验收

从《模型论文框架.md》恢复本问的模型、求解与验证方案、批准及前问依赖。按 `core/model_approval_contract.yaml#human_approval` 核对当前模型版本和用户批准。缺少有效批准时，回 02 完成双审与批准，停在 `awaiting_model_approval`。从实际工作簿核对依赖的数值。

## 确定输入和入口

按项目的 `execution.solver_backend` 读取所选 Python 或 MATLAB 模板。后端未定、仍为 `auto` 或记录冲突时先解决选择问题。按 `core/output_contract.yaml#per_question.solver_scripts` 在 `问题X求解/` 生成主求解入口。

按 `core/global_preprocessing_contract.yaml` 的 `source_policy`、`question_local`、`paper_evidence_contract`、`downstream_contract` 确定输入。三种决定都要检查字段、维度、单位、主键、顺序及 NaN/Inf。

| 判定 | 本问的数据 |
|---|---|
| `not_needed` | 按角色读取原始附件，核对实际文件及表值。 |
| `question_local` | 读取原始附件，执行本问已定义的局部变换，保存方法、参数、验证及绘图所需的记录。 |
| `project_level` | 03P 的工作簿经用户全量运行、质量检查和验收后再交付依赖代码。从统一工作簿读取已覆盖数据。未覆盖的独立辅助附件按执行合同 `code_delivery.auxiliary_inputs` 绑定。 |

## 计算并保存每个必答量

从 `Qn-REQ-xx` 查数学定义、返回值、工作表和论文位置。题目同时问逐站峰值、全部峰值时刻和全网总量，就分别计算、返回、组表和写出。证明要求落到推导及论文位置，改变条件才能回答的检验列入 03B。题面规定的答案表按实际行键、列名、单位与显示精度填写。

Python 完整管线用 `answer_sheets` 声明答案表。直接调用 IO 包时先运行 `validate_answer_tables(tables, answer_sheets)`，再用 `write_workbook` 写出。自包含入口及 MATLAB 的 `sheets` 同样要列入实际答案。

在本次求解中一并保存解释、核验、绘图或复现需要的原始粒度。按 `core/workbook_schema.yaml` 选表。优化题存决策、目标分项、约束违反量、裕量、候选可行解、停止状态与迭代轨迹；网络题按节点、边、路径或作业留明细；动态题按对象和时刻保存状态、事件及边界；预测题按样本保存观测、预测、残差和分组。保留拟继续使用的候选池、初始解及重算代价高的中间量。

## 核对本次求解的数值质量

按 `core/numerical_verification_contract.yaml` 全文执行 02 登记的主求解质量标准（Primary Quality Specification，PQS）。按实际问题选择约束、均衡或守恒残差、离散精度、收敛、界与间隙、样本精度，或主预测必需的合法外样本、泄漏、校准和可识别性检查。

每条 `主结果质量门` 记录按 Verification ID 对应判定关系、阈值或容差、阈值来源、实际值和底层证据表。阈值在交付主代码前确定。已批准的 PQS 逐 ID 核对批准身份、指标、判据、阈值、单位和证据表。数值阈值用批准单位，布尔判据按真值核对。更改已绑定的判据、单位或证据表，回 02 重审并重新批准；只调顺序或措辞可沿用批准。逐行检查原始约束和残差，汇总合格也要追查超限行。`离散精度` 和 `收敛诊断` 用 `用于主判定` 指明决定验收的记录。只给汇总指标的检验注明可复核的范围。记录触发停止的实际原因；耗尽时间或迭代次数时，用已证的界或精度说明答案强度。

主解包括取得当前结果所需的网格细化、算法内部多起点或多个随机种子，以及批准方案规定的样本精度。若检验的是换参数、场景、算法、模型结构、随机种子或验证窗口之后结论能否保持，归入主表验收后的深化分析。

## 交付代码并核对返回结果

主入口实现数据检查、模型与求解、质量检查、分项结果、中文工作簿输出和主函数。按 `core/user_execution_contract.yaml#code_delivery` 用一个静态可读的 `RUN_CONFIG` 绑定实际配置、入口与源码依赖，沿用批准的计算规模。显式启用 A2 时按 `core/model_code_conformance_contract.yaml#activation.integration` 绑定。按 `core/code_quality_contract.yaml` 静态检查，注明 MATLAB 原生检查的实际覆盖，交由用户按 `full_fidelity` 运行。

按 `core/user_execution_contract.yaml#result_handoff` 打开本次 `_candidates/<run-id>/问题X求解结果.xlsx`。核对输入和运行配置，并按题面独立列出应出现的对象、单位、时刻、全部并列解及停止证据。未触发事件要有状态与原因。已有完整轨迹而缺汇总时补导出；缺必要状态时重算受影响部分。改变变量含义、目标、约束、处理决定或算法语义时，回 02 更新模型修订、双审与批准，按依赖标记旧结果失效。

验收通过后，主表进入 `问题X求解/`。在框架回填证据位置，冻结主求解入口及其源码依赖。替换工作簿后，重查受影响的结果、图文和后问。题目、用户或拟写的结论要求额外检验，或主结果暴露了可能改变答案的风险时，按 `modules/03_result_analysis.md` 建立检验计划。比较替代模型时看数学结构，比较不同算法时保持原模型。当前证据已回答题目且没有重要遗留风险时，记录无需深化的理由。
