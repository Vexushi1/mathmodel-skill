# Module 03P：项目级数据预处理与证据交接

本模块执行已批准的 `project_level` 处理。进入前读齐 `core/global_preprocessing_contract.yaml` 完整原文；下文节名均指向该合同。再从当前 `模型论文框架.md` 读取全局数据协议、`preprocessing_decision`、相关小问依赖和模型输入要求。

## 0. 确认进入条件

Module 02 在数据审计和模型路线比较后、`proposed_model_spec` 与独立双审前锁定 `preprocessing_decision`。按 `decision_gate`、`activation` 和 `workflow_position` 分流：

| 判定 | 下一步 |
|---|---|
| `not_needed` | 直接进入主求解，读取原始数据并做非破坏性检查 |
| `question_local` | 直接进入主求解，由本问实现已定义的局部变换 |
| `project_level` | 当前模型完成独立双审和明确用户批准后，进入本模块 |

共享数据只触发统一口径审计。用户明确要求统一总表且无需改变观测值时，可采用 `project_level + structural`。前两种判定不建立项目级预处理目录；局部处理按 `question_local` 和 `paper_evidence_contract` 保存本问证据。

当前模型的批准与接续按 `core/model_approval_contract.yaml#human_approval` 核对。

## 1. 落实批准方案

按 `judgment_framework`、`operation_gate` 和 `method_selection` 核对本次操作。五问门逐项回答：问题是否存在、不处理影响什么、为什么选当前方法和参数、会损失什么信息、如何验证。缺失、插值和预测填补按 `missing_data_policy`、`prediction_boundary` 选择；题目要求预测的最终答案留在核心模型中求解。

项目文件按 `core/output_contract.yaml#global_preprocessing` 建立：

| 文件 | 本阶段职责 |
|---|---|
| `数据预处理/数据预处理.py` | 用 Python 执行已批准的公共处理，保留原始附件 |
| `数据预处理/数据预处理结果.xlsx` | 保存统一数据、方法、验证与处理前后证据 |
| `数据预处理/data_process.py` 或 `data_process.m` | 按 `plotting.backend` 在后续 Figure Evidence 阶段生成证据图 |

依据 `preprocessing_script` 编写数值脚本，只执行 `preprocessing_decision.operations`。将实际被统一工作簿替代的原始路径登记到 `state.preprocessing.covered_raw_sources`，并按 `workbook` 保存实际运行配置、数据与脚本身份、参数依据和质量检查结果。

处理前后、诊断和验证的底层数据在本阶段落表，供后续绘图直接读取。数值脚本不承担论文绘图；绘图入口不重新清洗、填补、滤波或估计参数。

交付前读取 `core/code_quality_contract.yaml` 与 `core/user_execution_contract.yaml` 的适用原文，完成静态检查，交付完整代码和运行说明，进入 `awaiting_user_preprocessing`。用户按 `full_fidelity` 执行并返回工作簿。

## 2. 数学方法与验证示例

按 `paper_evidence_contract` 保存“问题证据—数学方法—参数依据—验证与误差—模型接口”。每项实质变换保留处理前后证据及信息损失或偏差说明。以下示例用于表达实际采用的方法。

### 2.1 确定性结构处理

单位换算、坐标修正、主键或时间对齐可写成映射：

$$
\tilde{x}_i = a x_i+b,
\qquad
\tilde{t}_k = \mathcal{A}(t_k).
$$

说明参数与映射含义，核对单位、索引、主键唯一性和坐标一致性。

### 2.2 标准化与统计变换

例如采用训练子集的均值与标准差：

$$
z_i=\frac{x_i-\mu_{\mathrm{train}}}{\sigma_{\mathrm{train}}}.
$$

参数从允许的数据子集估计，验证数据沿用这些参数；比较处理前后的尺度、分布、残差或数值条件。

### 2.3 插值与缺失填补

局部线性插值可表示为：

$$
\hat{x}(t)=x(t_0)+\frac{t-t_0}{t_1-t_0}\,[x(t_1)-x(t_0)].
$$

说明局部线性依据、边界条件和最大缺口长度，用人工掩蔽已知值后的恢复误差验证。其他填补方法给出实际估计目标或模型定义、特征集合和验证结果。

滤波、重采样、异常处理等按 `paper_evidence_contract.depth_by_operation` 准备相应数学与验证证据。形式证明用于实际可证明的命题；经验型处理使用统计或物理验证。

## 3. 验收工作簿并交接主求解

用户返回工作簿后，按 `core/user_execution_contract.yaml#result_handoff` 打开实际文件核对，并执行 `workbook` 定义的字段与质量要求：

1. 对照批准操作检查方法、参数、输入输出对象、单位与索引，确认各项预处理质量检查通过。
2. 核对方法证据、处理前后对比和验证数据与实际执行一致。`绘图数据索引` 指向有真实记录的数据表，所列字段能在同一记录中取到有效观测；零和逻辑假值也是有效观测。
3. 将工作簿位置、数据口径、质量结论和相关小问依赖回填现有框架与 State，再进入依赖该数据的主求解。

交接按 `source_policy` 和 `downstream_contract`：统一工作簿替代 `state.preprocessing.covered_raw_sources` 列出的原始源，下游从工作簿读取这部分数据。未覆盖的独立辅助附件可按题意读取，并按 `core/user_execution_contract.yaml#code_delivery.auxiliary_inputs` 绑定实际输入身份。

## 4. 完成图表与论文证据

主结果及按需深化分析核对后，进入 Figure Evidence 阶段。先读取 `modules/04_figure_evidence.md` 和适用绘图资源，再按 `preprocessing_figure_contract` 生成、实际查看并核对所选 `data_process.py` 或 `data_process.m` 的图。

图直接使用工作簿中保存的处理前后、诊断和验证数据，至少一张回答处理必要性或有效性。按实际操作检查恢复误差、有效信息保留、网格/索引修复或异常处理边界；图组围绕证据组织。图的样式、文件名与导出方式沿用该合同。

论文按 `paper_evidence_contract` 设置公共预处理章节或节，写明方法、公式、验证、图证据和下游模型接口；各问引用统一口径。`question_local` 的方法与图证据写入本问。

## 5. 口径变更与领域应用

公共处理、参数、源数据、覆盖范围或统一工作簿变化时，回到本阶段，并按 `semantic_governance` 与 `core/state_transition_contract.yaml` 更新实际依赖。图形样式改变而数据与结论不变时，更新图表和论文记录，保留主数值结果。

地震数据取读 `seismic_guidance`，按实际对象选择专项审计与处理；其他领域从本题数据和模型要求确定检查项。
