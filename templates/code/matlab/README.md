# MATLAB 数值模板

主求解、普通深化和模型对照使用[当前数值入口](../current/README.md)。按批准模型改写方程、求解器、质量判据和结果表，再复制到 `问题一求解/`；其他小问同步改文件名、主函数名和输出路径。

入口首条语句保留静态 `RUN_CONFIG = jsondecode('...');`。登记实际种子、容差、规模、`input_roles`，以及每个 helper 的相对路径和 SHA-256。复制 `hsk_stage_run.m`、[hsk_read_roles.m](hsk_read_roles.m)；对照例另带 [hsk_comparison_fit.m](hsk_comparison_fit.m)。交付检查核对 Code Analyzer 与 MATLAB 实际解析到的依赖。

```text
matlab -batch "cd('C:/项目'); addpath('问题一求解'); q1_solver(struct('model','附件/方程.json'))"
```

每次使用新的 MATLAB 进程。角色可读原始附件、已验预处理表或辅助附件；声明的字段类型、单位、行范围须与实际读取一致。示例主求解为 `a*x=b`，普通深化执行全部系数场景；独立辅助附件通过 `constraints` 角色影响右端项。

按[工作表规范](../../../core/workbook_schema.yaml)保存实际结果、质量行及逐行证据。标识符保留前导零和大整数文本；并列峰时逐条保留，未触发事件填写状态、原因并留空时刻。批准 PQS、执行规模、普通实验或模型比较按各自声明返回实测证据。

运行返回 `_candidates/<run-id>/` 中的工作簿，验收通过后晋升。主结果验收后再交付 `q1_analysis.m`，绑定主簿路径和摘要；对照例从主簿读取二阶 QR 基准，分别实算一阶 QR 与同模型二阶 SVD。示例用 JVM 计算摘要，用原生接口读写 XLSX。

绘图按 [04 图证据](../../../modules/04_figure_evidence.md)另选后端，只读取本图使用的已验结果。
