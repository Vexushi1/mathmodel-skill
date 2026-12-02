# Artifact Pack：每问自包含求解代码

交付前读取 `core/output_contract.yaml#per_question`，按项目 `execution.solver_backend` 确定 `问题X求解/` 内的数值入口；配置、回执和运行交接按 `core/user_execution_contract.yaml`。

- **主入口：**按 `core/model_approval_contract.yaml#human_approval` 恢复批准模型，读取当前数据，交付 `per_question.solver_scripts` 对应代码；用户运行后返回 `问题X求解结果.xlsx`。
- **深化入口：**主工作簿按 `result_handoff` 核对后冻结主入口及其依赖。Analysis Necessity Gate=`required` 时，交付同一项目后端的独立深化入口，读取已核对主簿，返回同目录 `问题X结果深化分析.xlsx`。
- **无需深化：**Gate=`not_required` 时记录 `result_analysis_requirement_reason`，不生成 03B 代码或工作簿；该决定不表示稳定性已验证。

数据读取必须继承当前 `preprocessing_decision`，先取得 `core/global_preprocessing_contract.yaml` 与当前阶段模块：

| 决定 | 数值入口使用的数据 |
|---|---|
| `not_needed` | 必要原始数据与非破坏性审计 |
| `question_local` | 必要原始数据，以及本问数学层已定义的局部变换 |
| `project_level` | 已验收的 `数据预处理/数据预处理结果.xlsx`；禁止再次直接读取对应共享原始数据 |

代码默认自包含，必要 helper 按 `code_bundle` 登记全部实际源码依赖。`RUN_CONFIG` 嵌入各自阶段代码，实际 `RUN_RECEIPT` 写入对应工作簿的“运行配置”；不生成独立 YAML、运行说明或校验报告。

按 `core/code_quality_contract.yaml` 检查工程质量，保留目标、约束、种子、适用质量检查、结果输出和复现信息。用户运行后，按 `result_handoff` 核对工作簿的运行事实、答案与底层数值证据。

需要 `model_comparison / algorithm_comparison` 时，读取 `modules/03_result_analysis.md` 的比较规则，沿用独立 analysis 入口和项目后端，按冻结计划逐项输出真实比较证据及主张处置。实例化示例见 `templates/code/starter/README.md` 与 `templates/code/matlab/README.md`；深化入口保持主求解代码和主工作簿。

图表按独立的 `plotting.backend` 使用同目录 `qX_plot.py` 或 `qX_plot.m`。正式绘图时读取 `modules/04_figure_evidence.md`，精确匹配表头，读取当前 Figure Contract 所需真实来源；只有目标图使用 03B 证据时才读取实际分析簿。数值入口不绘制论文结果图，绘图入口不重新求解。

旧 v6.6.x 单脚本四文件项目及 `结果数据表/问题X/` 按输出合同只读兼容。
