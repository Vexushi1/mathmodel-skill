# Python 工作簿接口与主求解管线

入口放在 `问题一求解/`，先创建 [StageRun](../current/README.md)，再读取角色输入、运行数学钩子并返回候选。复制实际使用的辅助源码，将项目相对路径和 SHA-256 登记到 `code_dependencies`。

## 复制工作簿 IO

除入口、`stage_run.py`、`role_inputs.py` 外，复制下列文件。IO 依赖 pandas、PyYAML 和 openpyxl。

| 文件 | 作用 |
|---|---|
| `hsk_pipeline/__init__.py` | 仅使用 IO 时只保留包说明；使用原文件时一并复制 `main_pipeline.py` |
| `hsk_pipeline/result_io.py` | 校验并序列化工作簿 |
| `hsk_pipeline/workbook_validation.py` | 工作表检查 |

`tables` 由本次求解生成，包含当前运行回执、质量证据和必答表。将 writer 作为 `StageRun.write` 的序列化函数：

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from hsk_pipeline.result_io import validate_answer_tables, write_workbook


def serialize_workbook(tables):
    validate_answer_tables(tables, ("站点峰值",))
    with TemporaryDirectory() as folder:
        output = Path(folder) / "result.xlsx"
        write_workbook(output, tables, workbook_kind="solution")
        return output.read_bytes()


candidate = run.write(tables, serializer=serialize_workbook)
```

按实际分析传入 `analysis_methods`、`ordinary_experiments` 或 `comparison_plan`。`StageRun` 核对当前项目格式、源码和实读输入，将字节保存到新的 `_candidates/<run-id>/`。

## 使用主求解管线

完整包还依赖 NumPy。按[题型骨架](../starter/README.md)实现读取、变换、特征、求解、约束和质量检查钩子。调用 `run_primary_pipeline(config, run=run, ...)`，通过 `answer_sheets` 声明必答表。

求解钩子返回 `核心指标`、本题结果表和 `运行配置(项目, 值)`。运行配置仅记录本次实际的 `actual_stop_reason`、`repetitions_or_scenarios`、`solver_version` 三项；管线用 `StageRun` 补齐运行身份、源码、输入和求解设置。质量行记录实际值、判据、阈值来源及证据表。保留并列值、未触发事件、状态明细和适用的停止证据。

主质量失败时保存可形成的候选证据并报错。按[结果交接](../../../core/user_execution_contract.yaml)验收候选，晋升到 `问题一求解/问题一求解结果.xlsx` 后同步 State 与框架。按 [03B](../../../modules/03_result_analysis.md)判定需要结果深化分析时，另交付 `问题一求解/问题一结果深化分析.py`，读取已验主簿并返回分析候选。绘图按 [04](../../../modules/04_figure_evidence.md)取所需证据。
