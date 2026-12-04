# HSK 项目调用说明

<a id="web-app-start"></a>

## 网页和 App 项目指令

将下面一段保存为项目指令，或随题目发送。新项目优先使用用户指定版本，未指定时使用 v11.6.4；已有项目沿用固定提交，明确升级后再切换。

```text
使用 https://github.com/Vexushi1/mathmodel-skill。已有项目沿用其固定提交。新项目将我选的提交链接、版本或 Release（未指定时用 v11.6.4）解析为完整 commit，固定后从该提交读取 SKILL.md、core/bootstrap.yaml 和全局规则。遵守平台和系统指令。
若固定提交没有声明 v11_full_read，按该提交自己的启动合同工作。若已声明，我选择启用它。正式建模即使只做一问，也先取得全部现行规范原文。只查字段、修改已有图的配色、维护或咨询，按请求范围取读。局部任务转为正式建模时自动补齐全文，再推进对应动作。
在此模式下，换阶段、换问、换章、新图或改变范围，先读取适用的完整原文。已知缺段就补取。跨会话恢复正式任务、只剩摘要或已说不清规则范围，重新取齐整套。已有项目从当前模型论文框架恢复模型及人工批准，从实际工作簿读取数值。
读齐 Skill 后直接审题。模型双审与明确批准按模型批准合同执行，用户运行数值代码，返回结果按结果交接合同核对并继续。
```

升级时保留原项目状态与产物，按[迁移说明](docs/v11_0_0_migration.md)选择新提交。旧入口见[固定的 v10.35.3 指令](https://github.com/Vexushi1/mathmodel-skill/blob/4f765d3e1326d3ca7555933059e9313f99b86347/docs/stage_reading_execution_refactor_plan.md#132-可复制正文)。

## 启动与恢复

1. 按固定提交的 `core/bootstrap.yaml` 选择启动范围，直接取得正文；阶段选段、条件补读和复用按 `core/runtime_assurance_contract.yaml#reading_plan.consumer_protocol` 执行。方法见[阶段正文读取](scripts/README.md#阶段正文读取)。
2. 从当前 `模型论文框架.md` 恢复模型、双审、批准和证据位置，按 `core/model_approval_contract.yaml` 接续；实际工作簿按 `core/user_execution_contract.yaml#result_handoff` 核对。`state/project_state.yaml` 保存真实登记与机器结果。
3. 显式机器诊断使用 `scripts/resolve_runtime.py`，传项目根与本次小问；调用启动选择时同时传 `--candidate-startup-event` 和 `--source-commit`。旧 `scripts/resolve_workflow.py` 保留无状态兼容。

登记全部已确认小问及依赖，第一份真实 `proposed_model_spec` 形成后建立 State 与框架，可用 `scripts/initialize_project.py`。续做按当前请求和框架选问；resolver 传 `--question Qn`，单问产物检查用 `sync_project.py --question Qn`，项目级同步与正式 `docx/latex/submission` 检查覆盖全项目。

## 执行硬边界

- Problem Contract 冻结后形成 `proposed_model_spec`，完成独立 Model Reviewer 与 Devil's Advocate，在 `awaiting_model_approval` 等待明确批准；保存当前 `locked_model_spec` 及批准依据后交付代码。同一模型沿用有效批准。
- 全项目统一 Python/MATLAB 数值后端；项目级预处理使用 Python，`question_local` 变换随本问主求解执行。用户按 full-fidelity 运行题目数值代码；助手生成、静态检查并验收产物。
- 文件布局按 `core/output_contract.yaml`。Python 主入口为 `问题X求解.py`，需要深化时追加 `问题X结果深化分析.py`；MATLAB 使用对应 `.m` 入口。工作簿、绘图入口和辅助源码按当前阶段合同交付。
- 主结果按 `core/numerical_verification_contract.yaml` 验收后，判断 Analysis Necessity Gate：`required` 进入 `modules/03_result_analysis.md`，`not_required` 记录理由并继续。
- Python/MATLAB 绘图入口按 `modules/04_figure_evidence.md` 读取已核对的实际工作簿；消费 03B 结果时加入对应深化工作簿。

## 写作与交付

- LaTeX 默认采用 `templates/latex/cumcm/hsk/template_manifest.yaml`，既定论文大章节骨架保持不变。按 `core/writing_runtime_contract.yaml` 逐章读取 `modules/05_writing/paper_writing_protocol.md`；复杂推理按 `core/writing_reasoning_contract.yaml`，载体适配按 `modules/05_writing/latex.md`。项目审计入口为 `scripts/audit_latex_project.py`。
- DOCX 服务显式 Word 请求。
- 显式启用机器验收时，执行 resolver 当前返回的全部 `pre_delivery_gates`，保持返回顺序。

## 仓库维护

先读当前 main 的 `core/bootstrap.yaml` 与 `SKILL_CHANGE_GOVERNANCE.md`，检查重叠 PR，形成修改简报后使用独立分支和单主题 PR；由 GitHub 生成并验收，核对最终 head 和合并后的 main。

活动入口使用稳定文件名：PROJECT_INSTRUCTIONS.md、RUNTIME_ROUTER.md、SKILL_FILE_INDEX.md 和 TEMPLATE_INDEX.md。旧版本化入口只作兼容指针，不进入默认运行链。
