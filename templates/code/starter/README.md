# Python 模型函数骨架

`classification.py`、`evaluation.py`、`optimization.py`、`prediction.py`、`simulation.py` 提供各题型的清洗、特征、求解和质量检查函数。按批准模型实现这些函数，并保留本次计算产生的决策、状态、残差、轨迹及必答表。

运行入口使用[当前数值示例](../current/README.md)：预处理、主求解、普通深化与模型对照共用当前回执、角色输入和候选工作簿。复制入口与实际依赖到标准阶段目录，将相对路径和 SHA-256 填入 `code_dependencies`。复用完整工作簿组件时，按 [Python 工作簿接口](../hsk_pipeline/README.md)复制依赖闭包。

```sh
python "问题一求解/问题一求解.py" --input model="附件/方程.json"
```

按[工作表规范](../../../core/workbook_schema.yaml)将需求编号对应到返回值和表中记录。峰值并列时保留全部时刻；未触发事件保留状态与原因。质量行记录实际值、判据、阈值来源和证据表，回执记录本次求解设置与停止事实。

主结果验收后，按 [03B](../../../modules/03_result_analysis.md)决定深化需求。需要深化时另交付 `问题一结果深化分析.py`，绑定主簿路径和摘要，先登记目标、检验 ID 与判据，再返回实际观测和主张处置。

模型对照使用当前 `analysis_comparison.py` 和本目录的 [comparison_numerics.py](comparison_numerics.py)。冻结比较计划后，从已验主簿读取二阶 QR 基准，分别计算一阶 QR 留出预测和同模型二阶 SVD，保存差异、残差、版本及停止原因。

绘图按 [04 图证据](../../../modules/04_figure_evidence.md)另选后端，只读取本图使用的已验结果。
