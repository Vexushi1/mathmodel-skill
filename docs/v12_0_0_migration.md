# v12.0.0 迁移与回滚

## 版本选择

新项目将 `v12.0.0` 标签解析为完整 40 位提交，核对 [Release](https://github.com/Vexushi1/mathmodel-skill/releases/tag/v12.0.0) 中的验收提交，并在项目指令记录 `source_commit`。正式开场读取该提交的 `SKILL.md`、`core/bootstrap.yaml` 和公共分卷；普通开场读齐后直接审题。

已有项目继续使用原固定提交和原启动约定。明确选择升级后，按下面步骤在完整副本上迁移。旧版本的兼容由原提交承担；v12 写入口要求当前项目证据格式 `2.0.0`，在写入前拒绝旧版、缺失或未知格式。

原 pin 缺失时，从项目指令、来源记录和元数据找回完整提交；确认前只读旧项目。

## 入口与格式变化

| 原入口或格式 | v12 当前方式 |
|---|---|
| `v11_full_read` 等旧启动策略及其参数 | 从固定提交的 `core/bootstrap.yaml#startup_contract` 选择正式、局部或恢复读取；正式任务读公共分卷 |
| 旧项目指令、路由转发页和 V622 索引 | 根目录 `PROJECT_INSTRUCTIONS.md`、`RUNTIME_ROUTER.md`、`SKILL_FILE_INDEX.md`、`TEMPLATE_INDEX.md` |
| `scripts/resolve_workflow.py`、`workflow_plan.py` 的旧公开 CLI 及主次题型参数 | `scripts/resolve_runtime.py`；按当前任务目标、结构与能力分类。`workflow_plan.py` 仅供内部组装计划 |
| `FULL_FIDELITY_CONFIG`、`FULL_RUN_CONFIG` | `RUN_CONFIG`，按当前阶段模板配置 |
| 根目录阶段脚本、旧结果数据表目录及敏感性工作簿名 | 按 `core/output_contract.yaml#per_question` 的逐问目录、入口与工作簿名称交付 |
| 旧题型、文本哈希批准、问级汇总状态和命题预算别名 | 当前 State Schema 与 SIB 模型身份；主结果、分析和依赖失效分别登记 |
| 旧 RUN_RECEIPT 与输入路径聚合字段 | 2.0.0 回执、阶段源码 bundle 和 `input_roles`；核对实际成员及相应读取规则 |
| 旧论文消费版本与 mode 别名 | State 选择稿件，按 `claim_consumption_contract` 的 2.0.0 记录读取；LaTeX 使用审计 v2 与编译 v5 |
| 旧核心模型呈现 modes | 当前 `required → displayed`、`inline → inline`、`not_applicable → omitted` 映射 |

完整字段和命名从当前 Authority 读取。工作簿格式仍由 `core/workbook_schema.yaml` 定义；离线字段由生成器投影到 `result_io.py`，维护者修改 Schema 后交远端生成。

## 沿原提交重放

以本次迁移参考 v11.6.4 为例，其固定提交为：

```text
287b4ed0f8a2185750872cd181a2b5674070b9ed
```

取完整仓库并检出该提交：

```bash
git clone https://github.com/Vexushi1/mathmodel-skill.git mathmodel-skill-v11
git -C mathmodel-skill-v11 checkout --detach 287b4ed0f8a2185750872cd181a2b5674070b9ed
```

其他项目使用自己登记的原提交。保留对应依赖环境，用原入口读取原 State、框架、源码和工作簿。原来启用 `v11_full_read` 的项目继续遵守当时约定。获取仓库后还需在会话中实际读取原规范。

## 在副本上升级

1. **保留完整旧项目。** 先用原版本处理未完成事务，再保存原提交、启动约定、State、完整框架、原始输入、依赖源码、工作簿、图表、论文和验收记录。核对旧工具仍能读取原项目。
2. **建立迁移副本。** 记录用户的升级选择及目标完整提交。按当前 Schema 整理分类、依赖和字段，设置 `project.evidence_format: 2.0.0`，保留原 `state_generation`。
3. **核对模型与批准。** 对照旧、新两端实际模型对象、约束、单位和 SIB 身份。模型含义未变、批准仍匹配时保留原批准；含义改变时完成相应审查与明确批准。
4. **重建当前阶段产物。** 旧工件保留在完整旧副本。迁移副本采用当前路径、`RUN_CONFIG`、源码 bundle 和角色输入，清理旧阶段资格及旧产物绑定。实际项目由助手交付和静态检查代码，用户运行当前数值入口并返回候选工作簿。
5. **重新验收与填回。** 核对当前候选的运行来源、输入、对象、粒度、单位、时刻、精度和所需计算证据。主结果通过后再确定分析范围；完成必要分析并核对实际结果。将确认的数值及出处填回框架，重验受影响的图表、主张和论文产物。
6. **接续当前阶段。** 显式机器验收使用当前 resolver，按顺序执行返回的适用门。正式继续前，确认当前框架、State 和实际产物一致，再把目标提交记为该副本的新 pin。

格式、源码或运行身份变化后，旧验收状态不能直接转作当前数值资格。原候选重复验收在来源、批准和全部适用检查仍有效时保留后续状态；新运行仍更新身份并使依赖重新待验。

## 回滚

停止在迁移副本上继续写入，恢复完整旧项目副本和原 pin；用原提交复核 State、模型批准及原正式工作簿，再从旧框架接续。新副本及其证据另行保留，避免新旧格式混放。

仓库维护需要撤回本次发行时，按对应发布 PR 回退源文件，由既有生成工作流刷新派生产物，再验收新的仓库提交。

## 发布验收证据

正式 Python 平台为 Windows 的 3.10、3.14 两套，各四分片和覆盖汇总；另核 Static、Generated、MATLAB R2024b 原生数值、CUMCM、Production LaTeX、两版 Figure 及适用 Optimization。固定旧项目重放、当前副本迁移与完整回滚在现有 Optimization 的 Windows Python 3.14 作业内完成。

维护演练使用明确标识的合成批准和固定二元成本样例，实际执行旧、新数值代码，独立核对工作簿、重复验收、输入与源码变化拒绝、批准失效和完整回滚。具体 source/checkout 提交、运行环境、原始产物、页检范围和结果记录在 [E 维护记录](../.github/maintenance/v12-batch-e-release.md)、对应 PR 和 Release。用户赛题沿自己的真实批准与运行证据继续。
