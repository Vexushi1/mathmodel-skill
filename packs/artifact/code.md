# 交付每问的代码

读取 `core/output_contract.yaml#per_question`，按项目 `execution.solver_backend` 在 `问题X求解/` 交付数值入口。主入口按 `per_question.solver_scripts` 取名，从 `core/model_approval_contract.yaml#human_approval` 确认本次获批的模型。

数据读取必须继承当前 `preprocessing_decision`。按 `core/global_preprocessing_contract.yaml` 和当前阶段正文选择输入：

| 决定 | 入口读取什么 |
|---|---|
| `not_needed` | 必要原始数据，只做非破坏性审计 |
| `question_local` | 必要原始数据，执行本问模型已定义的局部变换 |
| `project_level` | 已验收的 `数据预处理/数据预处理结果.xlsx`，禁止再次直接读取对应共享原始数据 |

主入口写出 `问题X求解结果.xlsx`。按 `core/user_execution_contract.yaml` 将 `RUN_CONFIG` 放入阶段代码，将实际 `RUN_RECEIPT` 写入工作簿“运行配置”。这两处分别保存配置与回执，无需另交 YAML、运行说明或校验报告。依赖其他源码时在 `code_bundle` 中登记。按 `core/code_quality_contract.yaml` 检查目标、约束、种子、质量检验和结果输出。用户运行后，按 `result_handoff` 对照回执、答案和底层数值，验收后冻结主入口和依赖。

- Gate=`required`：交付同一项目后端的独立深化入口，读取已核对的主簿，在同目录写出 `问题X结果深化分析.xlsx`。比较模型或算法时，按 [03B](../../modules/03_result_analysis.md) 的冻结计划逐项写出比较证据与结论。
- Gate=`not_required`：填写 `result_analysis_requirement_reason`，代码和工作簿只交主阶段所需项。已有证据决定能否作稳定性判断。

绘图时读取 `modules/04_figure_evidence.md`。按 `plotting.backend` 在同目录交付 `qX_plot.py` 或 `qX_plot.m`，精确匹配表头，只取该图实际用到的已核数据。主入口负责数值求解，绘图入口读取既有结果。

按所选后端取 [Python 示例](../../templates/code/starter/README.md)或 [MATLAB 示例](../../templates/code/matlab/README.md)。旧单脚本项目与 `结果数据表/问题X/` 由输出合同只读兼容。
