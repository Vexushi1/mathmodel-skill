# Stage Reading Guide (generated navigation)

Generated from `core/workflow_router.yaml` and
`core/writing_runtime_contract.yaml#template_first_progressive_authoring.stages`.
This is a source and conditional pointer inventory, not source text,
a duplicate phase registry, proof of reading, an approval, or a gate result.
Resolve current project facts and use the selected commit of the original Authority.

For a candidate formal start or recovery, follow `core/bootstrap.yaml#startup_contract`
and open `core/full_reading/manifest.json` at the same pinned commit. The formal
reader is `scripts/read_stage.py formal`. Use the stage sources below for scoped work.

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

### case_memory_retrieve

- read_now: `packs/artifact/case_memory_retrieval.md`
- read_now: `core/case_memory_retrieval_contract.yaml`

### framework_result_sync

- read_now: `modules/02_model_design.md`; selector=['## 8. 模型语义修订、审批失效与跨问传播', '## 10. `模型论文框架.md`']
- read_now: `core/writing_reasoning_contract.yaml`; selector=['schema_version', 'role', 'scope', 'rule_governance', 'analysis_evidence_disposition', 'paper_fragment_stale_governance', 'numeric_style_contract']

### review

- read_now: `modules/06_review_delivery.md`
- read_now: `core/writing_reasoning_contract.yaml`
- read_now: `core/output_contract.yaml`; selector=['per_question']
- read_now: `core/workbook_schema.yaml`
- read_now: `modules/05_writing/paper_writing_protocol.md`; selector=['## 2. 模板与写作职责', '## 3. 每问的四个功能槽', '## 4. Local Narrative Chain', '## 5. Paragraph Handoff Test', '## 6. 前置章节内容', '## 7. 模型建立', '## 8. 模型求解', '## 9. 求解结果、数值与术语', '## 10. 结果与验证的分层', '## 11. Result → Validation Bridge', '## 12. 跨问递进', '## 13. 图结果叙事', '## 14. 摘要', '## 15. 模型评价、逐问结论与附录', '## 16. 引用与正文语言']
- read_now: `modules/04_figure_evidence.md`; selector=['## C 类：各问结果图合同', '## Figure Evidence 层级', '## Figure Portfolio Scientific Quality Gate', '## Missing Scientific Evidence Check', '## Publication Rendering Grammar：成熟论文图实现层', '## 图题、配色与风格', '## 入文闭环']
- read_now: `config/competition_profiles.yaml`
- read_now: `packs/artifact/review.md`
- read_now: `templates/review/final_review_matrix.yaml`
- read_now: `packs/artifact/algorithm_flow.md`
- conditional: `modules/05_writing/paper_writing_protocol.md`; selector=['## 5A. Cross-File Chapter Handoff']; when=current_shared_modular_latex_review
- conditional: `templates/latex/cumcm/hsk/template_manifest.yaml`; selector=['paper_skeleton']; when=current_shared_modular_latex_review
- conditional: `core/writing_runtime_contract.yaml`; selector=['per_question_writing_capability_preflight']; when=current_shared_progressive_writing_review
- conditional: `modules/05_latex_compile_quality.md`; selector=['## 终稿检查']; when=final_latex_pdf_review
- conditional: `core/compile_profiles.yaml`; when=final_latex_pdf_review
- conditional: `modules/05_writing/latex.md`; selector=['## 5. 图、表、命题和算法环境']; when=algorithm_presentation_review_in_scope
- conditional: `modules/04_figure_evidence.md`; selector=['## A 类：机理与推导图']; when=mechanism_review_in_scope
- conditional: `templates/figure/mechanism_qa.md`; when=mechanism_review_in_scope

### figure_style

- read_now: `modules/04_figure_evidence.md`; selector=['## 正确顺序', '### 视觉修改与语义修改分流', '## C 类：各问结果图合同', '## Publication Rendering Grammar：成熟论文图实现层', '## 实表读取规则', '## 图题、配色与风格', '## 入文闭环']
- read_now: `templates/figure/result_figure_qa.md`
- conditional: `templates/matlab/README.md`; when=matlab_plot_api_in_scope

### figure_design

- read_now: `modules/04_figure_evidence.md`; selector=['## 正确顺序', '## C 类：各问结果图合同', '## Figure Evidence 层级', '## Scientific Figure Synthesis Gate：从证据结构设计 Figure', '## Basic-form Challenge：检查当前表达是否遗漏必要证据', '## Composite Encoding Preference：按真实信息增益选择互补编码', '## Scientific Rendering Profiles：选定视觉结构后的专属科研表达', '## Figure Layout Gate：单图 / 1×2 / 2×2 动态判断', '## Figure Enhancement Gate：焦点—上下文信息增强', '## Publication Rendering Grammar：成熟论文图实现层', '## 视觉注意力预算', '## 实表读取规则', '## 图题、配色与风格', '## Figure Portfolio Scientific Quality Gate', '## Missing Scientific Evidence Check', '## 分析图准入', '## 入文闭环']
- read_now: `templates/figure/result_figure_contract.md`
- read_now: `templates/figure/result_figure_qa.md`
- conditional: `templates/figure/chart_selection.md`; when=candidate_visual_structure_is_being_selected
- conditional: `templates/figure/figure_enhancement_patterns.md`; when=selected_enhancement_requires_an_implementation_pattern
- conditional: `modules/04_figure_evidence.md`; selector=['## B 类：项目级预处理证据图']; when=project_level_preprocessing_figure_is_in_scope
- conditional: `templates/matlab/README.md`; when=matlab_plot_api_in_scope

### mechanism

- read_now: `modules/04_figure_evidence.md`; selector=['## 正确顺序', '## A 类：机理与推导图', '## 入文闭环']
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

- read_now: `modules/05_writing/paper_writing_protocol.md#6.1-问题重述`
- read_now: `current_problem_contract`
- read_now: `original_problem_text`

### problem_analysis

- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_writing/paper_writing_protocol.md#6.2-问题分析`
- read_now: `current_problem_contract`
- read_now: `current_classification_and_cross_question_dependencies`

### assumptions_symbols_and_preparation

- read_now: `modules/05_writing/paper_writing_protocol.md#6.3-模型假设与符号说明`
- read_now: `modules/05_writing/paper_writing_protocol.md#6.4-数据说明与必要预处理`
- read_now: `modules/05_writing/paper_writing_protocol.md#6.5-共享基础与模型准备`
- read_now: `current_model_paper_framework#预处理判定与共享关系`

### question_model_solution_result_validation

- preflight: `current_question_evidence_bundle`
- preflight: `current_model_paper_framework#逐问写作能力预检`
- preflight: `modules/05_writing/paper_writing_protocol.md#13.0-CUMCM-图表的正文落点先论证职责后图型`
- read_now: `modules/05_writing/paper_writing_protocol.md#1-写作输入`
- read_now: `modules/05_writing/paper_writing_protocol.md#3-每问的四个功能槽`
- read_now: `modules/05_writing/paper_writing_protocol.md#4-Local-Narrative-Chain`
- read_now: `modules/05_writing/paper_writing_protocol.md#5-Paragraph-Handoff-Test`
- read_now: `modules/05_writing/paper_writing_protocol.md#7-模型建立`
- read_now: `modules/05_writing/paper_writing_protocol.md#7.3-作者视角与建模解释`
- read_now: `modules/05_writing/paper_writing_protocol.md#8-模型求解`
- read_now: `modules/05_writing/paper_writing_protocol.md#9-求解结果数值与术语`
- read_now: `modules/05_writing/paper_writing_protocol.md#10-结果与验证的分层`
- read_now: `modules/05_writing/paper_writing_protocol.md#11-Result-Validation-Bridge`
- read_now: `modules/05_writing/paper_writing_protocol.md#12-跨问递进`
- read_now: `modules/05_writing/paper_writing_protocol.md#13-图结果叙事`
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
- conditional source: `modules/05_writing/paper_writing_protocol.md#8-模型求解`
- conditional source: `modules/05_writing/latex.md#5-图表命题和算法环境`
- conditional branch: `complex_semantic_dispute`; when=Model/Solver/Validator、优化语义、跨问依赖、术语数值、Model Construction Rationale、Reduction Provenance、solver precondition、Preflight 缺失状态或 Claim Strength 存在争议。
- conditional source: `core/writing_reasoning_contract.yaml`
- conditional branch: `reasoning_example`; when=当前段落需要改写示范，或难以区分有效建模解释与空泛铺垫；只读取相关案例，不作为开篇预读。
- conditional source: `modules/05_writing/references/model_solution_reasoning_examples.md`
- conditional branch: `model_construction_solution_example`; when=当前段落难以说明为什么建立该模型、为什么结构化简成立、solver 前提/适用性、关键数值参数依据，或小节标题拆分/压缩存在争议；只读取相关案例。
- conditional source: `modules/05_writing/references/model_construction_solution_rationale_examples.md`

### evaluation_references_conclusion_appendix

- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_writing/paper_writing_protocol.md#15-模型评价逐问结论与附录`
- read_now: `modules/05_writing/paper_writing_protocol.md#16-引用与正文语言`
- read_now: `current_citation_evidence_and_final_question_answers`

### abstract_title_and_keywords

- read_now: `modules/05_writing/paper_writing_protocol.md#2-模板与写作职责`
- read_now: `modules/05_writing/paper_writing_protocol.md#14-摘要`
- read_now: `current_final_question_answers_and_validation_boundaries`

### draft_semantic_review

- read_now: `core/writing_reasoning_contract.yaml`
- read_now: `core/output_contract.yaml#per_question`
- read_now: `core/workbook_schema.yaml`
- read_now: `modules/05_writing/paper_writing_protocol.md#2-模板与写作职责`
- read_now: `modules/05_writing/paper_writing_protocol.md#3-每问的四个功能槽`
- read_now: `modules/05_writing/paper_writing_protocol.md#4-Local-Narrative-Chain`
- read_now: `modules/05_writing/paper_writing_protocol.md#5-Paragraph-Handoff-Test`
- read_now: `modules/05_writing/paper_writing_protocol.md#6-前置章节内容`
- read_now: `modules/05_writing/paper_writing_protocol.md#7-模型建立`
- read_now: `modules/05_writing/paper_writing_protocol.md#8-模型求解`
- read_now: `modules/05_writing/paper_writing_protocol.md#9-求解结果数值与术语`
- read_now: `modules/05_writing/paper_writing_protocol.md#10-结果与验证的分层`
- read_now: `modules/05_writing/paper_writing_protocol.md#11-Result-Validation-Bridge`
- read_now: `modules/05_writing/paper_writing_protocol.md#12-跨问递进`
- read_now: `modules/05_writing/paper_writing_protocol.md#13.0-CUMCM-图表的正文落点先论证职责后图型`
- read_now: `modules/05_writing/paper_writing_protocol.md#14-摘要`
- read_now: `modules/05_writing/paper_writing_protocol.md#15-模型评价逐问结论与附录`
- read_now: `modules/05_writing/paper_writing_protocol.md#16-引用与正文语言`
- read_now: `modules/06_review_delivery.md`
- read_now: `modules/06_review/content_review.md`
- read_now: `modules/04_figure_evidence.md#C 类：各问结果图合同`
- read_now: `modules/04_figure_evidence.md#Figure Evidence 层级`
- read_now: `modules/04_figure_evidence.md#Figure Portfolio Scientific Quality Gate`
- read_now: `modules/04_figure_evidence.md#Missing Scientific Evidence Check`
- read_now: `modules/04_figure_evidence.md#Publication Rendering Grammar：成熟论文图实现层`
- read_now: `modules/04_figure_evidence.md#图题、配色与风格`
- read_now: `modules/04_figure_evidence.md#入文闭环`
- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_writing/paper_writing_protocol.md#5A-Cross-File-Chapter-Handoff`
- read_now: `current_model_paper_framework#Chapter-Handoff-Map`
- conditional branch: `mechanism_review_in_scope`; when=本次审查包含机理、推导图，或其 draw.io 源文件、预览与入文批准。
- conditional source: `modules/04_figure_evidence.md#A 类：机理与推导图`
- conditional source: `templates/figure/mechanism_qa.md`

### ai_cleanup

- read_now: `modules/05_writing/ai_cleanup.md`
- read_now: `modules/05_writing/paper_writing_protocol.md#5-Paragraph-Handoff-Test`
- read_now: `modules/05_writing/paper_writing_protocol.md#7.3-作者视角与建模解释`
- read_now: `resolved_draft_review_findings`

### latex_assembly_audit_and_compile

- read_now: `modules/05_writing/latex.md`
- read_now: `modules/05_latex_compile_quality.md`
- read_now: `packs/artifact/latex.md`

### final_review_and_delivery

- read_now: `core/writing_reasoning_contract.yaml`
- read_now: `core/output_contract.yaml#per_question`
- read_now: `core/workbook_schema.yaml`
- read_now: `modules/05_writing/paper_writing_protocol.md#2-模板与写作职责`
- read_now: `modules/05_writing/paper_writing_protocol.md#3-每问的四个功能槽`
- read_now: `modules/05_writing/paper_writing_protocol.md#4-Local-Narrative-Chain`
- read_now: `modules/05_writing/paper_writing_protocol.md#5-Paragraph-Handoff-Test`
- read_now: `modules/05_writing/paper_writing_protocol.md#6-前置章节内容`
- read_now: `modules/05_writing/paper_writing_protocol.md#7-模型建立`
- read_now: `modules/05_writing/paper_writing_protocol.md#8-模型求解`
- read_now: `modules/05_writing/paper_writing_protocol.md#9-求解结果数值与术语`
- read_now: `modules/05_writing/paper_writing_protocol.md#10-结果与验证的分层`
- read_now: `modules/05_writing/paper_writing_protocol.md#11-Result-Validation-Bridge`
- read_now: `modules/05_writing/paper_writing_protocol.md#12-跨问递进`
- read_now: `modules/05_writing/paper_writing_protocol.md#13.0-CUMCM-图表的正文落点先论证职责后图型`
- read_now: `modules/05_writing/paper_writing_protocol.md#14-摘要`
- read_now: `modules/05_writing/paper_writing_protocol.md#15-模型评价逐问结论与附录`
- read_now: `modules/05_writing/paper_writing_protocol.md#16-引用与正文语言`
- read_now: `modules/05_writing/paper_writing_protocol.md#5A-Cross-File-Chapter-Handoff`
- read_now: `current_model_paper_framework#Chapter-Handoff-Map`
- read_now: `modules/06_review_delivery.md`
- read_now: `modules/06_review/content_review.md`
- read_now: `modules/06_review/final_delivery.md`
- read_now: `modules/04_figure_evidence.md#C 类：各问结果图合同`
- read_now: `modules/04_figure_evidence.md#Figure Evidence 层级`
- read_now: `modules/04_figure_evidence.md#Figure Portfolio Scientific Quality Gate`
- read_now: `modules/04_figure_evidence.md#Missing Scientific Evidence Check`
- read_now: `modules/04_figure_evidence.md#Publication Rendering Grammar：成熟论文图实现层`
- read_now: `modules/04_figure_evidence.md#图题、配色与风格`
- read_now: `modules/04_figure_evidence.md#入文闭环`
- read_now: `templates/latex/cumcm/hsk/template_manifest.yaml#paper_skeleton`
- read_now: `modules/05_latex_compile_quality.md#终稿检查`
- read_now: `core/compile_profiles.yaml`
- read_now: `config/competition_profiles.yaml`
- read_now: `packs/competition/cumcm.md`
- read_now: `templates/review/final_review_matrix.yaml`
- read_now: `current_latex_audit_and_compile_reports`
- conditional branch: `mechanism_review_in_scope`; when=本次审查包含机理、推导图，或其 draw.io 源文件、预览与入文批准。
- conditional source: `modules/04_figure_evidence.md#A 类：机理与推导图`
- conditional source: `templates/figure/mechanism_qa.md`
