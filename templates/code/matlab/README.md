# MATLAB 主求解与深化模板

当前项目按[数值阶段示例](../current/README.md)交付与验收。下列版本示例供固定旧项目回放。

项目选定 MATLAB 数值后端后，从 [03A](../../../modules/03_solve_validate.md) 恢复本问批准模型、输入和主计算质量规范（PQS）。原例在 MATLAB R2024b 使用 JVM 计算 SHA-256、用原生接口写 XLSX；交付时写明本题实际使用的工具箱、求解器和许可证。

## 生成主入口

1. 将 `q1_solver.m` 放在 `问题一求解/`。换小问时一并改文件名与主函数名。原例求 `a*x=b`，须替换输入、变量、数学结构、质量判据和输出，并按[工作表规范](../../../core/workbook_schema.yaml)保存真实结果。
2. 主函数首条语句写唯一的静态 JSON 字面量 `RUN_CONFIG = jsondecode('...');`。程序按它取种子、容差、求解范围和输出位置。直接求解例子的 `iteration_or_time_limit` 为 `direct`。
3. 从脚本位置找到项目根。优先使用局部函数；独立 helper 逐份登记项目相对路径和源码摘要，并核对 MATLAB 实际解析到的文件。按执行合同的 `code_bundle` 绑定入口和依赖。运行前核对输入与源码，写簿前重核；深化阶段另核主簿。
4. 按需求编号将答案表加到 `sheets` 后再调用 `write_workbook`。逐站峰值保留站点、峰值、全部并列时刻；未触发事件保留状态和原因，时刻留空。主簿保留实际质量检查与逐行证据。

助手按[代码质量要求](../../../core/code_quality_contract.yaml)静态检查后交付。用户每次用新的 MATLAB 进程运行入口，代码改动后重新启动。将命令中的路径换为实际目录。

```text
matlab -batch "cd('C:/项目/问题一求解'); q1_solver"
```

## 配置输入、规模与回执

默认主求解和普通分析均用回执 `1.1.0`。按[用户执行合同](../../../core/user_execution_contract.yaml)的 `code_delivery` 选择扩展。

| 条件 | 入口与实表要对应的内容 |
|---|---|
| 项目级预处理后还需独立辅助附件 | `1.2.0 / auxiliary_inputs`。将附件绑定并用于实际计算。 |
| 无独立辅助附件，主求解绑定批准 PQS | `1.3.0 / approved_primary_quality`。质量行填写批准项单位。 |
| 显式记录执行规模 | `1.4.0 / execution_scale`。按实算的独立重复或场景写 `actual_scale_count`；可以绑定批准 PQS。 |

`not_needed`、`question_local` 对实际输入取组合摘要。`project_level` 的 `data_paths` 只填已验预处理 XLSX，取该文件自身摘要。原例从 `模型输入` 读 `coefficient`、`right_hand_side` 和 JSON 数组 `sensitivity_coefficients`；换题时使用本题实际工作表和字段。

用 `1.4.0` 时，主例将一次实算写入 `重复试验结果`，分析例将各个系数场景写入 `场景压力测试`。换成其他规模计划时同步改计算过程与明细表。自适应主求解还要给出与数值 PQS 对应的 `执行停止证据`。回执版本、求解设置和实际停止事实写入 `运行配置(项目, 值)`。

## 返回工作簿

用本题真实的中文表名、表头和唯一记录键。writer 接受有限实数、logical 和文本。合同允许缺失时留空该字段并保留记录。含前导零或超出精确整数范围的标识符用文本。

先写同目录临时 XLSX，关闭成功后替换正式文件。主质量失败时写出能形成的失败表并报错；无法形成合法工作簿时保留准备或求解阶段的诊断。助手按执行合同的 `result_handoff` 核对用户返回的工作簿、回执与数值证据。

## 需要深化时另建入口

主簿核对后冻结主入口和依赖，按 [03B](../../../modules/03_result_analysis.md) 判断。选 `not_required` 时记录理由和已有证据范围。选 `required` 时另建 `q1_analysis.m`，绑定 `primary_workbook_sha256`，用户单独运行。

```text
matlab -batch "cd('C:/项目/问题一求解'); q1_analysis"
```

原例在 `RUN_CONFIG.ordinary_experiments` 登记检验 ID，逐个改变系数，输出各解、与基准的绝对偏离，以及主张处置。换题时同时改目标、计算与判据，按每个实验保存实际观测。

比较用 `analysis_comparison_example.m` 和 `hsk_comparison_fit.m`。按 03B 批准范围、冻结共同评价和判据，复制为 `qX_analysis.m`，登记 helper、比较协议与计划摘要。正式 analysis 从已验主簿读二阶 QR 基准，一阶 QR 用冻结留出点评价，同模型的二阶 SVD 用全部声明评价点。保存差异、残差、版本、停止原因和负结果。示例的 primary 分支供测试准备基准。专用比较沿用合同支持的 `1.1/1.2` 回执。

绘图后端独立选择。按 [04](../../../modules/04_figure_evidence.md) 和本项目的 [MATLAB](../../matlab/README.md) 或 [Python](../../plot/python/README.md) 绘图接口，从本图用到的已验结果制图。
