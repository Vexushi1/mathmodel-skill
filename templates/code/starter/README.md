# Python 主求解与深化模板

当前项目按[数值阶段示例](../current/README.md)交付与验收。下列版本示例供固定旧项目回放。

项目选定 Python 后，从已双审且获批的本问模型开始。按 [03A 主求解](../../../modules/03_solve_validate.md) 核对预处理决定与已批准的主计算质量规范（PQS）。

## 生成本问主入口

1. 按题型选 `classification.py`、`evaluation.py`、`optimization.py`、`prediction.py` 或 `simulation.py`，复制为 `问题一求解/问题一求解.py`。其他小问按[每问目录](../../../core/output_contract.yaml)命名。替换示例中的输入、数学结构、求解器和输出。
2. 在入口定义一个可静态读取的顶层字典 `RUN_CONFIG`。设 `stage="primary"`、`solver_backend="python"`，填实际种子、容差、计算规模、输入和输出位置。自包含入口可直接交付；复用工作簿组件时，按 [Python 工作簿接口](../hsk_pipeline/README.md) 复制并登记实际依赖。
3. 按需求编号追到返回值和[工作表字段](../../../core/workbook_schema.yaml)。用 `answer_sheets=("站点峰值",)` 声明必答表，直接调用 IO 时先用 `validate_answer_tables` 校验。同一站峰值出现两次就保留两个时刻；未触发的事件记录状态、原因，时刻留空。按 PQS 保存本次计算的决策、状态、约束、轨迹或残差，以及适用的停止证据和质量判据。
4. 补齐运行配置和回执。运行前绑定实际输入与源码，写簿前重核；将实际生成的 `RUN_RECEIPT` 写入 `运行配置(项目, 值)`。按[代码质量要求](../../../core/code_quality_contract.yaml)静态检查后交付，用户在项目根目录运行，再按[执行合同](../../../core/user_execution_contract.yaml)的 `result_handoff` 核对返回的 `问题一求解结果.xlsx`。

```text
python "问题一求解/问题一求解.py"
```

## 选择运行回执

按[代码交付合同](../../../core/user_execution_contract.yaml)选用与本次运行匹配的字段。质量协议另按已批准 PQS 填写。每个独立 helper 的项目相对路径和原始 SHA-256 写入 `code_dependencies`；入口自身由入口哈希绑定。

| 本次运行 | 回执及对应条款 |
|---|---|
| 常规主求解或深化 | `1.1.0`，`run_receipt_protocol` |
| 在已验统一预处理簿外还需独立辅助附件 | `1.2.0`，`auxiliary_inputs` |
| 无独立辅助附件，主求解绑定批准的 PQS | `1.3.0`，`approved_primary_quality` |
| 声明正式执行规模 | `1.4.0`，`execution_scale`，可与已批准 PQS 一同绑定 |

`project_level` 取已验预处理 XLSX 的文件摘要，`not_needed` 和 `question_local` 对实际输入取组合摘要。回执中的求解器版本、平台、停止原因取自本次运行。项目级 Python 预处理使用其独立的 `1.0.0` 回执。

## 单独运行深化分析

主工作簿验收后冻结主入口及依赖，按 [03B 深化分析](../../../modules/03_result_analysis.md) 判断哪些结论还需要证据。

- `not_required` 时填写 `result_analysis_requirement_reason`，沿用已验主结果的证据范围。
- `required` 时另建 `问题一结果深化分析.py`，沿用项目数值后端，设 `stage="analysis"`，读取并绑定已验主簿的 `primary_workbook_sha256`。先登记检验 ID、目标主张和判据，再按观测填写 `support/modify/reject`。

参数敏感性可从 `q1_analysis.py` 开始。它在回执 `1.1.0` 下逐个改变方程 `a*x=b` 的系数，输出各解及相对基准的绝对偏离。换题时将 `RUN_CONFIG.ordinary_experiments` 和实际计算一同改为本题的实验。交付后由用户运行，返回同目录的 `问题一结果深化分析.xlsx`。

```text
python "问题一求解/问题一结果深化分析.py"
```

跨模型或同模型多算法比较用 `analysis_comparison.py` 和 `comparison_numerics.py`。先按 03B 批准范围并冻结计划，再登记 helper、协议和计划摘要。示例从已验主簿读二阶 QR 基准，一阶 QR 对照使用冻结留出点，同模型二阶 SVD 用全部声明评价点。按各自评价集保存差异、残差、版本和停止原因。正式分析使用 analysis 分支；示例的 primary 分支为测试准备基准。协议组合见[专用比较](../../../core/user_execution_contract.yaml)。

绘图使用独立选定的后端。按 [04 图证据](../../../modules/04_figure_evidence.md) 在本问目录交付 `q1_plot.py` 或 `q1_plot.m`，只读取本图实际使用的已验工作簿。
