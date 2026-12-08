# Stage Reading Guide (generated navigation)

Generated from `core/workflow_router.yaml` and
`core/writing_runtime_contract.yaml#template_first_progressive_authoring.stages`.
This is a source and conditional pointer inventory, not source text,
a duplicate phase registry, proof of reading, an approval, or a gate result.
Resolve current project facts and use the selected commit of the original Authority.

正式开场和恢复时，按 `core/bootstrap.yaml#startup_contract` 阅读同一提交的[公共读本](full_reading/README.md)。
分卷读取命令为 `scripts/read_stage.py formal`。当前阶段另按下表选段。

## Common source selectors

- read_now: `core/bootstrap.yaml`
- read_now: `core/hsk_core_policy.md`
- read_now: `core/workflow_router.yaml`; selector=['reading_policy.boundaries']

## Whole-workflow navigation (original router owns selection and boundaries)

Derived from the original `core/workflow_router.yaml` sections below.
Route `load` / `then` and segment resource lists are raw availability inventories,
not the effective `read_now`. Current evidence, boundary truncation, conditional packs,
backend/template adaptation and dependency closure still belong to the existing resolver.
Use its current `reading_plan.read_now`, `conditional`, `reasons`, `pause_state` and
ordered `pre_delivery_gates`; this table does not compute a profile or a gate list.
With GitHub-only access, read the original route, applicable boundaries and project facts;
do not invent resolver output, accepted evidence or a completed gate.
Default inventory and loading boundaries: `core/workflow_router.yaml#default_load` and
`core/workflow_router.yaml#load_policy`. Full-fallback reasons come from the actual
`reading_plan.reasons`; an unlisted or unresolved narrow scope remains conservative.

### Route authority pointers

Read each route's original `load` / `then`; conditional flags below point back to
that route and do not preload their resources or establish qualification.

| Route | Original source | Declared roles / conditions / delegation |
|---|---|---|
| `literature_evidence_audit` | `core/workflow_router.yaml#routing.literature_evidence_audit` | — |
| `case_memory_retrieve` | `core/workflow_router.yaml#routing.case_memory_retrieve` | — |
| `claim_consumption_audit` | `core/workflow_router.yaml#routing.claim_consumption_audit` | — |
| `claim_evidence_audit` | `core/workflow_router.yaml#routing.claim_evidence_audit` | — |
| `conformance_audit` | `core/workflow_router.yaml#routing.conformance_audit` | — |
| `new_problem_design` | `core/workflow_router.yaml#routing.new_problem_design` | roles=`model_approval`; load_classified_task_packs=`true`; load_competition_pack=`true` |
| `framework_sync` | `core/workflow_router.yaml#routing.framework_sync` | — |
| `project_sync` | `core/workflow_router.yaml#routing.project_sync` | — |
| `proposition_proof` | `core/workflow_router.yaml#routing.proposition_proof` | load_proposition_pack=`true` |
| `algorithm_presentation` | `core/workflow_router.yaml#routing.algorithm_presentation` | — |
| `data_preprocessing` | `core/workflow_router.yaml#routing.data_preprocessing` | roles=`model_approval, preprocessing`; pause_for_user_execution=`true` |
| `full_solution` | `core/workflow_router.yaml#routing.full_solution` | roles=`model_approval, preprocessing, primary_execution`; when=`preprocessing_decision == project_level`; module=`modules/03_data_preprocessing.md`; insert_before=`modules/03_solve_validate.md`; pause_state=`awaiting_user_preprocessing`; pause_for_user_execution=`true`; load_classified_task_packs=`true`; load_competition_pack=`true` |
| `full_workflow` | `core/workflow_router.yaml#routing.full_workflow` | roles=`model_approval, preprocessing, primary_execution, full_workflow_resume`; when=`preprocessing_decision == project_level`; module=`modules/03_data_preprocessing.md`; insert_before=`modules/03_solve_validate.md`; pause_state=`awaiting_user_preprocessing`; pause_for_user_execution=`true`; load_classified_task_packs=`true`; load_competition_pack=`true`; writing_execution_sequence=`core/writing_runtime_contract.yaml#template_first_progressive_authoring` |
| `problem_analysis` | `core/workflow_router.yaml#routing.problem_analysis` | — |
| `model_selection` | `core/workflow_router.yaml#routing.model_selection` | roles=`model_approval`; load_classified_task_packs=`true` |
| `advanced_method` | `core/workflow_router.yaml#routing.advanced_method` | roles=`model_approval`; load_classified_task_packs=`true` |
| `code_and_solution` | `core/workflow_router.yaml#routing.code_and_solution` | roles=`model_approval, preprocessing, primary_execution`; when=`preprocessing_decision == project_level`; module=`modules/03_data_preprocessing.md`; insert_before=`modules/03_solve_validate.md`; pause_state=`awaiting_user_preprocessing`; pause_for_user_execution=`true`; load_classified_task_packs=`true` |
| `result_analysis` | `core/workflow_router.yaml#routing.result_analysis` | roles=`model_approval, analysis_execution`; pause_for_user_execution=`true`; load_classified_task_packs=`true` |
| `returned_workbook_validation` | `core/workflow_router.yaml#routing.returned_workbook_validation` | — |
| `validation` | `core/workflow_router.yaml#routing.validation` | roles=`model_approval, analysis_execution`; pause_for_user_execution=`true`; load_classified_task_packs=`true` |
| `figures` | `core/workflow_router.yaml#routing.figures` | — |
| `editable_mechanism_diagram` | `core/workflow_router.yaml#routing.editable_mechanism_diagram` | — |
| `docx` | `core/workflow_router.yaml#routing.docx` | — |
| `latex` | `core/workflow_router.yaml#routing.latex` | load_competition_pack=`true`; execution_sequence=`core/writing_runtime_contract.yaml#template_first_progressive_authoring` |
| `full_submission` | `core/workflow_router.yaml#routing.full_submission` | load_competition_pack=`true` |
| `review` | `core/workflow_router.yaml#routing.review` | load_competition_pack=`true` |

### Runtime-boundary authority pointers

These are declarations, not the current phase. Read each original `satisfied_when`,
`required_load` / `final_load` and canonical route against current verified evidence.
A declared condition or pause does not prove it was satisfied or that approval occurred.

| Segment | Original source | Declared stage / stop / pause |
|---|---|---|
| `model_approval_pending` | `core/workflow_router.yaml#runtime_segments.model_approval_pending` | role=`model_approval`; stop_before_module=`data_preprocessing`; pause_state=`awaiting_model_approval` |
| `preprocessing` | `core/workflow_router.yaml#runtime_segments.preprocessing` | role=`preprocessing`; canonical_route=`data_preprocessing`; stage_module=`data_preprocessing`; stop_before_module=`solve_validate` |
| `primary_execution` | `core/workflow_router.yaml#runtime_segments.primary_execution` | role=`primary_execution`; canonical_route=`code_and_solution`; stage_module=`solve_validate`; stop_before_module=`result_analysis` |
| `analysis_execution` | `core/workflow_router.yaml#runtime_segments.analysis_execution` | role=`analysis_execution`; canonical_route=`result_analysis`; stage_module=`result_analysis`; reset_from_module=`solve_validate` |
| `full_workflow_resume` | `core/workflow_router.yaml#runtime_segments.full_workflow_resume` | role=`full_workflow_resume` |

### Project-memory and recovery authority pointers

Source: `core/workflow_router.yaml#project_memory_contract`; its rules own recovery.

- project_file: `模型论文框架.md`
- numeric_fact_source: `current_standard_workbooks`
- machine_state_source: `state/project_state.yaml`
- read_before_modules: `data_preprocessing`, `solve_validate`, `result_analysis`, `figure_evidence`, `writing_docx`, `writing_latex`, `review_delivery`
- targeted_read_sections: `当前有效口径`, `relevant_subproblem`, `required_dependencies`, `Model Challenge`, `Human Model Approval`, `relevant_result_summary`, `共享基础与跨问增量`, `核心公式 Trace`, `Algorithm Trace`, `数值参数依据`, `Citation Evidence`, `Terminology Registry`, `Numeric Profile`, `待办与缺口`
- full_read_when: `cross_chat_handoff`, `long_context_recovery`, `full_paper_writing`, `cross_question_synthesis`, `final_review`

Apply the original full-read events to the current complete framework; ordinary
targeted reads retain their original scope. Recovering source text does not recover
approval, numeric acceptance or gate PASS from a chat summary. This navigation does
not detect context compression or substitute for checking current project evidence.


## Routing profiles (selection belongs to the resolver)

### ordinary_question_writing

- read_now: `core/writing_runtime_contract.yaml`; selector=['principles', 'required_runtime_inputs', 'carrier_conditional_inputs', 'current_question_evidence_bundle', 'template_first_progressive_authoring.hard_rules', 'semantic_capabilities.load_full_reasoning_authority_when_any', 'full_authority_fallback']

### approved_python_primary

- read_now: `modules/03_solve_validate.md`
- read_now: `packs/artifact/code.md`
- read_now: `core/model_approval_contract.yaml`; selector=['human_approval.explicit_only', 'human_approval.prerequisite', 'human_approval.binding', 'human_approval.resume_rule', 'human_approval.machine_binding_rule', 'lock_semantics', 'stale_policy']
- read_now: `core/global_preprocessing_contract.yaml`; selector=['source_policy', 'downstream_contract.solve_scripts', 'downstream_contract.source_selection', 'downstream_contract.rules']
- read_now: `core/user_execution_contract.yaml`; selector=['default_mode', 'assistant_policy', 'full_fidelity_flags', 'result_handoff', 'code_bundle', 'code_delivery.data_identity_mode', 'code_delivery.stage_activation.primary', 'code_delivery.runtime_metadata', 'code_delivery.standalone_files_forbidden_by_default', 'code_delivery.canonical_required_config_fields', 'code_delivery.policy_inherited_config_fields', 'code_delivery.backend_config', 'code_delivery.run_receipt_protocol', 'code_delivery.stage_required_config_fields', 'code_delivery.primary_quality_protocol_version', 'code_delivery.approved_primary_quality', 'code_delivery.execution_scale', 'code_delivery.primary_quality_protocol_marker_scope', 'code_delivery.primary_quality_protocol_binding', 'code_delivery.no_placeholder_markers', 'three_stage_policy.primary', 'three_stage_policy.isolation', 'returned_workbook.required_items', 'returned_workbook.versioned_receipt', 'returned_workbook.stage_required_items']
- read_now: `core/code_quality_contract.yaml`
- read_now: `core/numerical_verification_contract.yaml`
- read_now: `core/workbook_schema.yaml`; selector=['global_rules', 'capability_contract.required_sheets', 'solution_workbook.filename', 'solution_workbook.role', 'solution_workbook.common_required_sheets', 'solution_workbook.common_recommended_sheets']
- read_now: `core/output_contract.yaml`; selector=['per_question.solver_scripts', 'per_question.mandatory_workbooks', 'per_question.stage_policy', 'per_question.auxiliary_source_contract']
- read_now: `templates/code/starter/README.md`; selector=['## 生成本问主入口', '## 选择运行回执']

### case_memory_retrieve

- read_now: `packs/artifact/case_memory_retrieval.md`
- read_now: `core/case_memory_retrieval_contract.yaml`

### framework_result_sync

- read_now: `modules/02_model_design.md`; selector=['## 把模型和结果写入框架', '## 修订模型并更新依赖']
- read_now: `core/writing_reasoning_contract.yaml`; selector=['schema_version', 'role', 'scope', 'rule_governance', 'analysis_evidence_disposition', 'paper_fragment_stale_governance', 'numeric_style_contract']

### review

- read_now: `modules/06_review_delivery.md`
- read_now: `core/writing_reasoning_contract.yaml`
- read_now: `core/output_contract.yaml`; selector=['per_question']
- read_now: `core/workbook_schema.yaml`
- read_now: `modules/05_writing/paper_writing_protocol.md`; selector=['## 按当前模板安排章节', '### 连接段落与各问', '## 写好前置章节', '## 解释模型如何建立', '## 说明算法和求解前提', '## 给出结果并检验结论', '## 让图表参与论证', '## 撰写固定格式摘要', '## 完成评价与结论并整理附录', '## 统一术语并规范引用和行文']
- read_now: `modules/04_figure_evidence.md`; selector=['## 确定每张图要说明什么', '## 按图中实际用量查来源', '## 用工作簿生成数值图', '## 查看当前成图并处理修改', '## 将批准图片写入论文']
- read_now: `config/competition_profiles.yaml`
- read_now: `packs/artifact/review.md`
- read_now: `templates/review/final_review_matrix.yaml`
- read_now: `packs/artifact/algorithm_flow.md`
- conditional: `modules/05_writing/paper_writing_protocol.md`; selector=['### 核对装配后的章节交接']; when=current_shared_modular_latex_review
- conditional: `templates/latex/cumcm/hsk/template_manifest.yaml`; selector=['paper_skeleton']; when=current_shared_modular_latex_review
- conditional: `core/writing_runtime_contract.yaml`; selector=['per_question_writing_capability_preflight']; when=current_shared_progressive_writing_review
- conditional: `modules/05_latex_compile_quality.md`; selector=['## 查看当前 PDF 的每一页']; when=final_latex_pdf_review
- conditional: `core/compile_profiles.yaml`; when=final_latex_pdf_review
- conditional: `modules/05_writing/latex.md`; selector=['## 5. 图、表、命题和算法环境']; when=algorithm_presentation_review_in_scope
- conditional: `modules/04_figure_evidence.md`; selector=['## 绘制机理和推导图']; when=mechanism_review_in_scope
- conditional: `templates/figure/mechanism_qa.md`; when=mechanism_review_in_scope

### figure_style

- read_now: `modules/04_figure_evidence.md`; selector=['## 查看当前成图并处理修改']
- read_now: `templates/figure/result_figure_qa.md`; selector=['## 检查布局和外观']
- conditional: `templates/figure/chart_selection.md`; section index (use --heading for the chosen section); when=candidate_visual_structure_is_being_selected
- conditional: `templates/matlab/README.md`; section index (use --heading for the chosen section); when=matlab_plot_api_in_scope
- conditional: `templates/plot/python/README.md`; section index (use --heading for the chosen section); when=python_plot_api_in_scope

### figure_design

- read_now: `modules/04_figure_evidence.md`; selector=['## 确定每张图要说明什么', '## 按图中实际用量查来源', '## 用工作簿生成数值图', '## 选择图型和版式', '## 查看当前成图并处理修改', '## 将批准图片写入论文']
- read_now: `templates/figure/chart_selection.md`; selector=['## 按证据选图']
- read_now: `templates/figure/result_figure_contract.md`
- read_now: `templates/figure/result_figure_qa.md`
- conditional: `templates/figure/chart_selection.md`; section index (use --heading for the chosen section); when=candidate_visual_structure_is_being_selected
- conditional: `templates/figure/figure_enhancement_patterns.md`; section index (use --heading for the chosen section); when=selected_enhancement_requires_an_implementation_pattern
- conditional: `modules/04_figure_evidence.md`; selector=['## 绘制项目级预处理图']; when=project_level_preprocessing_figure_is_in_scope
- conditional: `templates/matlab/README.md`; section index (use --heading for the chosen section); when=matlab_plot_api_in_scope
- conditional: `templates/plot/python/README.md`; section index (use --heading for the chosen section); when=python_plot_api_in_scope

### mechanism

- read_now: `modules/04_figure_evidence.md`; selector=['## 确定每张图要说明什么', '## 按图中实际用量查来源', '## 绘制机理和推导图', '## 查看当前成图并处理修改', '## 将批准图片写入论文']
- read_now: `templates/figure/mechanism_contract.md`
- read_now: `templates/figure/mechanism_qa.md`
- conditional: `templates/figure/mechanism_drawio_spec.yaml`; when=drawio_backend_selected
- conditional: `templates/figure/mechanism_drawio_patterns.md`; when=drawio_source_is_being_generated_or_repaired

### project_sync

- read_now: `scripts/README.md`; selector=['## 运行时入口与治理']
- read_now: `core/output_contract.yaml`; selector=['scope_boundary', 'project_sync']
- read_now: `core/state_transition_contract.yaml`
- read_now: `core/user_execution_contract.yaml`; selector=['solver_backends']

### returned_workbook_validation

- read_now: `scripts/README.md`; selector=['## 代码与用户执行']
- read_now: `core/user_execution_contract.yaml`; selector=['solver_backends', 'assistant_policy', 'returned_workbook']
- read_now: `core/numerical_verification_contract.yaml`

## CUMCM writing stages (order belongs to writing runtime)

### template_inspection

- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml`
- read_now: `templates/latex/cumcm/hsk/hsk_main.tex`
- read_now: `current_model_paper_framework#当前写作选择`
- read_now: `current_model_paper_framework#Chapter-Handoff-Map when available`

### problem_restatement

- read_now: `modules/05_writing/paper_writing_protocol.md#问题重述`
- read_now: `current_problem_contract`
- read_now: `original_problem_text`

### problem_analysis

- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_writing/paper_writing_protocol.md#问题分析`
- read_now: `current_problem_contract`
- read_now: `current_classification_and_cross_question_dependencies`

### assumptions_symbols_and_preparation

- read_now: `modules/05_writing/paper_writing_protocol.md#模型假设与符号说明`
- read_now: `modules/05_writing/paper_writing_protocol.md#数据说明与预处理`
- read_now: `modules/05_writing/paper_writing_protocol.md#多问共用的数学基础`
- read_now: `current_model_paper_framework#预处理判定与共享关系`

### question_model_solution_result_validation

- preflight: `current_question_evidence_bundle`
- preflight: `current_model_paper_framework#逐问写作能力预检`
- preflight: `modules/05_writing/paper_writing_protocol.md#让图表参与论证`
- read_now: `modules/05_writing/paper_writing_protocol.md#确认本轮写作输入`
- read_now: `modules/05_writing/paper_writing_protocol.md#按当前模板安排章节`
- read_now: `modules/05_writing/paper_writing_protocol.md#连接段落与各问`
- read_now: `modules/05_writing/paper_writing_protocol.md#从条件推出关键公式`
- read_now: `modules/05_writing/paper_writing_protocol.md#说明化简和核心模型`
- read_now: `modules/05_writing/paper_writing_protocol.md#说明算法和求解前提`
- read_now: `modules/05_writing/paper_writing_protocol.md#给出结果并检验结论`
- read_now: `modules/05_writing/paper_writing_protocol.md#统一术语并规范引用和行文`
- read_now: `current_question_model_formula_algorithm_result_and_figure_evidence`
- conditional branch: `proposition_or_proof`; when=本问命题为 planned/current、candidate/stale/missing/review_required 需要裁决，或用户明确要求创建、修改、审查命题或证明。 仅调整现有证明编号或分页且证据一致时，使用 current_proof_presentation。
- conditional source: `core/writing_reasoning_contract.yaml`
- conditional source: `packs/artifact/proposition_proof.md`
- conditional branch: `stepwise_or_pseudocode`; when=本问 Algorithm Trace 为 stepwise 或 pseudocode 时按项目状态启用，not_needed 跳过。 仅调整现有流程排版且证据一致时，使用 current_algorithm_presentation。
- conditional source: `core/writing_reasoning_contract.yaml`
- conditional source: `packs/artifact/algorithm_flow.md`
- conditional source: `modules/05_writing/latex.md#5-图表命题和算法环境`
- conditional branch: `current_proof_presentation`; when=本问已有完整的 current 证明，本次只调整编号或分页。
- conditional source: `core/writing_reasoning_contract.yaml#role`
- conditional source: `core/writing_reasoning_contract.yaml#scope`
- conditional source: `core/writing_reasoning_contract.yaml#rule_governance`
- conditional source: `core/writing_reasoning_contract.yaml#authority_boundaries`
- conditional source: `core/writing_reasoning_contract.yaml#paper_fragment_stale_governance`
- conditional source: `core/writing_reasoning_contract.yaml#adaptive_core_model_summary`
- conditional source: `core/writing_reasoning_contract.yaml#formula_reasoning_chain`
- conditional source: `core/writing_reasoning_contract.yaml#proposition_governance`
- conditional source: `core/writing_reasoning_contract.yaml#proposition_downstream_consequence`
- conditional source: `core/writing_reasoning_contract.yaml#claim_strength_calibration`
- conditional source: `core/writing_reasoning_contract.yaml#model_construction_rationale`
- conditional source: `core/writing_reasoning_contract.yaml#solver_justification`
- conditional source: `packs/artifact/proposition_proof.md`
- conditional source: `modules/05_writing/latex.md#5-图表命题和算法环境`
- conditional branch: `current_algorithm_presentation`; when=本问已有 current Algorithm Trace，本次只调整既有步骤或伪代码的排版、缩进或行号。
- conditional source: `core/writing_reasoning_contract.yaml#role`
- conditional source: `core/writing_reasoning_contract.yaml#scope`
- conditional source: `core/writing_reasoning_contract.yaml#rule_governance`
- conditional source: `core/writing_reasoning_contract.yaml#authority_boundaries`
- conditional source: `core/writing_reasoning_contract.yaml#paper_fragment_stale_governance`
- conditional source: `core/writing_reasoning_contract.yaml#adaptive_core_model_summary`
- conditional source: `core/writing_reasoning_contract.yaml#algorithm_presentation`
- conditional source: `core/writing_reasoning_contract.yaml#structure_before_algorithm`
- conditional source: `core/writing_reasoning_contract.yaml#model_solver_validator_roles`
- conditional source: `core/writing_reasoning_contract.yaml#solver_justification`
- conditional source: `core/writing_reasoning_contract.yaml#numerical_parameter_evidence`
- conditional source: `core/writing_reasoning_contract.yaml#claim_strength_calibration`
- conditional source: `core/writing_reasoning_contract.yaml#formula_reasoning_chain`
- conditional source: `packs/artifact/algorithm_flow.md`
- conditional source: `modules/05_writing/paper_writing_protocol.md#说明算法和求解前提`
- conditional source: `modules/05_writing/latex.md#5-图表命题和算法环境`
- conditional branch: `optimization_model`; when=本问的批准模型含决策变量、优化目标和可行域。
- conditional source: `modules/05_writing/paper_writing_protocol.md#用变量表达优化目标与约束`
- conditional branch: `nonoptimization_model`; when=本问的批准模型用来解释、预测、评价或仿真。
- conditional source: `modules/05_writing/paper_writing_protocol.md#非优化模型的作用关系`
- conditional branch: `adaptive_core_model_summary`; when=逐问预检要求集中展示核心模型或将最终关系写在相邻正文中。
- conditional source: `templates/latex/cumcm/hsk/template_manifest.yaml#core_model_summary_rendering.semantic_to_rendering_mode`
- conditional branch: `complex_semantic_dispute`; when=Model/Solver/Validator、优化语义、跨问依赖、术语数值、Model Construction Rationale、Reduction Provenance、solver precondition、Preflight 缺失状态或 Claim Strength 存在争议。
- conditional source: `core/writing_reasoning_contract.yaml`
- conditional branch: `reasoning_example`; when=当前段落需要改写示范，或难以区分有效建模解释与空泛铺垫；只读取相关案例，不作为开篇预读。
- conditional source: `modules/05_writing/references/model_solution_reasoning_examples.md`
- conditional branch: `model_construction_solution_example`; when=当前段落难以说明为什么建立该模型、为什么结构化简成立、solver 前提/适用性、关键数值参数依据，或小节标题拆分/压缩存在争议；只读取相关案例。
- conditional source: `modules/05_writing/references/model_construction_solution_rationale_examples.md`

### evaluation_references_conclusion_appendix

- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_writing/paper_writing_protocol.md#完成评价与结论并整理附录`
- read_now: `modules/05_writing/paper_writing_protocol.md#统一术语并规范引用和行文`
- read_now: `current_citation_evidence_and_final_question_answers`

### abstract_title_and_keywords

- read_now: `modules/05_writing/paper_writing_protocol.md#撰写固定格式摘要`
- read_now: `current_final_question_answers_and_validation_boundaries`

### draft_semantic_review

- read_now: `core/writing_reasoning_contract.yaml`
- read_now: `core/output_contract.yaml#per_question`
- read_now: `core/workbook_schema.yaml`
- read_now: `modules/05_writing/paper_writing_protocol.md#按当前模板安排章节`
- read_now: `modules/05_writing/paper_writing_protocol.md#连接段落与各问`
- read_now: `modules/05_writing/paper_writing_protocol.md#写好前置章节`
- read_now: `modules/05_writing/paper_writing_protocol.md#解释模型如何建立`
- read_now: `modules/05_writing/paper_writing_protocol.md#说明算法和求解前提`
- read_now: `modules/05_writing/paper_writing_protocol.md#给出结果并检验结论`
- read_now: `modules/05_writing/paper_writing_protocol.md#让图表参与论证`
- read_now: `modules/05_writing/paper_writing_protocol.md#撰写固定格式摘要`
- read_now: `modules/05_writing/paper_writing_protocol.md#完成评价与结论并整理附录`
- read_now: `modules/05_writing/paper_writing_protocol.md#统一术语并规范引用和行文`
- read_now: `modules/06_review_delivery.md`
- read_now: `modules/06_review/content_review.md`
- read_now: `modules/04_figure_evidence.md#确定每张图要说明什么`
- read_now: `modules/04_figure_evidence.md#按图中实际用量查来源`
- read_now: `modules/04_figure_evidence.md#用工作簿生成数值图`
- read_now: `modules/04_figure_evidence.md#查看当前成图并处理修改`
- read_now: `modules/04_figure_evidence.md#将批准图片写入论文`
- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_writing/paper_writing_protocol.md#核对装配后的章节交接`
- read_now: `current_model_paper_framework#Chapter-Handoff-Map`
- conditional branch: `mechanism_review_in_scope`; when=本次审查包含机理、推导图，或其 draw.io 源文件、预览与入文批准。
- conditional source: `modules/04_figure_evidence.md#绘制机理和推导图`
- conditional source: `templates/figure/mechanism_qa.md`

### ai_cleanup

- read_now: `modules/05_writing/ai_cleanup.md`
- read_now: `modules/05_writing/paper_writing_protocol.md#连接段落与各问`
- read_now: `modules/05_writing/paper_writing_protocol.md#统一术语并规范引用和行文`
- read_now: `resolved_draft_review_findings`

### latex_assembly_audit_and_compile

- read_now: `modules/05_writing/latex.md`
- read_now: `modules/05_latex_compile_quality.md`
- read_now: `packs/artifact/latex.md`

### final_review_and_delivery

- read_now: `core/writing_reasoning_contract.yaml`
- read_now: `core/output_contract.yaml#per_question`
- read_now: `core/workbook_schema.yaml`
- read_now: `modules/05_writing/paper_writing_protocol.md#按当前模板安排章节`
- read_now: `modules/05_writing/paper_writing_protocol.md#连接段落与各问`
- read_now: `modules/05_writing/paper_writing_protocol.md#写好前置章节`
- read_now: `modules/05_writing/paper_writing_protocol.md#解释模型如何建立`
- read_now: `modules/05_writing/paper_writing_protocol.md#说明算法和求解前提`
- read_now: `modules/05_writing/paper_writing_protocol.md#给出结果并检验结论`
- read_now: `modules/05_writing/paper_writing_protocol.md#让图表参与论证`
- read_now: `modules/05_writing/paper_writing_protocol.md#撰写固定格式摘要`
- read_now: `modules/05_writing/paper_writing_protocol.md#完成评价与结论并整理附录`
- read_now: `modules/05_writing/paper_writing_protocol.md#统一术语并规范引用和行文`
- read_now: `modules/05_writing/paper_writing_protocol.md#核对装配后的章节交接`
- read_now: `current_model_paper_framework#Chapter-Handoff-Map`
- read_now: `modules/06_review_delivery.md`
- read_now: `modules/06_review/content_review.md`
- read_now: `modules/06_review/final_delivery.md`
- read_now: `modules/04_figure_evidence.md#确定每张图要说明什么`
- read_now: `modules/04_figure_evidence.md#按图中实际用量查来源`
- read_now: `modules/04_figure_evidence.md#用工作簿生成数值图`
- read_now: `modules/04_figure_evidence.md#查看当前成图并处理修改`
- read_now: `modules/04_figure_evidence.md#将批准图片写入论文`
- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_latex_compile_quality.md#查看当前-pdf-的每一页`
- read_now: `core/compile_profiles.yaml`
- read_now: `config/competition_profiles.yaml`
- read_now: `packs/competition/cumcm.md`
- read_now: `templates/review/final_review_matrix.yaml`
- read_now: `current_latex_audit_and_compile_reports`
- conditional branch: `mechanism_review_in_scope`; when=本次审查包含机理、推导图，或其 draw.io 源文件、预览与入文批准。
- conditional source: `modules/04_figure_evidence.md#绘制机理和推导图`
- conditional source: `templates/figure/mechanism_qa.md`
