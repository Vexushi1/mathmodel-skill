# 03P 项目级数据预处理

按 `core/global_preprocessing_contract.yaml` 核对《模型论文框架.md》中的数据来源、本问输入和跨问依赖。02 选定路线后，把处理范围和操作列入待审模型。按 `core/model_approval_contract.yaml#human_approval` 核对双审与用户批准，再交付代码。

## 确定在哪处理数据

| 已确定的处理范围 | 执行位置和输入 |
|---|---|
| `not_needed` | 主求解直接读原件，核对字段、单位、主键、时空粒度和数值有效性。 |
| `question_local` | 在本问主求解读取附件，执行已批准的局部变换，方法、参数、验证和绘图底层数据随本问结果落表。 |
| `project_level` | 进入本模块，按批准的公共口径建立统一工作簿，供依赖它的小问读取。 |

多问共享数据时先核对各问是否需要统一口径。用户明确要求合成总表，且原观测值应保留，可采用 `project_level + structural`。只有项目级处理建立 `数据预处理/`。

## 执行批准的处理

保留原件，用 `数据预处理/数据预处理.py` 执行 `preprocessing_decision.operations`。逐项说明数据问题、影响、方法和参数依据、信息损失及验证结果。题目要求估计的缺失量留给对应问求解。

| 实际操作 | 验证与记录 |
|---|---|
| 换算单位、修正坐标或对齐时间 | 写出映射及参数，如 $x'=ax+b$，核对单位、主键唯一性与对齐后的索引。 |
| 标准化 | 按允许的训练子集计算均值和标准差，验证集复用这两个值。核对处理前后的尺度和分布。 |
| 缺失处理 | 按 `missing_data_policy` 区分实测、遮蔽和估计。按用途选方法，核对误差、峰值与事件偏移。 |

滤波、异常处理和重采样按合同 `paper_evidence_contract.depth_by_operation` 选择检验。地震资料按 `seismic_guidance` 查对应对象。数学命题给出成立依据，经验方法保留统计或物理验证。

按 `core/code_quality_contract.yaml` 和 `core/user_execution_contract.yaml` 静态检查脚本，交付代码及运行方法，记为 `awaiting_user_preprocessing`。用户按 `full_fidelity` 运行，返回 `_candidates/<run-id>/数据预处理结果.xlsx`。

## 验收统一工作簿

按 `core/user_execution_contract.yaml#result_handoff` 打开实际工作簿。对照批准操作，逐项核对源数据与脚本身份、参数依据、对象键、单位、处理前后记录、误差及质量判据。`绘图数据索引` 的表名与字段要能定位同一条有效观测；数值零和布尔假都是可用记录。

通过后将结果写入 `数据预处理/数据预处理结果.xlsx`，在框架与 State 记录口径、质量结论和依赖小问。按 `current_receipt.stage_evidence.input_roles` 核对实读文件。`state.preprocessing.covered_raw_sources` 中的来源由公共簿替代，其他附件按各问实际需要读取。

## 交接图表和论文

04 用 `data_process.py` 或 `data_process.m` 从已验表取数，按 `preprocessing_figure_contract` 展示处理效果。公共处理在共享章节写清依据、前后变化和验证结果，各问直接引用。局部处理随本问写，按需配图。

公共来源、参数、处理方法、覆盖范围或已验工作簿改变时，重新验收受影响部分，按 `core/state_transition_contract.yaml` 更新实际依赖。只改图形样式时复核成图和引用。
