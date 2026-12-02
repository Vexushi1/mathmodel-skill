# MATLAB 主求解与条件深化模板

本目录用于项目已选 MATLAB 数值后端时的代码实例化。运行基线为 MATLAB R2024b，需要 MATLAB 许可证与 JVM；现有例子使用原生 Excel 写出和 SHA-256，无需额外工具箱，不使用 `-nojvm`。实际模型所需的求解器、工具箱与许可证随交付说明。

实例化前读取 `core/output_contract.yaml#per_question` 确定命名；配置、源码依赖、输入与回执读取 `core/user_execution_contract.yaml` 的 `code_delivery`、`code_bundle`、`returned_workbook`。工作表按 `core/workbook_schema.yaml`，工程检查按 `core/code_quality_contract.yaml`。

## 实例化步骤

1. 从框架恢复当前模型、双审和用户批准，按 `modules/03_solve_validate.md` 交付主入口。把 `q1_solver.m` 放入 `问题一求解/`；其他小问相应改为 `q2_solver` 等，主函数名与文件名保持一致。
2. `q1_solver.m` 演示 `a*x=b`，`q1_analysis.m` 演示系数敏感性。按题目同时替换数学结构、变量、求解器、输入、PQS 和结果字段。代码通过自身位置找到项目根，默认用 local functions 保持自包含。
3. 主函数首条语句为唯一、静态可读的 `RUN_CONFIG = jsondecode('...');`，使用 JSON 字面量。配置驱动实际种子、容差、求解范围和输出位置；直接求解例子采用 `iteration_or_time_limit=direct`，分析例子执行全部声明场景。
4. 按需求编号把必答量加入 `sheets`，再调用 `write_workbook`。例如逐站峰值表同时保存站点、峰值及全部并列峰时；未触发事件保留状态、原因和空时刻。单位、对象键与字段对应框架中的输出要求。
5. 助手检查并交付代码，用户运行后返回工作簿；助手按 `core/user_execution_contract.yaml#result_handoff` 核对实际答案与数值证据。

主工作簿验收后冻结主入口及其依赖，按 `modules/03_result_analysis.md` 执行 Analysis Necessity Gate。`required` 时才实例化独立 `q1_analysis.m`，绑定 `primary_workbook_sha256` 并输出分析工作簿；`not_required` 记录理由，不生成分析文件，也不据此声称稳健性已验证。

普通分析例子在静态 `RUN_CONFIG.ordinary_experiments` 中登记两个检验 ID，记录每个系数对应的解、相对基准的绝对偏离及主张处置。换题时同步更新目标、主张、计算与判据，按执行合同 `ordinary_analysis_experiments` 逐项保留真实观测。

## 配置、输入与回执

两个普通入口默认使用回执 `1.1.0`。按执行合同 `code_delivery` 的下列条款实例化扩展：

| 条件 | 采用的路径 |
|---|---|
| 统一预处理之后需要独立辅助附件 | `auxiliary_inputs`，回执 `1.2.0`；附件应进入实际模型计算 |
| 无独立辅助附件的主求解绑定已批准 PQS | `approved_primary_quality`，回执 `1.3.0`；质量行填写批准项的 `单位` |
| 显式记录正式执行规模 | `execution_scale`，回执 `1.4.0`；按实际唯一重复/场景回写 `actual_scale_count` |

原例的 1.4 路径只实现各自固定计划：主求解一次实算写入 `重复试验结果`，分析的真实系数场景写入 `场景压力测试`。其他计划同步实例化求解过程和证据表；自适应主求解使用绑定数值 PQS 的 `执行停止证据`。协议组合和字段保持合同定义。

数据身份按 `code_delivery.data_identity_mode`：`not_needed/question_local` 使用实际输入的组合摘要；`project_level` 的 `data_paths` 只含已验收预处理 XLSX，保留其普通文件摘要，覆盖的共享原始源不再读取。微型例子的预处理工作簿读取 `模型输入` 表中的 `coefficient`、`right_hand_side`、`sensitivity_coefficients`，最后一项为 JSON 数组；换题时改成实际字段。

入口保留原始源码摘要和包含 helper 的 bundle 摘要。独立 helper 登记项目相对路径与摘要，并核对 MATLAB 实际解析位置。运行前绑定输入和源码，写出前再次核对；analysis 另核对已验收主簿。完整摘要算法按 `code_bundle` 实现。

实际 `RUN_RECEIPT` 写入既有 `运行配置(项目, 值)`，记录所选协议、运行设置和停止事实；不创建独立回执 JSON/YAML，不回写项目状态。

## 用户运行

每次正式运行使用新的 MATLAB `-batch` 进程，代码修改后重新启动。路径替换为实际交付位置：

```text
matlab -batch "cd('C:/项目/问题一求解'); q1_solver"
```

主工作簿已验收、分析 `required` 且代码已交付后，再单独运行：

```text
matlab -batch "cd('C:/项目/问题一求解'); q1_analysis"
```

新进程确保使用本次源码并重新初始化运行状态；旧 GUI 会话或 `clear/rehash` 不能代替这一执行边界。

## 工作簿输出

原生 writer 保留中文工作表、表头和记录键，支持有限实数、logical 与文本。名称与记录键合法且唯一；合同允许缺失的字段显式留空，保留对应记录；含前导零或超出精确整数范围的标识符按文本写出。

先写同目录临时 XLSX，成功后替换正式文件，失败时保留有效旧文件。主质量未通过时保存实际失败表并报错；无法形成合法工作簿的准备或求解错误保留真实诊断。返回工作簿继续接受回执、Schema 与数值证据核对。

## 两类比较示例

`analysis_comparison_example.m` 与 `hsk_comparison_fit.m` 演示真实 QR/SVD 多模型和同模型多算法比较。实例化为本问 `qX_analysis.m`，复制并登记实际 helper；正式 analysis 读取已验收二阶 QR 基准，计算一阶 QR 和二阶 SVD。primary 分支供维护 fixture 使用。

按 Module 03B 完成比较范围批准和计划，替换输入、共同评价及判据。多模型表使用冻结留出点，多算法表使用全部声明评价点，保留真实差异、残差、版本、停止原因和负结果。专用比较按 `core/user_execution_contract.yaml#analysis_comparison` 绑定配置与回执中的协议、计划摘要；现有比较使用合同支持的 `1.1/1.2` 回执路径。

## 绘图与兼容

数值求解与绘图后端独立。正式绘图时读取 `modules/04_figure_evidence.md`，按项目 `plotting.backend` 使用 `templates/plot/python/` 或 `templates/matlab/`，交付同目录 `qX_plot.py` 或 `qX_plot.m`。数值入口保存结果和证据，绘图入口读取当前 Figure Contract 允许的真实来源，不重新求解。

历史逐阶段后端按执行合同只读接续；当前项目各问主求解和深化分析使用同一项目数值后端。静态检查、原生 Code Analyzer 覆盖、实际 MATLAB 运行及数值验收分别报告。
