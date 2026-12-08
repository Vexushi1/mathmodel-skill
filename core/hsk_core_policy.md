# HSK Core Policy v11.6.4

以题意、机制和数据为先，方法须可检验、可复现。

## 读取当前项目

启用 `v11_full_read` 时，按固定提交的 `core/full_reading/manifest.json` 读齐正式规范，直接审题。缺卷按登记补原文，保留前言和父条件，镜像读一份。咨询、维护、定型图调色按范围读取，转为正式建模时补齐。详见 `core/runtime_assurance_contract.yaml#reading_plan.formal_rule_delivery`。

跨会话恢复正式任务、只剩摘要或范围不清时，重读整套规范与完整《模型论文框架.md》。换阶段、小问、章节、新图或证据范围，先取适用的完整原文和当前证据；同范围小改且证据未变，可复用仍完整可见的原文。

框架存当前模型、双审、明确批准和证据位置；工作簿提供实际数值；`state/project_state.yaml` 存身份、依赖、失效状态与实际机器结果。先读后用，变更后更新记录。材料缺失先做独立部分。历史兼容见 `legacy/`。赛事身份、语言、篇幅、匿名与附件按当届材料核对。

## 审题与模型批准

按 `modules/01_problem_audit.md` 逐问冻结题意。用 Qn-REQ-xx 对应数学、代码、工作簿和论文，再从原题查漏。按 `modules/02_model_design.md` 从题设推导结构，核实缩域、近似与求解前提。依必答量和精度选最小充分主模型、求解器。

首问模型和数值需求明确后、双审前，按全题选统一的 Python 或 MATLAB 求解后端。独立审查与反方复核后，由用户明确批准，才交付项目级预处理或本问主求解代码。同一模型按 `core/model_approval_contract.yaml` 沿用有效批准。只缺输出就补代码、重验产物。改变模型或依赖按 `core/project_state.schema.yaml` 和 `core/state_transition_contract.yaml` 更新修订、复核并传播失效。

## 数据、计算与绘图

按 `core/global_preprocessing_contract.yaml` 区分 `not_needed / question_local / project_level`，依据实际数据角色选择原始附件或已验预处理簿。助手生成并静态检查赛题代码，用户运行预处理、主求解与深化分析，保持批准的输入、网格、时域、场景、重复次数、求解器、容差与停止条件。

按 `core/user_execution_contract.yaml#result_handoff` 核对实际返回工件。`modules/03_solve_validate.md` 审本次计算的必答量、精度、可行性和停止证据，判据见 `core/numerical_verification_contract.yaml`。验收后按 `modules/03_result_analysis.md` 决定是否另做参数、模型或算法检验，记录理由。目录、字段与输出以 `core/output_contract.yaml` 和 `core/workbook_schema.yaml` 为准。

按 `modules/04_figure_evidence.md` 为每张图选证据，新统计量回计算阶段，数值图从实际工作簿取数。统一选择绘图后端，查看当前预览并核对含义后批准入文。

## 写作与交付

默认用 LaTeX，明确要求 Word 时用 DOCX。按活动模板和 `core/writing_runtime_contract.yaml` 逐章写作，逐问预检已登记图表并回填引用。普通写法见 `modules/05_writing/paper_writing_protocol.md`，证明、算法或结论强度有争议时读 `core/writing_reasoning_contract.yaml`。外来事实核原文，自算结果查实表，数学结论查推导，数值吻合不能代替证明。

按 `modules/06_review_delivery.md` 审初稿与实际终稿。按 05D 逐页查看当前 PDF，更新后重看，记录页码与发现。显式机器验收时依次执行 resolver 返回的全部 `pre_delivery_gates`。启用 `review_receipt_policy` 时，依 `core/review_receipt_consumption_contract.yaml` 按本问和阶段核回执。助手负责同步和额外核验。
