# Python 工作簿接口与主求解管线

如只需校验并写工作簿，复制下列 IO 文件。需要串起数据审计、求解和质量检查时，用完整的 `run_primary_pipeline()`。入口路径、运行配置与回执见 [Python 主求解模板](../starter/README.md)。

## 只复制工作簿 IO

在 `问题一求解/` 内放本问入口和三份辅助源码。使用正常的包导入，把三份文件的项目相对路径和原始 SHA-256 登记到入口的 `code_dependencies`。

| 文件 | 复制内容 |
|---|---|
| `hsk_pipeline/__init__.py` | 只保留包说明。若使用仓库原文件，它会导入 `main_pipeline.py`，须将该文件一并复制并登记。 |
| `hsk_pipeline/result_io.py` | 校验必答表并写工作簿 |
| `hsk_pipeline/workbook_validation.py` | IO 调用的工作表校验 |

IO 依赖 pandas、PyYAML、openpyxl。以下片段从项目根目录运行，`tables` 由本次求解生成，含运行配置、通用表和本题必答表。

```python
from pathlib import Path
from hsk_pipeline.result_io import validate_answer_tables, write_workbook

answer_sheets = ("站点峰值",)
output_path = Path("问题一求解/问题一求解结果.xlsx")
validate_answer_tables(tables, answer_sheets)
write_workbook(output_path, tables, workbook_kind="solution")
```

按实验传入 `analysis_methods`、`ordinary_experiments` 或 `comparison_plan`。writer 校验各表，写入同目录临时文件，成功关闭后替换目标；失败时保留有效旧文件。实际回执由入口生成并写入 `运行配置(项目, 值)`。

## 使用主求解管线

完整包还依赖 NumPy。按本题实例化 `PipelineConfig` 和读取、变换、特征、求解、约束、质量检查钩子。向 `run_primary_pipeline(..., answer_sheets=("站点峰值",))` 声明必答表，求解钩子返回同名数据、`运行配置` 和 `核心指标`。保存数据审计、质量报告、状态明细和适用的 `执行停止证据`。主质量失败时保存可形成的失败证据并报错。

管线负责工作簿。用户返回实际主簿，按[结果交接](../../../core/user_execution_contract.yaml)核对后由验收与同步入口更新框架。需要深化时再按 [03B](../../../modules/03_result_analysis.md) 交付独立的 `问题一结果深化分析.py`，绑定主簿，返回 `问题一结果深化分析.xlsx`。绘图从 [04](../../../modules/04_figure_evidence.md) 读取本图需要的证据。
