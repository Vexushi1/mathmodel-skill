# HSK Python 数学骨架与工作簿 IO

本目录供已选 Python 数值后端的项目按需复用。实例化前读取 `core/output_contract.yaml#per_question` 确定文件与目录；阶段配置、源码依赖和实际回执读取 `core/user_execution_contract.yaml` 的 `code_delivery`、`code_bundle`、`returned_workbook`。工程检查按 `core/code_quality_contract.yaml`。

## 选择需要的接口

| 接口 | 用途 |
|---|---|
| 包级 `run_primary_pipeline()` | 主求解数学骨架，依次完成数据审计、求解、质量检查和工作簿输出 |
| `result_io.validate_answer_tables()` / `write_workbook()` | 检查必答表并写出实际工作簿 |
| `main_pipeline.run_result_analysis_pipeline()` | 历史内存适配器，不作为当前独立 03B 入口 |
| `main_pipeline.run_pipeline()` | 已退出，调用即报错 |

`PipelineConfig` 只提供数学骨架设置；新交付由实际入口补齐 `RUN_CONFIG`、运行前后输入/源码核对和 `RUN_RECEIPT`。管线只写工作簿，验收与同步流程登记项目状态和框架。旧 `framework_sync_hook` 已移除；`ResultAnalysisResult` 中的回退建议只是返回数据。

## 最小 IO 复制结构

优先使用自包含入口。需要复用 IO 时，在 `问题一求解/` 内保留以下文件：

| 路径 | 内容 |
|---|---|
| `问题一求解.py` | 本问实际入口 |
| `hsk_pipeline/__init__.py` | 仅包说明，不导入 `main_pipeline` |
| `hsk_pipeline/result_io.py` | 工作簿 IO |
| `hsk_pipeline/workbook_validation.py` | IO 使用的实际校验实现 |

使用正常静态导入，把三个辅助源码的项目相对路径和原始 SHA-256 都登记到 `code_dependencies`。若复制本目录原始 `__init__.py`，它会导入 `main_pipeline.py`，后者也要随包交付并登记。用户代码依赖项目内源码和已声明环境，无需修改 `sys.path` 或引用 Skill 安装目录。

IO 使用 `pandas`、`PyYAML` 和 `openpyxl`；完整管线还使用 `numpy`，具体求解器依赖随题目声明。

下例假定 `tables` 已包含实际运行配置、标准表和本题必答表：

```python
from pathlib import Path
from hsk_pipeline.result_io import validate_answer_tables, write_workbook

answer_sheets = ("站点峰值",)
output_path = Path("问题一求解/问题一求解结果.xlsx")
validate_answer_tables(tables, answer_sheets)
write_workbook(output_path, tables, workbook_kind="solution")
```

`write_workbook()` 接收调用方准备的工作表，也接收 `analysis_methods`、`ordinary_experiments` 和 `comparison_plan` 等适用参数。它先校验表，再写同目录临时 XLSX，完整关闭后替换目标；写出失败时保留有效旧文件。回执字段由实际入口构造，writer 不代填运行事实。

## 使用完整主求解骨架

按题目实例化读取、局部变换、特征、求解、约束和质量检查钩子。调用 `run_primary_pipeline(..., answer_sheets=("站点峰值",))` 时，求解钩子应返回同名答案表以及实际 `运行配置`、`核心指标`。数据审计、质量报告、当前状态明细和适用 `执行停止证据` 随本次结果写入 `问题一求解/问题一求解结果.xlsx`。

主质量失败时，管线保存能形成的失败证据并报错。用户返回工作簿后，助手按 `core/user_execution_contract.yaml#result_handoff` 核对实际答案、运行配置与底层质量证据。

配置、回执版本及实例化步骤见 `templates/code/starter/README.md`；按执行合同的 `run_receipt_protocol`、`auxiliary_inputs`、`approved_primary_quality`、`execution_scale` 选择适用路径。运行事实统一写入 `运行配置(项目, 值)`，主质量协议与回执协议分别填写。

## 接续分析与绘图

主工作簿核对后冻结主入口及其依赖，再读取 `modules/03_result_analysis.md` 判断分析是否 `required`。需要时单独交付 `问题一求解/问题一结果深化分析.py`，绑定并读取已核对主簿，继承项目后端和数据事实源，输出同目录 `问题一结果深化分析.xlsx`。`not_required` 记录具体理由，保留已有证据范围，不生成分析代码或工作簿。

结果图按独立的 `plotting.backend` 使用同目录 `q1_plot.py` 或 `q1_plot.m`。正式绘图时读取 `modules/04_figure_evidence.md`，使用当前 Figure Contract 所需真实来源；用到 03B 证据时读取实际分析簿。数值入口不绘制论文结果图，绘图入口不重新求解。

历史平铺导入、旧配置和回执按原合同只读兼容；当前源码依赖使用上述明确的包上下文。旧连跑接口和框架回写钩子保持退出状态。
