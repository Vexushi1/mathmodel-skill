# 03P 项目级数据预处理

先读 `core/global_preprocessing_contract.yaml` 全文，再读《模型论文框架.md》的全局数据协议、本问输入和跨问依赖。02 在比较模型路线后、形成待审模型前确定 `preprocessing_decision`。按 `core/model_approval_contract.yaml#human_approval` 核对当前模型的双审与用户批准，再交付代码。

## 确定在哪处理数据

| 已确定的处理范围 | 执行位置和输入 |
|---|---|
| `not_needed` | 在主求解读取原始附件，核对字段、单位、索引和数值有效性。 |
| `question_local` | 在本问主求解读取附件，执行已批准的局部变换，方法、参数、验证和绘图底层数据随本问结果落表。 |
| `project_level` | 进入本模块，按批准的公共口径建立统一工作簿，供依赖它的小问读取。 |

多问共享数据时先核对各问是否需要统一口径。用户明确要求合成总表，且原观测值应保留，可采用 `project_level + structural`。只有项目级处理建立 `数据预处理/`。

## 执行批准的处理

在 `数据预处理/数据预处理.py` 中按 `preprocessing_decision.operations` 处理原始附件，保留原件。每项操作说明五件事：查出了什么问题、会影响哪个模型输入、为何选用这个方法和参数、会损失什么信息、用什么结果验证。预测填补只用于经论证的数据缺口；题目要求的预测答案由模型求解。

| 实际操作 | 验证与记录 |
|---|---|
| 换算单位、修正坐标或对齐时间 | 写出映射及参数，如 $x'=ax+b$，核对单位、主键唯一性与对齐后的索引。 |
| 标准化 | 按允许的训练子集计算均值和标准差，验证集复用这两个值。核对处理前后的尺度和分布。 |
| 插值填补 | 说明插值依据、端点条件和可接受的最大缺口。掩蔽已有观测后还原，按缺口长度检查误差。 |

滤波、异常处理和重采样按合同 `paper_evidence_contract.depth_by_operation` 选择检验。地震资料按 `seismic_guidance` 查对应对象。数学命题给出成立依据，经验方法保留统计或物理验证。

按 `core/code_quality_contract.yaml` 和 `core/user_execution_contract.yaml` 静态检查脚本，交付代码及运行方法，记为 `awaiting_user_preprocessing`。用户按 `full_fidelity` 运行，返回 `_candidates/<run-id>/数据预处理结果.xlsx`。

## 验收统一工作簿

按 `core/user_execution_contract.yaml#result_handoff` 打开实际工作簿。对照批准操作，逐项核对源数据与脚本身份、参数依据、对象键、单位、处理前后记录、误差及质量判据。`绘图数据索引` 的表名与字段要能定位同一条有效观测；数值零和布尔假都是可用记录。

验收通过后，工作簿进入 `数据预处理/数据预处理结果.xlsx`。把数据口径、质量结论和依赖小问回填框架与 State。在 `state.preprocessing.covered_raw_sources` 登记实际被统一表替代的来源，主求解和深化从已验工作簿读取这部分数据。按执行合同 `current_receipt.stage_evidence.input_roles` 登记独立辅助附件，核对实际读入的文件。

## 交接图表和论文

进入 04 时，按 `modules/04_figure_evidence.md` 及预处理合同 `preprocessing_figure_contract`，用绘图后端对应的 `data_process.py` 或 `data_process.m` 从已验表取数，至少用一张图说明原问题或处理效果。例如用掩蔽误差说明在哪些缺口长度上插值可用。公共处理写入论文共享章节，各问引用同一口径。局部处理写入本问。

公共来源、参数、处理方法、覆盖范围或已验工作簿改变时，重新验收受影响部分，按 `core/state_transition_contract.yaml` 更新实际依赖。只改图形样式时复核成图和引用。
