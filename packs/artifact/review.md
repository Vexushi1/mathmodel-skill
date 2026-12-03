# 审查交付适配器

本 Pack 按 `modules/06_review_delivery.md` 及 `core/module_manifest.yaml#modules.review_delivery.reading_sources` 组织审查交付。报告先按致命、重要、一般问题排序，再给六维评分；每个 finding 给出规则来源、验证方式、位置、证据、原因和可执行修复动作。

审查时读取当前框架、题面、论文及对应实物证据，按本次请求范围逐项复核。结果来源按 `core/user_execution_contract.yaml#result_handoff` 核对；仅审阅请求不写入项目。

重点核对当前模型、Formula Trace、命题证明、条件式预处理、主结果质量、Analysis Necessity Gate 与已激活的独立分析、代码—工作簿—Python/MATLAB 绘图入口—正文证据链、LaTeX 编译和提交包。算法按下文 Trace 检查。

执行 `final_review_and_delivery` 时读取当前 competition profile、competition Pack、edition rule verification、最终 PDF、真实编译日志及已有的 `latex_audit_report.yaml`、`compile_report.yaml`，并按 `modules/06_review/final_delivery.md#九final-submission-compliance--evidence-sweep` 完成八类动态 coverage，同时消费共用内容审查。新生成的正式终审报告使用 `templates/review/final_review_matrix.yaml`；旧 `scores + hard_fail + evidence` 报告仍可作为兼容输入。

Matrix 中 `unverifiable` 不得改写成 `passed`；未解决 `blocking` 必须有允许的 Hard Fail code；`review_required` 和 warning 均保留证据与处置状态。评分继续使用显式六维分数，不按 finding 数量自动扣分。

对 `stepwise/pseudocode` 小问，读取 current Algorithm Trace，核对 Algorithm ID、核心输入/状态、操作、停止条件和输出，并人工确认论文算法与真实代码实现、约束/命题锚点及工作簿结果一致；`not_needed` 小问不因缺少算法框扣分，也不应残留装饰性 Algorithm 1。机器只核确定性字段和锚点存在性，不从伪代码文字推断算法正确性或收敛性。

每问目录按 `core/output_contract.yaml#per_question` 的 **conditional per-question layout contract** 选择求解和绘图后端：基础三文件始终使用当前路径；仅 Analysis Necessity Gate=`required` 时追加同后端独立 03B 代码与实际分析工作簿。历史“**五文件合同**”对应这一 total=5 情形。

Gate=`not_required` 必须有非空 `result_analysis_requirement_reason`，此时缺少 03B 文件不构成 layout finding，也不得写成“稳健性/稳定性已通过”。Gate=`required` 时核对当前 03B 代码、实际工作簿及其支持的结论。主工作簿核对后冻结主求解脚本，已激活的深化分析使用同一项目后端对应的独立入口；旧单脚本四文件目录、旧 `结果数据表/问题X/` 和旧敏感性与鲁棒性工作簿只能作为历史项目只读兼容输入。

若 `preprocessing_decision=project_level`，同时检查 `数据预处理/数据预处理.py`、已核对的 `数据预处理结果.xlsx` 和 Figure Evidence 阶段按 `plotting.backend` 选定的 `data_process.py` 或 `data_process.m`；若为 `not_needed/question_local`，不得因不存在全局预处理目录而扣分。

评分权重以 `config/review_weights.json` 为唯一机器配置。出现硬否决时不得用加权总分掩盖，先按 `reject_or_major_rework` 处理。

`review_report` 和 `final_review_matrix.yaml` 都是内部终审产物，不自动进入 official package。正式提交内容只服从当前已核验 `edition_rules.submission_files` 与现有 submission package validator。
