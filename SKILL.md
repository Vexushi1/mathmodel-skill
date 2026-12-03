---
name: mathmodel-skill
description: Guide mathematical-modeling competition work from problem analysis and model design through user-run computation, workbook-based figures, paper writing and delivery review. Use for CUMCM, MCM/ICM and related modeling projects, including targeted work on an existing modeling project.
metadata:
  version: 11.6.2
  summary: Pinned-source modeling workflow with structure-first design, independent model review and user approval, user-run Python/MATLAB computation, workbook-based figures, template-first writing and evidence-based delivery review.
  triggers: [数学建模, 数模, CUMCM, 国赛, MCM, ICM, 电工杯, 认证杯, 审题, 问题分析, 建模思路, 建模方案, 模型比较, 完整求解, 全流程, 建模论文, 模型论文框架, 模型锁定, 模型审查, 算法流程, 伪代码, 数据预处理, 数据清洗, 主结果质量, 数值有效性, 结果分析, 结果深化分析, Python求解, MATLAB求解, MATLAB绘图, Python绘图, 可编辑机理图, draw.io, drawio, LaTeX, DOCX, 终审, 提交包]
---

# HSK 数学建模模块化工作流 v11.6.2

<!-- HSK_RUNTIME_ENTRY_CONTRACT_START -->
## 运行时入口

资源根包含 `core/bootstrap.yaml` 和 `.codex-plugin/plugin.json`：根 `SKILL.md` 使用自身目录，安装镜像 `skills/mathmodel-skill/SKILL.md` 使用上两级目录。

1. 从项目固定 commit 读取 `core/bootstrap.yaml`，按 `core/workflow_router.yaml` 的 `default_load` 读取 `core/hsk_core_policy.md`。
2. 新项目采用 `PROJECT_INSTRUCTIONS.md#web-app-start`，在固定提交支持时启用 `v11_full_read`；已有项目沿用原选择。按 `core/bootstrap.yaml#startup_contract` 确定正式、局部或恢复范围。
3. 从同一提交读齐所选原文，补齐缺段后开始当前动作。全文与阶段读取分别按 `core/runtime_assurance_contract.yaml#reading_plan.formal_rule_delivery` 和 `reading_plan.consumer_protocol` 执行。
4. 从当前 `模型论文框架.md` 恢复模型、双审、批准和证据位置。批准接续按 `core/model_approval_contract.yaml`；实际工作簿按 `core/user_execution_contract.yaml#result_handoff` 核对，数值质量按 `core/numerical_verification_contract.yaml` 检查。
5. 显式机器诊断使用 `scripts/resolve_runtime.py`，传项目根与当前小问；调用启动选择时同时传 `--candidate-startup-event` 和 `--source-commit`。正文可直接读取，也可用 `scripts/read_stage.py`；导航见 `core/stage_reading_guide.md`。
6. 写作按 Template Manifest、Paper Writing Protocol 和 writing runtime 逐章取读，按最终装配顺序执行 Cross-File Chapter Handoff。复杂数学与证据读取 `core/writing_reasoning_contract.yaml`；审查按 `modules/06_review_delivery.md` 取得对应正文。
7. `legacy/` 保留历史资料；`scripts/resolve_workflow.py` 保留无状态兼容入口。

<!-- HSK_RUNTIME_ENTRY_CONTRACT_END -->

## 默认执行

按全题已知需求和当前模型选择统一的 Python/MATLAB 数值后端，将选择与理由登记到项目根 `execution.solver_backend`。用户运行完整代码，助手静态检查代码并验收返回工作簿。

显式调用 `scripts/resolve_runtime.py` 时，用 `--solver-backend python` 或 `--solver-backend matlab`；新项目未选时用 `--solver-backend auto`。后端登记与变更按 `core/user_execution_contract.yaml`：`scripts/project_solver_backend.py select` 首次登记，`inspect --migration-target` 查看影响，确认后 `migrate --confirm-migration`。

### 项目工作记忆

`模型论文框架.md` 保存当前模型、双审、批准和证据位置；实际工作簿提供数值；`state/project_state.yaml` 保存身份、依赖、stale 和实际机器状态。

### 项目级登记与逐问推进

登记全题 Problem Contract 与已确认的 typed `depends_on`；第一份真实 `proposed_model_spec` 形成后建立 State 与框架，可用 `scripts/initialize_project.py`。续做按当前请求和框架选定小问。

显式 resolver 调用传 `--question Qn`；`scripts/sync_project.py --question Qn` 检查单问 `design/code/results/figures`。默认项目同步及正式 `docx/latex/submission` 工具覆盖全项目与完整依赖。

## 主链

`通用数据审计` → `条件数学化与结构化简` → `最小充分主模型 + 按需 comparator` → `preprocessing_decision` → `proposed_model_spec` → `Model Reviewer + Devil's Advocate` → `awaiting_model_approval` → explicit Human Model Approval → `locked_model_spec` → resolver-selected preprocessing / solve / analysis stages。

## 目录、正式交付

目录与交付文件服从 `core/output_contract.yaml`。LaTeX 工具入口是 `scripts/audit_latex_project.py`；显式机器验收通过后记录 `validated_submission_package`。

## 稳定硬边界

- 双审和明确用户批准完成后，交付项目级预处理或主求解代码；同一模型沿用有效批准。
- 题目专属预处理、主求解和深化分析由用户按 `full_fidelity` 执行，保留数据、精度、时域、容差和求解器；助手生成代码、静态检查并核对真实产物。
- 绘图按 Figure Authority 使用已有证据；draw.io 服务选定的非数值机理图，并完成渲染与语义审查。
- LaTeX 默认使用共享 Template Manifest；DOCX 服务显式 Word 请求。
- 显式机器验收执行 resolver 当前返回的全部 `pre_delivery_gates`；仓库维护按 `SKILL_CHANGE_GOVERNANCE.md` 执行。

## Authority 导航

完整权威源与工具入口见 `core/bootstrap.yaml`；当前阶段的原文集合由 `core/workflow_router.yaml` 和 `core/writing_runtime_contract.yaml` 声明。

| 使用位置 | 来源 |
|---|---|
| 项目工作记忆 | `templates/model/model_paper_framework.md` |
| 普通正文、载体与表达 | `modules/05_writing/paper_writing_protocol.md`、`modules/05_writing/latex.md`、`modules/05_writing/docx.md`、`modules/05_writing/ai_cleanup.md` |
| 机理图实现 | `templates/figure/mechanism_drawio_spec.yaml`、`templates/figure/mechanism_drawio_patterns.md`、`scripts/generate_mechanism_drawio.py`、`scripts/validate_drawio_figure.py` |
| 终审记录 | `templates/review/final_review_matrix.yaml` |

## 能力发现标签

能力发现与回归标签：**Condition-Driven Reduction、Minimal Sufficient Main Model、Comparison Envelope、Structure-Matched Solver、Template Manifest、Paper Writing Protocol、Cross-File Chapter Handoff、Primary Evidence Capture、Scientific Figure Synthesis、Editable Mechanism Diagram、Model/Solver/Validator、Model Construction Rationale、Solver Preconditions、Claim Strength Calibration、Final Review Compliance & Evidence Sweep、within-question local dependency architecture、decisiveness-based detail allocation、adaptive subsection separation、adaptive figure-result narrative**。定义见对应 Authority。

`preprocessing_decision`、**Algorithm Trace** 和语义治理按对应合同执行；主求解与独立深化入口由 `core/output_contract.yaml#per_question.solver_scripts` 和项目后端确定。

## 兼容与版本信息

- 历史 v7 项目按 `docs/v8_writing_migration.md` 保留只读兼容和既有论文。
- 版本记录见 `CHANGELOG.md`、Git 历史和 `legacy/README.md`；当前使用入口见 `README.md`。
- 活动文件导航使用 `PROJECT_INSTRUCTIONS.md`、`RUNTIME_ROUTER.md`、`SKILL_FILE_INDEX.md`、`TEMPLATE_INDEX.md`。
