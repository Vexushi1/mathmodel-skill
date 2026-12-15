# HSK 项目调用说明

<a id="web-app-start"></a>

## 网页和 App 项目指令

将下面一段保存为项目指令，或随题目发送。

```text
使用 https://github.com/Vexushi1/mathmodel-skill。已有项目沿用固定提交和启动约定。新项目把选定版本解析为完整 commit；未选版本时用 v12.1.0。先读该提交的 SKILL.md、core/bootstrap.yaml 和全局规则。
固定提交提供 core/full_reading/README.md 时，正式建模即使只做一问，也按目录读齐公共分卷，再直接审题。字段咨询、维护或局部改图只读所需原文，转为正式建模时补齐公共分卷。旧版本按其原启动合同工作。
换阶段、小问、章节、新图或范围时，先读适用的完整条款和当前证据。跨会话恢复正式任务、只剩摘要或范围不清时，重读公共分卷和完整《模型论文框架.md》。从框架恢复模型与明确批准，从已核对工作簿取数。
助手交付经静态检查的代码，用户运行数值计算。模型双审、人工批准和返回结果验收按对应合同执行。
```

在[提交记录](https://github.com/Vexushi1/mathmodel-skill/commits/main/)中选择已通过完整验收的目标版本，核对该提交的 core/bootstrap.yaml，把版本、40 位 `source_commit` 和启动约定记入本项目指令。旧项目显式升级和回滚按 [v12 迁移说明](docs/v12_0_0_migration.md) 进行。

## 启动与恢复

1. 正式开场按 [公共分卷目录](core/full_reading/README.md) 顺序读取各卷。切换动作时按 `core/runtime_assurance_contract.yaml#reading_plan.consumer_protocol` 取所需完整原文。[阶段正文读取](scripts/README.md#阶段正文读取)
2. 从当前 `模型论文框架.md` 恢复模型、双审、批准和证据位置，按 `core/model_approval_contract.yaml` 接续；实际工作簿按 `core/user_execution_contract.yaml#result_handoff` 核对。`state/project_state.yaml` 保存真实登记与机器结果。
3. 显式机器诊断用 `scripts/resolve_runtime.py`，按需传项目根和当前小问。用 `--startup-event` 指定开场或恢复事件，`--source-commit` 绑定项目固定的完整提交。

登记全部已确认小问及依赖，第一份真实 `proposed_model_spec` 形成后建立 State 与框架，可用 `scripts/initialize_project.py`。续做按当前请求和框架选问；resolver 传 `--question Qn`，单问产物检查用 `sync_project.py --question Qn`，项目级同步与正式 `docx/latex/submission` 检查覆盖全项目。

## 执行硬边界

- Problem Contract 冻结后形成 `proposed_model_spec`，完成独立 Model Reviewer 与 Devil's Advocate，在 `awaiting_model_approval` 等待明确批准；保存当前 `locked_model_spec` 及批准依据后交付代码。同一模型沿用有效批准。
- 全项目统一 Python/MATLAB 数值后端；项目级预处理使用 Python，`question_local` 变换随本问主求解执行。用户按 full-fidelity 运行题目数值代码；助手生成、静态检查并验收产物。
- 文件布局按 `core/output_contract.yaml`。Python 主入口为 `问题X求解.py`，需要深化时追加 `问题X结果深化分析.py`；MATLAB 使用对应 `.m` 入口。工作簿、绘图入口和辅助源码按当前阶段合同交付。
- 主结果按 `core/numerical_verification_contract.yaml` 验收后，核已批对照、参数影响和不利情景。Analysis Necessity Gate 有待办记 `required`，按 `modules/03_result_analysis.md` 完成检验。答案齐全、适用检验均有证据且重要风险已解决时，按 `not_required` 记录理由。
- Python/MATLAB 绘图入口按 `modules/04_figure_evidence.md` 读取已核对的实际工作簿；消费 03B 结果时加入对应深化工作簿。

## 写作与交付

- LaTeX 默认采用 `templates/latex/cumcm/hsk/template_manifest.yaml`，既定论文大章节骨架保持不变。按 `core/writing_runtime_contract.yaml` 逐章读取 `modules/05_writing/paper_writing_protocol.md`；复杂推理按 `core/writing_reasoning_contract.yaml`，载体适配按 `modules/05_writing/latex.md`。项目审计入口为 `scripts/audit_latex_project.py`。
- DOCX 服务显式 Word 请求。
- 显式启用机器验收时，执行 resolver 当前返回的全部 `pre_delivery_gates`，保持返回顺序。

## 仓库维护

修改 Skill 仓库时，先从 `main` 读取 `core/bootstrap.yaml` 和[仓库修改治理规范](SKILL_CHANGE_GOVERNANCE.md)，再从本次 PR 的目标分支读取相关源码。

查找项目指令、路由或模板时，使用[仓库索引的活动入口](REPOSITORY_INDEX.md#活动入口)。
