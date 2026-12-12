# 数值阶段示例

按批准的方程和证据需求改写入口。项目级预处理用 `preprocessing.py`。主求解、普通深化和模型对照分别用 `q1_solver`、`q1_analysis`、`analysis_comparison`（MATLAB 为 `analysis_comparison_example.m`）。主结果验收后，把实际工作簿路径和验收摘要填入深化配置。对照还需冻结的计划摘要。

Python 把 `stage_run.py`、[role_inputs.py](../hsk_pipeline/role_inputs.py) 及入口复制到本阶段目录。MATLAB 复制 `hsk_stage_run.m` 和 [hsk_read_roles.m](../matlab/hsk_read_roles.m)。对照例另需 [comparison_numerics.py](../starter/comparison_numerics.py) 或 [hsk_comparison_fit.m](../matlab/hsk_comparison_fit.m)。按正式名称将入口放进标准阶段目录，将每个 helper 的项目相对路径和真实 SHA-256 填进 `code_dependencies`。

在 `input_roles` 列出本阶段用到的角色和读法，运行时将角色指向本机附件。复现包可用角色的 `acquisition` 写明获取方法，已获分发许可的附件可设 `distributable: true`。示例在项目根目录运行。

```sh
python "数据预处理/数据预处理.py" --input samples="附件/称重.csv"
python "问题一求解/问题一求解.py" --input model="附件/方程.json"
```

MATLAB 将阶段目录加入路径，在新的 `-batch` 会话调用 `q1_solver(struct('model','附件/方程.json'))`。返回 `_candidates/<run-id>/` 下本次生成的工作簿。验收通过后晋升到正式目录。

只复制入口、helpers 和附件即可独立运行；已有项目使用 `project.evidence_format: 2.0.0` 的 State。旧项目沿用其固定提交。
