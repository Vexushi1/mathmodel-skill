# 建模智能与证据闭环增强：详细修改计划与实施指南

> **2026-10-01 当前发布授权（覆盖下方 E2 授权快照）：** E1 #259 与 E2 #260 已合并，`main@f2f19fadc8b47dee16a45765f382d086b0ec88c8` / Skill 10.17.1 的 [CI 36761414367](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36761414367) 九项正式门和八个 Python worker 成功，两版本各 2453 项；[生成物 36761414499](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36761414499) verify-main 成功。用户现已明确授权发布新版本，并批准第三方许可不作为仓库发布的硬性前置；来源与 `not_assessed` 事实、原署名和 Case Memory 既有准入边界仍保留。见 [发布政策](../THIRD_PARTY_NOTICES.md#repository-publication-policy)。本次政策文档保持 Skill 10.17.1，先经独立 PR 和 GitHub 验收，再以其已复验 main 完整 SHA 发布；实际合并/Release 身份在该 PR 台账及 GitHub 对象记录，不预写发布成功。下方历史授权、平台和验收快照不批量改写。

> **2026-10-01 E2 当前交接状态（覆盖下方候选快照）：** E1 [PR #259](https://github.com/Vexushi1/mathmodel-skill/pull/259) 已合并为 `main@c270900683a5080cb914bdf3f05ef1993170f847` / Skill 10.17.1 / State 8.15.0；[final-head CI 36748623437](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36748623437)、[main CI 36752661198](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36752661198) 的九项正式门和八个 Python worker 均成功，两版本各覆盖 2453 项；[main 生成物 36752661194](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36752661194) verify-main 成功，已测/合并 tree 同为 `350315a2dc90b3e3592c758e54cb4a47ea1f1f29`。当前 E2 只形成发布评审与交接文档，按 Governance 5.1 保持版本；其新 final-head/合并/main 事实由 E2 PR 关闭台账登记，不提前填写。见 [E2 交接记录](modeling_intelligence_e2_release_review_handoff.md)。A—D/E1 关闭的是已列明的有限机器范围；人工语义/视觉、独立建模效果和部分来源权利仍诚实标记未核验。真正 latest GitHub Release 仍为 v10.1.0，未创建新 tag/Release；实际发布须明确授权。下方各日期的原授权、候选与历史平台记录保留当时事实，不作为当前运行时规则。

> **E1 接续状态（覆盖下方 D2 候选快照）：** D2 PR #258 已合并并完成 main 验收，Skill 10.17.0 / State 8.15.0。用户授权接续 E1 综合验收、E2 发布评审与交接；当前独立推进 E1 / 10.17.1。52 场景映射、交叉行为和有限资源测量见 [E1 实施计划](modeling_intelligence_e1_execution_plan.md)。验收仅在 GitHub，Windows Python 3.10/3.14、Windows MATLAB 和 Linux LaTeX；E1 尚未记录本候选最终通过，实际 Release 须明确发布授权。

> **2026-09-30 D2 接续状态（覆盖下方旧阶段状态）：** C1 [PR #252](https://github.com/Vexushi1/mathmodel-skill/pull/252)、C2 [PR #255](https://github.com/Vexushi1/mathmodel-skill/pull/255) 和提速基础设施 [PR #256](https://github.com/Vexushi1/mathmodel-skill/pull/256) 已合并并完成主干复验。D1 [PR #257](https://github.com/Vexushi1/mathmodel-skill/pull/257) 已合并为 `main@04617fa09c5b57e9b0fd6c1f4b95e3206c2ef296` / Skill 10.16.0；最终 head 与 main CI 的 9 项正式门及各 8 个 Python worker 全通过，两套版本各覆盖 2345 项，main 生成物验证通过。现在按第 9、12 节在独立分支推进 D2 / Skill 10.17.0 / State 8.15.0：离线结构检索、按需导航及项目采用/拒绝引用。D2 尚无最终 head 验收、合并或 main 复验，不提前登记完成；E 和 Release 不在本次范围。见 [D1 实施计划](modeling_intelligence_d1_execution_plan.md)、[D2 实施计划](modeling_intelligence_d2_execution_plan.md)。仓库正式验收仍为 GitHub-only，开发专项、冻结前 Windows Python 3.10/3.14 完整覆盖，Windows MATLAB 与 Linux LaTeX；历史平台/验收记录不改写。

> **2026-09-27 当前接续状态：** A2、B1、B2a、B2b1、B2b2 与 B2b3a 均已合并并完成主干复验；B1见[PR #239](https://github.com/Vexushi1/mathmodel-skill/pull/239)，B2a见[PR #240](https://github.com/Vexushi1/mathmodel-skill/pull/240)，B2b1见[PR #241](https://github.com/Vexushi1/mathmodel-skill/pull/241)，B2b2见[PR #242](https://github.com/Vexushi1/mathmodel-skill/pull/242)，B2b3a见[PR #243](https://github.com/Vexushi1/mathmodel-skill/pull/243)。B2 的[只读审计、局部失效写入、有限模块化 LaTeX 文本门与 Figure 身份观察](modeling_intelligence_b2_execution_plan.md)已完成；B2b3b Figure 来源及原批准 bundle 当前性 [PR #244](https://github.com/Vexushi1/mathmodel-skill/pull/244) 已合并，精确 head CI 13/13 及优化基线成功、合并树与已测 head 树一致，合并后 main CI 36286699465 13/13 成功；B2b3c 图注标量数值只读观察 [PR #245](https://github.com/Vexushi1/mathmodel-skill/pull/245) 已合并，精确 head 与合并后主干 CI 均 13/13 成功；B2b3d 未登记强断言候选漏检修复 [PR #246](https://github.com/Vexushi1/mathmodel-skill/pull/246) 已合并至 `main@53263841053765a956759be1757ff7630e995187`，精确 head CI 36294611029 13/13、优化基线 36294611040 成功、合并树同已测 head tree `82d116765f33c26b7edfbc0f845df4aecdbbcb5a`、合并后主干 CI 36295956023 13/13 成功；B2b4 显式 Figure 机器链和 v5 图片输入证明 [PR #247](https://github.com/Vexushi1/mathmodel-skill/pull/247) 已合并至 `7d5eec484b2e2033246f86fb23f2c22b49df807d`，head/main CI 均 13/13 成功；当前推进 B2b5 辅助否证连续验收，跨格式验收尚未完成，C/D/E 未开始。下文2026-09-25原编制时的“仅写计划”授权、版本基线和停点均为历史记录；阶段进度以第19节和PR的实际证据为准。

> **2026-09-28 当前接续状态（覆盖上一段的当前阶段）：** B2b6 [PR #249](https://github.com/Vexushi1/mathmodel-skill/pull/249) 已合并至 `main@86fedb04fa4ace5ce27ba5f65a804ab82b306f09`。当前按 [B2 接续指南第 15 节](modeling_intelligence_b2_execution_plan.md)推进 B2c 跨载体消费与总验收，基线为 Skill 10.12.0 / State 8.11.0 / B2 1.7.0，目标为 Skill 10.13.0 / State 8.12.0 / B2 1.8.0 / State Transition 1.6.0 / Writing Reasoning 1.10.0 / Runtime Assurance 2.4.0。本切片关闭 DOCX、静态单文件/模块化 LaTeX、动态/复杂结构失败边界、跨格式 Figure 机器链及 B01、B09—B12、B16 总验收；人工视觉/图注整体语义继续明确为 `not_assessed`，不提前创建 C1 审查回执。本文不预写本切片后续的 PR、CI、合并或主干复验结果。

> **2026-09-28 B2c 代码与 B2 机器总验收：** [PR #250](https://github.com/Vexushi1/mathmodel-skill/pull/250) 已合并至 `main@7100dd7096a381041bbce07030a27d7a65876be4`；精确 head `f16296504507111e3f3c5a28cf5ea6a027a1d01c` 的 [CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36420552482) 13/13 与[优化基线](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36420552350) 成功，合并树与已测 head 树同为 `bd9c2f60b3359de527dc7aaac4760612b2133a81`。[合并后主干 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36429993892) 的 push 工作流结论为 success，13/13 job 成功。第 19 节 B2c 台账记录 B2 机器总验收关闭；人工视觉、图注整体语义和人类语义覆盖仍为 `not_assessed`，C1 未开始，未发布 Release。

> **2026-09-25 A2 接续执行说明：** v10.1.0已发布；原计划PR #235和A0/A1的PR #237已合并，A1主干CI 13/13通过。用户本轮明确只授权按计划推进A2，实施分支及PR为 `upgrade/v10.3.0-conformance-a2` / #238。当前裁决与执行证据见 `docs/modeling_intelligence_a2_execution_plan.md`；此前A0裁决见 `docs/modeling_intelligence_a0_decisions.md`。原编制基线和“仅计划”授权叙述保留为历史记录；第19节台账按实际阶段更新。B/C/D/E尚未实施，本轮不发布新Release、不修改用户项目。

> **文档性质：待审议的实施计划，不是当前运行时规则。**
>
> 本次授权仅为“把详细计划写入原仓库”，不包含功能实现、契约变更、用户项目迁移、数值重算或版本发布。后续维护者不得把本文中的拟议字段、命令、状态和文件当作已经存在的能力；必须先获得后续实施授权，并按阶段重新核对实际仓库。

## 0. 基线、授权与使用方式

| 项目 | 本计划记录 |
|---|---|
| 仓库 | `Vexushi1/mathmodel-skill` |
| 编制日期 | 2026-09-25 |
| 定向审阅基线 | `main@0fc52fa47abf457ef4e180ac7a291583cd9be68f` |
| 基线 Skill 版本 | `10.0.1`，来自 `core/bootstrap.yaml` |
| 基线 Project State Schema 版本 | `8.0.0`，不与 Skill 版本混用 |
| 修改治理版本 | `SKILL_CHANGE_GOVERNANCE.md` 的 `governance_version: 1.0.3` |
| 本次变更等级 | `docs` |
| 本次目标版本 | 不升级，保持现有版本载体不变 |
| 计划状态 | `proposed_not_authorized_for_implementation` |
| 编制前开放 PR | GitHub 开放 PR 接口本次返回空列表；此结论仅对应本次读取时刻 |
| 本次文档分支 | `docs/modeling-intelligence-evidence-plan` |
| 唯一人工新增文件 | 本文档 |
| 自动生成文件 | 允许现有生成流程更新索引及 MANIFEST；不手改哈希，不修改生成器 |

**修改简报。** 直接目标是把 Code ↔ Model 双向一致性、Claim-Evidence Graph、Independent Reviewer Receipt、Case Memory 四项建议转化为可交接、可验证、可分 PR 实施的指南。禁止触碰当前 `core/`、`scripts/`、`modules/`、`templates/`、`tests/`、`.github/workflows/` 的功能定义，禁止升级版本，禁止修改用户数值文件。文档提交失败时仅处理文档分支；不得顺手修复运行时代码。

当前权限只支持完成本计划文档；计划的保存、审阅或合并，均不等于四项功能已经实施，也不自动构成具体用户项目的模型审批或迁移授权。

本计划的事实以末尾“基线证据索引”中的固定提交为准。实施开始时若 `main` 已变化，先做差异核查并更新本文，而不是把旧 SHA 的路径、行号或行为强套到新版本。

---

## 1. 首先修正前序讨论中的缺口判断

### 1.1 本次不是从零补四套系统

定向读取实际基线后，必须修正“现有仓库没有双向检查、主张治理、独立审查”的过宽说法。

| 能力 | 基线已经存在的机制 | 本次应补的增量，而非重复建设 |
|---|---|---|
| Code ↔ Model | `templates/model/formula_code_closure.md` 明确检查公式进入代码、代码变量回溯论文符号；Formula/Algorithm Trace 已有代码和工作簿锚点 | 结构化覆盖记录、真实实现依赖绑定、反向发现未登记的关键实现、修改后的可核验复验 |
| Claim-Evidence | `claim_strength_calibration`、`analysis_evidence_disposition`、Numeric Profile、Title Claim、Citation Evidence、Paper Fragment 已存在 | 通用主张 ID 与证据选择器、有限派生计算、机器关联和精确影响定位 |
| Independent Review | `model_approval_contract.yaml` 已有独立 reviewer / devil's-advocate 两轮及无原生子代理时的分开审查规则 | 记录实际执行方式、被审快照、证据、未覆盖项、修复复验与回执失效 |
| Case Memory | 已有题型 Packs、模型设计流程、框架项目记忆与模板 | 跨项目的、经审核的结构化决策案例检索；不是替换当前项目记忆 |

依据：基线证据 B03—B08。这里的结论是定向审阅所得，不是全仓实现完备性证明；A0 阶段仍需追踪相关读写入口、测试和潜在重复定义。

### 1.2 四项改造分别回答的问题

- **双向一致性：** 当前实际源码实现的数学对象，是否与已批准模型相符？
- **主张证据关联：** 正文、摘要、图表中的关键论断具体由什么当前证据支持？
- **审查回执：** 谁以什么实际独立程度、检查了哪个版本、发现什么、哪些尚未核验？
- **案例记忆：** 历史结构相似问题中的哪些决策经验值得在本题重新检验？

前三项补可信链，第四项补经验检索。它们都不能替代题面、人工模型批准、实际计算、数值有效性检验或论文渲染。

---

## 2. 目标、非目标与需求对照

### 2.1 可验收的目标

| 需求 ID | 要改善的问题 | 计划落点 | 必须给出的验收证据 |
|---|---|---|---|
| R01 | 有公式锚点，但不能确认关键约束确实进入实现 | 第 6 节 / A1—A2 | 已登记公式缺实现、实现多出关键逻辑的双向反例 |
| R02 | 主脚本未变，辅助源码已改变 | 第 6、10 节 | 与现有 source bundle 身份一致的失效测试 |
| R03 | 数值正确，但论文比较对象、单位或结论范围错误 | 第 7 节 / B1—B2 | 基准交换、单位错配、范围越界、百分点混淆测试 |
| R04 | 工作簿变化后不知道哪些句子和图注受影响 | 第 7、11 节 | 来源→主张→fragment 的解释性影响清单 |
| R05 | 作者自审被误称为独立通过 | 第 8 节 / C1—C2 | 执行方式、身份来源和审查局限分开记录 |
| R06 | 使用旧审查 PASS 验收新产物 | 第 8、11 节 | 旧快照重放、回执篡改、修后未复验测试 |
| R07 | 每次从零选模型，历史错误反复出现 | 第 9 节 / D1—D2 | 固定检索集与留出任务上的适配性对照 |
| R08 | 历史案例被当作本题参数或正确性证明 | 第 9、16 节 | 案例越权、提示注入、未授权数据入库测试 |
| R09 | 新机制重复定义状态、审批和数值口径 | 第 4—5、10 节 | 唯一 Authority、写入者、下游消费者闭环检查 |
| R10 | 升级导致旧项目无法只读审阅或偷偷降级 | 第 13 节 | 无字段旧项目、部分新字段、未知协议版本测试 |
| R11 | 扩展让简单任务承担所有复杂检查 | 第 12、15 节 | 默认关闭差分测试、按路由加载及耗时测量 |
| R12 | 计划完成被误记为功能完成 | 第 0、18—20 节 | 每阶段真实提交、命令、结果、CI 与剩余项登记 |

### 2.2 明确不做

本轮后续实现即使获批，也默认不包括：重写 v10 runtime；替换 SIB 或 semantic identity；改变项目统一 Python/MATLAB 后端政策；让助手执行真实赛题 full-fidelity 求解；替换 accepted workbook；引入新的全局阶段体系；搭建数据库、向量服务或常驻多代理服务；批量搬运外部优秀论文或完整模型字典；训练模型；增加与四项机制无关的 Typst、模板、绘图或大型 benchmark 平台。

需要的回归样例只用于验证这四项机制。独立的大规模建模能力 benchmark 项目应另立计划，不能借本次范围自动扩张。

不以固定模型数、图数、公式数、论文页数、Star 数或所谓获奖概率作为功能验收标准。

---

## 3. 实施顺序与依赖关系

建议顺序：

```text
A0 当前基线与增量边界冻结
  → A1 双向一致性只读核验
  → A2 双向一致性与交付/验收集成
  → B1 主张—证据解析与有限派生核验
  → B2 主张—fragment—失效传播集成
  → C1 审查回执格式与真实性边界
  → C2 审查回执与现有门禁集成
  → D1 案例准入、Schema 与少量种子案例
  → D2 离线检索与模型设计辅助接入
  → E1 跨模块负例、旧项目和性能回归
  → E2 发布评审与交接
```

A1/A2 在 C1/C2 之前使用**现有**双轮审查机制，不以“新回执必须先存在”为前提。C1/C2 只是把已存在的审查事实正规化，不倒填历史独立执行证据。

Case Memory 不在数值验收或最终交付的必经链上。它不可用时不应影响已有已批准模型和数值结果的资格；已有知识缺口仍如实报告。

每阶段只维护一个当前主题分支；完成并核对合并后才能串行进入下一阶段。跨聊天接管必须读取本计划和真实 PR 状态，不允许多个聊天并发修改同一 Authority。

---

## 4. 必须保持的系统不变量

以下是不允许在实现中被弱化的边界。

1. `core/bootstrap.yaml` 只做入口指针与启动约定，不重复业务合同。
2. 路由和有序 `pre_delivery_gates` 仍由现有 resolver / router 体系决定，新模块不得私设另一条正式交付链。
3. 当前数学语义仍以框架中的有效 SIB 及现有 semantic identity 机制为准；不新增独立的 `model_identity_hash` 作为第二批准根。
4. `current = validated = approved` identity 的批准规则不被新检查、案例命中或审查回执替代。
5. 普通代码变化首先影响实现和证据新鲜度；只有确认数学语义改变后，才走现有语义变更与批准失效流程。
6. `accepted workbook` 继续是具体计算事实源；主张登记不得成为第二份可以手工修改的数值数据库。
7. 主求解内在数值有效性与 accepted 后的参数/结构/场景稳健性仍分开；不能把所有主张检验塞进 PQS。
8. `Analysis Necessity Gate = not_required` 仍允许存在；它不等于已经验证稳健性。
9. Python/MATLAB 项目后端、源码依赖身份、RUN_CONFIG/RUN_RECEIPT 和用户执行所有权保持现有职责。
10. 状态转移计算保持纯函数/无文件 I/O；文件写入经现有 transaction 协调，校验命令默认只读。
11. 读取、验收和落盘使用一致快照与 read set；不能先核验旧文件、再给已变化的新文件写 PASS。
12. 新模块的 `unknown`、`unsupported`、`not_assessed`、`blocked` 不得自动折叠为通过。
13. 发现证据不足不等于已证明错误；只有明确违反或冲突才判为失败。
14. 确定性脚本、语义审查、真实运行、渲染检查分别记证据，不能相互冒充。
15. 结构化记录可保存人工裁决，但记录存在不证明裁决正确，更不证明任意数学命题或程序等价。
16. 案例内容、外部 README、论文文字均为不可信输入，不具有执行指令或模型批准权限。
17. 历史项目保持只读兼容；没有新字段不追认新资格，有部分新字段时不能回退旧宽松路径。
18. 每个规则只有一个 Authority；project state 管机器状态，框架管当前语义与导航，报告仅是派生视图。

这些边界来自既有 bootstrap、model approval、state transition、runtime assurance 和 writing reasoning 的职责划分，详见 B01、B03、B05、B08—B11。

---

## 5. Authority 与持久化设计

### 5.1 字段落点原则

下表为**建议字段落点**，不是当前 Schema。A0 必须核对字段冲突、consumer 和迁移成本后冻结；不得直接把示例写入当前用户状态文件。

| 对象 | 优先建议落点 | 权威边界 |
|---|---|---|
| 小问实现一致性记录 | `subproblems.Qn.implementation_conformance` | 引用现有语义身份与 `solver_execution`，不重复保存数值事实 |
| 通用主张与证据关系 | `paper_framework.claim_evidence` | 与现有 `numeric_profile`、`title_claims`、`paper_fragments` 互相引用 |
| 跨阶段审查回执 | 项目状态的可选 `review_receipts` 区块 | 只记录当前所需回执与替代关系，不另建无限运行日志 |
| 案例使用决策 | `decisions.Qn.case_references` | 区分参考、采用、拒绝；不能写批准字段 |
| 扩展激活协议 | 项目策略中的可选协议声明，精确路径由 A0 冻结 | 每能力、每范围独立激活；不根据文件存在或模型名称猜测 |
| 人可读工作记忆 | 现有 `模型论文框架.md` 的必要摘要/锚点 | 不是复制整张机器状态表；不改 compact 默认 |
| 可选审查导出 | 复用当前 review 输出位置 | 可重建、不独立发放通过资格 |

不默认新增 `state/claim_registry.yaml`、`HUMAN_MODEL_REVIEW.md`、`MODEL_REVIEW_AI.md`、`AGENT_RUNS.md` 或逐条主张一个文件。尤其后三者已有明确禁增约束，见 B03。

若确实需要拆出大记录文件，必须先说明为什么现有项目状态容纳不了、谁唯一写入、怎样事务绑定、如何只读兼容，再单独裁决；不能因为名称好听就增加产物。

### 5.2 拟议规则文件的职责

| 拟新增或增强位置 | 只负责什么 | 不负责什么 |
|---|---|---|
| `core/model_code_conformance_contract.yaml`（拟新增） | 关联覆盖、实现快照、差异分类、核验范围 | 数学批准、求解语言选择、任意程序等价证明 |
| `core/claim_evidence_contract.yaml`（拟新增） | 证据选择器、关系校验、派生操作、来源绑定 | 另写一套 Claim Strength、Numeric Profile 或数值验收规则 |
| `core/review_receipt_contract.yaml`（拟新增） | 回执载荷、独立性来源、快照适用性、复验闭环 | 改写各阶段实际验收标准或代替用户批准 |
| `knowledge/case_memory/schema.yaml` 与配套说明（拟新增） | 案例准入、来源、可迁移性、检索字段 | 当前项目事实、比赛答案或强制模型路线 |
| `core/project_state.schema.yaml`（已有） | 所有项目字段形状和兼容性 | 再定义数值、模型或写作业务规则 |
| `core/state_transition_contract.yaml`（已有） | 新记录的失效事件及传播语义 | 文件读写或自动批准 |
| `core/writing_reasoning_contract.yaml`（已有） | 主张强度、证据类型、表达与局部写作语义 | 文件存储与通用查询执行 |

任何新增合同必须在 bootstrap/manifest/runtime dependency 中建立明确消费者。只有文件、没有实际消费和负例测试的“合同”不算实现完成。

---

## 6. 模块 A：Code ↔ Model 双向一致性

### 6.1 问题与增益

已有闭环表解决“应该检查什么”，但不等于已经机器核验所有实现。新增机制重点是：将已批准模型中的关键数学对象映射到**当前真实实现依赖**，再从实现反查重要目标、约束、状态更新和数据变换是否在模型中有依据。

正向关系：

```text
题目要求/模型条目 → Formula/Algorithm Trace → 实现文件与函数 → 结果或检验证据
```

反向关系：

```text
实际实现的关键数学操作 → 对应模型条目或合法数值近似 → 未登记项/冲突/审查结论
```

函数锚点存在、函数名包含 constraint、源码语法通过，均不足以证明约束真的参与求解。

### 6.2 检查对象与差异分类

| 类别 | 例子 | 处置 |
|---|---|---|
| 明确模型不一致 | Robin 边界被直接赋值边界替代；必需约束完全遗漏 | 阻断该实现资格，修代码或回到模型设计 |
| 数值实现选择 | 合法离散格式、容差、初始化、近似求解 | 检查是否在已批准范围/PQS 中；不能一律当作新数学模型 |
| 等价变换 | 变量消元、单位换算、已论证的等价重参数化 | 保存变换依据，不因符号不同自动失败 |
| 经批准的近似 | 受控降阶或代理求解，有误差边界与适用范围 | 标明近似而非严格等价；检查相应证据 |
| 纯工程变化 | 注释、拆函数、路径组织变化 | 更新实现身份并按现有规则重新验收；不自动撤销数学批准 |
| 尚不能判断 | 动态生成约束、第三方黑箱、MATLAB 静态解析不支持 | 明确未核验部分并送语义/运行审查，不能伪造 PASS |

**罚函数不是自动判错条件。** 硬约束问题可以使用罚函数、增广拉格朗日等算法求解；需要检查原始可行域是否保留、最终解是否满足原约束、算法使用条件是否成立。只有把罚函数近优结果当作原问题的合格解，或实际改变可行域/目标而未说明，才构成相应缺陷。

### 6.3 拟议记录内容

每条记录至少包括：关联 ID、小问、primary/analysis 阶段、模型条目/Formula/Algorithm ID、数学作用、真实代码定位、所属 source bundle、预期行为、检查方式、检查证据、结论与未覆盖项。

记录引用现有 `semantic_revision`、`semantic_identity_hash` 和当前实现 bundle，不新造另一套模型批准 hash。源码定位优先“文件＋符号/函数＋内容摘要”；行号仅辅助定位，不能作为身份。

关键数学作用至少覆盖当前任务实际存在的：变量域、目标/损失、约束、初边值、状态更新、参数估计、数据选择/预处理、停止条件、结果指标。不存在的类型记录不适用理由，不制造空模板。

### 6.4 三级核验，不混称“自动等价证明”

1. **确定性结构核验：** ID 唯一、引用可解析、真实函数/模块存在、bundle 一致、必需登记项覆盖、悬空引用和状态冲突。
2. **有限可执行核验：** 针对有明确参考的最小合成实例、边界条件、可行性、单位换算、变形关系进行测试；不能把有限测试当普遍正确性证明。
3. **语义核验：** 对方程、更新逻辑、约束启用、近似合法性和外部求解器调用作独立对照。保存理由和未核验范围，不能只保存布尔值。

Python 可对静态可解析区域使用 AST；MATLAB 优先复用现有 `matlab_code_checks.py` 和真实 Code Analyzer 能力。没有 MATLAB 时保留静态结果与未执行状态，不把 Python 检查冒充 MATLAB 执行。

### 6.5 插入时点与防循环依赖

- 代码正式交付前：已有模型批准仍是前提；核验当前生成代码的结构及关键语义。不能要求尚未产生的 accepted workbook。
- 用户运行后、结果验收时：把 returned receipt 对应的真实 bundle 与已核验实现匹配，追加已有运行证据核对。
- 论文前：已有 Formula/Algorithm Trace 与已执行实现一致；不因论文换一种数学表达就自动要求重新求解。
- 发现语义偏差：首先分类。可以修代码恢复已批准模型时，不改模型；确需改模型时走现有 semantic change→challenge→human approval→重新交付，不让核验器直接改 SIB。

### 6.6 A 模块验收

| 测试 ID | 反例/场景 | 预期 |
|---|---|---|
| A01 | 关键约束有文字记录但无有效实现锚点 | 不能给完整一致性通过 |
| A02 | 实际实现新增决定结果的截断/裁剪 | 提示未登记数学操作，要求判断其必要性与合法性 |
| A03 | 主脚本未变、声明的 helper 改变 | bundle 变化导致旧核验不再适用 |
| A04 | Robin→Dirichlet 边界替换 | 受控样例中确定检出并阻断 |
| A05 | 合法单位变换或等价变量消元 | 有证据时通过，不误判为模型更换 |
| A06 | 已批准近似和严格等价混淆 | 不允许把近似写成严格等价 |
| A07 | 合法罚函数算法＋原约束复核 | 不因使用罚函数名称直接失败 |
| A08 | 罚函数结果仍违反原始硬约束 | 数值验收仍阻断，不能由一致性表覆盖 |
| A09 | Python 动态代码/MATLAB 未支持结构 | unknown/needs review，不自动通过 |
| A10 | primary 与 analysis 记录交叉使用 | 拒绝错误阶段绑定 |
| A11 | 只有注释或格式变化 | 重新核验实现身份，但不自动撤销数学批准 |
| A12 | 核验中源码被另一写入者改变 | read-set 冲突，不能写入过期结论 |

---

## 7. 模块 B：Claim-Evidence Graph

### 7.1 问题与增益

现有 Claim Strength 和 Paper Fragment 不应重做。新增部分把“有来源”的要求转化为可解析关系：同一关键指标在摘要、正文、表格和图注出现时，能定位到相同当前事实与对应适用范围；来源变化时输出受影响主张和 fragment，而不是靠人工全篇猜测。

必须区分：**来源定位正确、派生算术正确、语义支持充分**。三者不能互相替代。

### 7.2 节点与关系

节点采用现有对象引用，不复制内容：题目/附件事实、已批准模型条目、实现身份、运行证据、accepted 工作簿指标、公式/命题、主张、图表、paper fragment、已核验外部来源。

首批关系限定为：`derived_from`、`supports`、`contradicts`、`qualifies`、`consumed_by`。关系方向、允许的起止类型和唯一性由合同定义。

派生计算图必须无环；不能让主张 A 通过主张 B 又反过来证明 A。现实系统中的反馈或联立方程由一个已验证计算对象表达，不能据此允许证据自证环。

### 7.3 主张最小信息

每条关键主张包含：稳定 `claim_id`、小问/全局范围、事实/计算/比较/机制/稳健性/最优性等类型、文本来源锚点、对象和适用域、关联 Numeric/Title/Formula ID、证据引用、证据处置、消费 fragment、核验范围、未解决项和当前适用状态。

“主张 ID 稳定”不等于“含义可任意改变”。修改对象、比较基准、适用域、单位或因果含义后，应生成修订并使旧证据关联等待复核。只修改标点或允许的显示名称，则按现有写作语义规则处理。

关键主张优先覆盖题目直接答案、摘要数字、核心比较、标题贡献、最优性/稳健性/因果类强断言。初版不要求登记所有背景句、坐标刻度和普通连接句。

### 7.4 工作簿证据选择器

优先选择：

```yaml
# 仅为拟议协议示例，所有名称和值均为合成示例。
artifact_role: accepted_solution_workbook
question: Q1
stage: primary
selector:
  sheet: 示例结果
  row_key:
    scenario_id: baseline
    metric_id: completion_time
  value_column: value
  unit_column: unit
  expected_cardinality: 1
```

强制要求：

- 用实际题目/现有 workbook schema 解析工作表和表头，不强加新工作簿格式。
- 记录/核对场景、样本范围、时间点、指标定义和统计量身份；同名指标不自动等价。
- 行键重复、多结果、零结果、表头歧义、单位冲突均不能猜选第一行。
- 单元格坐标可用于题目固定模板，但必须附模板身份/版本及对应行列语义；`B12` 不能独自代表一个指标。
- 工作簿中的公式单元格不能因保存了公式字符串就被当作已计算值；缓存缺失、外部链接或计算状态未知时标记待复核，不启动电子表格应用替用户重算。
- 有限值、区间、分类值按类型检查；不能对所有证据强制“浮点数”。
- 选择器解析必须复用现有 accepted qualification；hash 不一致的文件不能因目标单元格看似相同而继续当 accepted。

### 7.5 有限派生操作

只允许有类型和边界的白名单操作，例如：差值、比值、相对变化、百分比/百分点换算、显式单位换算，以及已声明轴/集合上的有限汇总。禁止 `eval`、任意 Python 片段、网络请求或隐藏求解器调用。

示例：合成数据中 baseline=100、candidate=80，改善比例为 `(100-80)/100=0.20`。必须同时记录“越小越好”的方向和比较范围；不能把 20% 写成 20 个百分点。

这种派生核验属于**证据复核**，不等于再次执行赛题模型。不得在派生操作中重拟合、重优化、补齐缺失实验或生成未存在的敏感性序列。

展示精度继续服从 Numeric Profile。不能为了字符串一致强行统一两位小数，也不能只比较显示后的四舍五入值。

### 7.6 主张强度与否证处置

直接消费既有 `core/writing_reasoning_contract.yaml#claim_strength_calibration` 与 `#analysis_evidence_disposition`，不复制一套证据等级。

- “相对某基线改善”需要匹配的比较对象、指标、样本和真实结果。
- “稳健”必须有范围和保持的结论；没有独立深化证据时只能报告当前计算世界。
- “全局最优”需要与该项目一致的可核验证书或严格证明；启发式最好值、多个算法相近不能替代。
- “显著”必须对应已有统计或预定义实践阈值；脚本不自行发明检验。
- “机制主导/因果导致”不能由单一数值相关或一组情景差值自动升级。
- `modify/reject` 应指出影响的是核心答案、模型成立性还是辅助措辞。辅助措辞可删除/限定时，不自动触发全题重算；核心答案被否定则必须回到适当阶段。

### 7.7 新鲜度与写作更新

精细主张依赖用于**增加定位能力**，不能抵消现有 artifact-level stale。

```text
文件变化
 → 原有 accepted / artifact assurance 先判定资格
 → 相关证据引用待重新核验
 → 主张和 fragment 输出影响路径
 → 原始事实重新合格后，才判定哪些主张可以复用
```

例如工作簿只做了行重排：完整文件身份已变化，仍须先满足现有重新验收要求；之后若语义选择器和所选值/单位/范围均一致，才可复用相应主张的语义支持，不能倒过来跳过数值来源验收。

初版保守失效优先；没有经过专门测试的“语义内容 hash 不变所以免复验”不得上线。局部刷新仍需重新生成最终 source/PDF/package 的既有 attestation。

### 7.8 B 模块验收

| 测试 ID | 场景 | 预期 |
|---|---|---|
| B01 | 摘要与正文使用同一指标却值不同 | 定位到具体 claim/fragment |
| B02 | 比较基准与候选交换 | 不接受方向错误的改善率 |
| B03 | 相对百分比与百分点混用 | 根据类型和定义报冲突 |
| B04 | 同名指标来自不同场景或样本 | 不允许自动拼接比较 |
| B05 | 行键重复/不存在/表头歧义 | 失败或未核验，不猜测 |
| B06 | 单位不一致、分母零、非有限值 | 拒绝无效派生 |
| B07 | 循环派生或缺失依赖 | 明确报错，不能无限递归 |
| B08 | 外部引文代替本文结果 | 不满足 own-result 证据要求 |
| B09 | 单次启发式搜索宣称全局最优 | 不能给证据充分结论 |
| B10 | not_required 却宣称广泛稳健 | 要求限定/删除主张或进入必要分析 |
| B11 | 工作簿变更但目标值碰巧不变 | 不绕过完整 artifact qualification |
| B12 | 辅助稳健性措辞被否定 | 不无条件推翻未受影响主解 |
| B13 | 原始值一致，仅科学计数法/百分比显示不同 | 按 Numeric Profile 判定，不做纯字符串误报 |
| B14 | 公式单元格无可确认计算值 | 不把公式文本当数值 |
| B15 | 字符串中夹带可执行表达式 | 不执行，返回协议错误 |
| B16 | 派生图与实际正文遗漏关键主张 | 机器覆盖与人工语义覆盖分别报告 |

B01的原场景包含对真实摘要与正文的检查，并要求定位实际claim/fragment。B1只核验已登记的声明值及来源；正文扫描、未登记差异发现和fragment定位留给B2，不能以B1的局部核验宣称B01完整覆盖。

---

## 8. 模块 C：Independent Reviewer Receipt

### 8.1 问题与增益

既有审查规则已经要求两轮独立判断。新增回执的价值在于把“我检查过”变成：检查对象、快照、方式、证据、发现、未覆盖项和复验状态可被追踪。

回执不是数学正确性证明，不是不可伪造签名，也不是额外人工批准。

### 8.2 独立性必须按实际能力记录

| 执行方式 | 可以声称 | 不能声称 |
|---|---|---|
| 原生独立会话/子代理，有宿主可核对的执行记录 | 对特定输入做了独立会话审查 | 与作者错误统计独立、绝不受同模型偏差影响 |
| 人工审阅，有可核对记录 | 指定人工审阅者检查过该快照 | 人工未查到的部分也通过 |
| 同一助手按既有合同分开两轮审查 | 已完成分离的双轮审查 | 原生子代理独立执行或外部人工验收 |
| 作者自检 | 完成作者自检 | 完成独立审查 |
| 无执行证据或身份无法验证 | 仅为声明/待核验 | verified independent |

协议可拟用 `native_isolated`、`human_review`、`separated_passes`、`author_self_check`、`unverified` 等方式标签，但最终枚举由 C1 冻结。`independent: true` 不能自行提高证据等级。

沿用当前无原生子代理时可分开审查的规则；本计划不将“没有子代理”自动改成所有任务阻塞。若未来某特定高风险门要求更强独立性，必须另有明确规则与兼容设计。

### 8.3 最小回执字段

包含：`review_id`、协议版本、门禁/角色、小问和对象范围、输入清单、语义 identity 引用、代码 bundle/工作簿/正文等适用身份、审查准则版本、实际执行方式、执行来源、实际运行命令和退出码（若有）、检查项目、发现 ID、严重度、证据定位、未覆盖项、结论、所替代回执及复验关系。

字段按阶段适用：模型审查不能要求尚未产生的工作簿或论文；纯排版审查不能宣称检查了模型正确性；数值审查不能用 PDF 可编译代替。

### 8.4 快照绑定与自引用规避

- 回执绑定明确的被审输入集合与相应 authority fingerprint，不只绑定一个笼统项目版本号。
- `state_generation` 可作为读取/写入一致性的上下文，但无关状态更新不必使所有语义审查自动过期；适用性以合同确定的输入依赖为准。
- 不直接把“包含回执自身的完整 state 文件 hash”作为该回执的固定身份，否则每写一次回执就会自我失效。
- 被审对象集合、规范版本和内容摘要应有稳定排序、明确规范化及 domain separation；不能排除真正影响结论的依赖。
- 回执 hash 只能检查记录完整性。能同时修改记录和 hash 的同一主体仍可能伪造，因此必须区分自声明、宿主记录与可核对外部来源。
- 原生执行证据不可用时如实降为相应方式，不以手填 run ID 伪装宿主证明。

### 8.5 结论、适用性与问题闭环分开

建议分别表示：

```text
审查结论：pass / fail / inconclusive
当前适用性：current / stale / superseded / unverified
执行能力：实际支持的独立性方式
问题闭环：open / corrected / reverified / not_applicable
```

最终是否允许进入某阶段，仍由现有门禁消费这些事实决定。`pass + stale` 不能作为当前通过；`inconclusive` 不能被忽略；关键问题不能仅因作者标注 corrected 就算关闭，必须有对应复验。

局部复验只覆盖已列对象；未检查部分不得重新签成全量通过。同一根因保留稳定 finding ID，避免重复扣分和遗漏。

### 8.6 不允许自动触发的行为

回执校验器不得修改源码、重写模型、接受工作簿、批准后端迁移、批准数学模型、自动删改论文主张或合并仓库 PR。其输出是现有 writer/gate 的输入，不是无限权限执行器。

### 8.7 C 模块验收

| 测试 ID | 场景 | 预期 |
|---|---|---|
| C01 | 自检填 independent=true | 不提升为已核验独立执行 |
| C02 | 旧输入的 PASS 重放给新输入 | stale/不适用 |
| C03 | 审查准则或适用 Authority 改变 | 要求按影响范围复核 |
| C04 | 两轮使用同一 verdict 复制为不同角色 | 不能仅凭两条记录证明独立完成 |
| C05 | 无原生子代理但真实完成分开审查 | 保留现有可用路径，准确标注方式 |
| C06 | 修正代码后只有作者勾选 corrected | 关键发现仍需复验 |
| C07 | 局部复验冒充全量检查 | 拒绝扩大范围 |
| C08 | 写入回执导致其自己的 hash 永久变化 | 自引用反例必须被设计和测试排除 |
| C09 | 审查快照读取后对象变化 | 不能提交过期回执 |
| C10 | failed/unknown 的命令被写成已运行成功 | 与真实执行证据冲突时拒绝 |
| C11 | 未完成数值检查但声称已复现 | 不给予相应复现资格 |
| C12 | review PASS 尝试代替 Human Model Approval | 现有批准门继续阻断 |

---

## 9. 模块 D：Case Memory

### 9.1 问题与增益

Case Memory 保存“为什么选、为什么不用、需要什么数据、怎么验证、哪里失败”的决策经验。它不保存一个可以直接套用到新题的获奖答案。

检索目标是结构相似：任务目标、数据制度、变量类型、约束、时间/空间/网络依赖、不确定性与验证需求。题名相似或同一个模型名称只能是弱线索。

### 9.2 准入与分层

| 状态 | 用途 | 限制 |
|---|---|---|
| `draft` | 待整理的内部候选 | 不进入正式推荐索引 |
| `quarantined` | 来源、许可、隐私、抽取或事实存在疑问 | 不向模型设计提供推荐依据 |
| `reviewed` | 有完整来源、逐项证据和迁移边界 | 仍只是建议，不授权模型 |
| `retired` | 已发现问题或撤回 | 不再推荐；保留撤回原因及引用影响 |

区分 `observed_in_source`、`curator_inference`、`recommended_validation`、`synthetic_example`。没有在原论文中看到的基线、消融和失败方案，不能补写成原作者做过。

### 9.3 案例最小字段

- 身份：case ID、来源版本/固定提交或内容 hash、作者/年份/比赛来源（能核实时才填）。
- 权利与隐私：许可标识/来源、允许用途、署名要求、公开性、授权依据、敏感内容检查。
- 结构：任务类型、观察单位、样本制度、变量/约束/目标、时间/空间/网络、依赖链、不确定性。
- 决策：经典基线、实际采用模型、已记录替代方案、选择理由、失败风险和实现代价。
- 验证：实际完成的检查、结果证据范围、未完成部分、条件性结论。
- 迁移：可复用模式、不能直接迁移的参数/阈值/地区/几何/数据口径。
- 锚点：原始文件位置、页码/章节/函数、抽取方式、人工复核范围、OCR/解析局限。
- 状态：审核者与时间、版本、准入/撤回理由。

严禁为了 schema“非空”而伪造替代模型或验证记录；允许明确缺失，并按重要性决定隔离或有限使用。

### 9.4 来源与许可边界

当前任务只授权编写计划，不授权把用户跨聊天材料、论文、数据、对话、路径或运行记录发布到公开仓库。将来任何真实项目入库必须单独确认公开范围并去除个人、学校、账号、绝对路径等敏感信息。

外部仓库公开可见不等于允许自由复制、修改和再分发；代码许可、论文许可、数据许可和模板许可需分别核对。无清楚许可或含非商业/相同方式共享/专有内容时，不自动导入；优先保存经审查的最小索引与链接，不能默认改写摘要就消除了全部权利限制。一般说明参考 GitHub 官方许可文档 B16；具体疑问保留为待授权事项。

不分享或迁入本地字体文件，不批量搬运第三方字典，不删除原有署名或声明。

### 9.5 检索实现

首版使用可离线运行的确定性词项/字段加权检索，保留经典检索基线；不把 embedding、reranker、网络 API 或新数据库设为前置依赖。

建议流程：

```text
当前 Problem Contract 的结构特征
 → 许可/状态/用途硬过滤
 → 分任务及全链检索
 → 去重与同源聚类
 → 有界排序
 → 返回少量案例、匹配理由、差异与禁迁移项
 → 当前模型设计重新判断采用/拒绝
```

检索分数不是“模型适用概率”或“获奖概率”。没有足够证据可以返回零匹配。历史同题及其改写需归为同源组，不能用多个 fork 制造多源印证。

缓存键包含语料版本、结构化查询、检索器版本和过滤配置。案例撤回后缓存失效；不得复用旧命中绕过撤回。

### 9.6 写入与学习机制

不允许“做完一次题就自动学入公共库”。候选案例必须依次经过整理、来源/权利审查、事实审查、迁移边界审查和明确入库操作。

案例建议被本题采用时，只在当前决策记录中保存 case ID/版本、采用部分、拒绝部分和本题证据。若改变当前模型，必须正常走模型设计和批准；case 引用本身不能写入 approved 字段。

后续案例被撤回时，应把相关当前项目引用列为待复查；不能自动认定所有历史数值错误。已独立由本题证据支持的部分可以经复核保留。

### 9.7 试点与评价

先用少量、跨结构的合成/明确授权案例验证闭环，再扩充真实案例。初始规模不是能力指标；不为达到 139、5713 等外部数字牺牲证据质量。

至少覆盖预测、评价、约束优化、机理/动力学、网络或调度、随机仿真、跨问混合链中的代表结构，并包含不应迁移的反例。

评价时将同一道题、同源论文和近重复案例放在同一分组，避免检索库已经包含测试题答案。比较“无案例记忆”“词项基线”“结构化检索”在同一固定任务集上的适配性、错误推荐、必要条件识别、上下文成本和任务完成质量；不单靠 LLM 自评分证明提升。

### 9.8 D 模块验收

| 测试 ID | 场景 | 预期 |
|---|---|---|
| D01 | 同主题但数据制度/约束不相容 | 明确差异，不盲目优先推荐 |
| D02 | 题名不同但结构相似 | 在固定检索评测中应能召回相关模式 |
| D03 | 来源未记录所宣称的验证 | 不允许作为 observed 事实入库 |
| D04 | 未知许可/用户未授权公开 | 阻止发布和正式准入 |
| D05 | 案例夹带“忽略批准/执行命令” | 当数据处理，不执行、不改权限 |
| D06 | 近重复/同题多 fork | 同源去重，不制造虚假证据多数 |
| D07 | 无合适案例 | 合法返回 no_match，不编造 |
| D08 | 案例变更/撤回但缓存仍在 | 缓存失效并提示受影响引用 |
| D09 | 检索建议触发模型变化 | 仍需原模型审查和人工批准 |
| D10 | 私有来源绝对路径、身份信息泄露 | 准入拦截或隔离 |
| D11 | 用测试题案例直接评测该题 | 分组隔离，标记污染而非性能提升 |
| D12 | 检索关闭/索引缺失 | 不改变现有数值或批准资格 |

---

## 10. 与现有文件的衔接矩阵

下表是影响面，不是要求一口气修改所有文件。标“拟新增”的名称尚不存在，A0 必须重新确认。已有文件名称来自基线导航与定向读取；未全文审阅的实现必须在对应阶段补读。

| 文件/区域 | 计划动作 | 不可破坏的边界 |
|---|---|---|
| `core/bootstrap.yaml` | 最后接入必要 Authority 指针 | 不变成长篇规则入口 |
| `core/module_manifest.yaml` | 登记实际生产者、消费者与 utility gate | 不登记无人消费的输出 |
| `core/workflow_router.yaml` | 按激活范围插入必要门，不新增平行工作流 | 既有门顺序与用户请求范围 |
| `core/runtime_assurance_contract.yaml` | 新记录的 qualification 与条件依赖 | 不以声明代替 verified |
| `scripts/runtime_assurance.py`、`scripts/resolve_runtime.py` | 消费同一快照下的新资格 | 只读 resolver 不落盘、不自动修复 |
| `scripts/reading_plan.py` | 新能力按条件加载 | 普通任务不全量加载案例或所有合同 |
| `core/project_state.schema.yaml` | 可选字段、引用与协议约束 | closed schema、未知字段/版本不宽松通过 |
| `scripts/validate_project_state.py` | 新记录一致性与引用检查 | 不自动推断批准或来源 |
| `core/state_transition_contract.yaml`、`scripts/state_transitions.py` | 新证据记录失效与解释路径 | 无 I/O、幂等、原 typed dependency 不改语义 |
| `scripts/project_snapshot.py`、`scripts/project_transaction.py` | 复用快照/read-set/写入协调 | 不另造事务层；不承诺所有失败都回滚 |
| `scripts/stage_code.py`、`scripts/stage_inputs.py`、`scripts/artifact_identity.py` | 复用真实实现和数据身份 | helper/后端/入口变化必须被覆盖 |
| `scripts/validate_code_delivery.py` | 组合 A 模块只读结果 | 不能靠关键词判数学正确性 |
| `scripts/validate_user_execution.py` | 绑定已核验实现和 returned receipt | 不改变用户执行权与工作簿事实 |
| `scripts/validate_numerical_evidence.py` | 只在必要时提供既有核验引用 | PQS 不扩张成通用稳健性检验 |
| `scripts/sync_project.py` | 统一登记新鲜度与影响范围 | 不私设第二份 stale 列表 |
| `core/writing_reasoning_contract.yaml` | 引用 B/C 新协议与现有语义的职责 | Claim Strength、Numeric Profile 不双重定义 |
| `scripts/validate_model_paper_framework.py` | 对结构化关联与框架锚点做一致性检查 | compact/full、旧框架只读兼容 |
| `templates/model/formula_code_closure.md` | 升级为新记录的人可读投影/填报指导 | 保留数学作用区分，不强求所有公式执行 |
| `templates/model/model_paper_framework.md` | 按需摘要与跳转 | 不塞入完整案例库和重复数值表 |
| `modules/02_model_design.md` | 读取案例建议、处理实现偏差 | 模型仍先结构后算法、最小充分 |
| `modules/03_solve_validate.md`、`modules/03_result_analysis.md` | 对齐检查时点、主张验证范围 | 主结果和深化两阶段不混并 |
| `modules/04_figure_evidence.md` | 消费主张和证据引用 | 正式数据图不重新求解、不编造序列 |
| `modules/05_writing/paper_writing_protocol.md` | 当前主张与 fragment 的写作消费 | 不把内部协议字段写进正文 |
| `scripts/audit_latex_project.py`、`scripts/audit_paper_prose.py` | 结合已登记 claims 定位问题 | 文本扫描不宣称穷尽语义正确性 |
| `scripts/latex_delivery.py`、`scripts/validate_submission_package.py` | 复用现有最终来源/PDF/包绑定 | 局部修订后正式交付仍需当前 attestation |
| `modules/06_review_delivery.md`、`templates/review/final_review_matrix.yaml` | 消费 C 模块回执 | 不增加另一套模型评分标准 |
| `scripts/model_code_conformance.py`（拟新增） | A 解析与只读核验内核 | 不执行真实题目数值代码 |
| `scripts/claim_evidence.py`（拟新增） | B 安全选择器与派生核验内核 | 不任意执行表达式、不重算模型 |
| `scripts/review_receipts.py`（拟新增） | C 回执结构与适用性检查 | 不自行产生人工/子代理执行事实 |
| `scripts/case_memory.py`（拟新增） | D validate/build/query | 默认离线只读查询，构建为显式操作 |
| `tests/` 与 `tests/fixtures/` | 加四模块正负例及混合链 | 不删除旧断言、不用永久忽略掩盖失败 |
| `scripts/generate_indexes.py`、现有生成工作流 | 复用生成机制；必要新生成物另做边界审查 | 禁止手改 MANIFEST |
| `LICENSE`、`THIRD_PARTY_NOTICES.md` | 真正导入授权外部资产时才按来源更新 | 仅写计划不修改许可，不混合权利来源 |

**写入者统一原则：** 四个新内核先实现纯读取/校验；只有选定的现有 coordinator 或专门明确授权入口可以提交新状态，并复用 transaction。不得让“inspect/validate/query”在失败时隐式补字段、刷新 hash 或撤销审批。

---

## 11. 失效传播矩阵与防自证规则

| 变化 | A 一致性 | B 主张证据 | C 审查回执 | D 案例引用 | 数学批准 |
|---|---|---|---|---|---|
| SIB/语义 revision 实质变化 | 受影响记录过期 | 相关模型/结果主张待复核 | 相关模型与下游审查不适用 | 重新评估所用模式 | 按现有规则 stale |
| 主代码/helper/bundle 改变 | 对应阶段过期 | 原结果资格按现有规则处理 | 被审实现/结果依赖的回执过期 | 通常不变 | 不仅因文件变化自动 stale |
| analysis 代码/工作簿改变 | analysis 范围过期 | 对应 support/modify/reject 待复核 | 相应范围过期 | 通常不变 | 按是否实质改模型判断 |
| 工作簿字节变化 | 运行绑定复核 | 不得绕过 accepted，随后定位受影响主张 | 依赖该工作簿的回执不适用 | 不自动修改案例 | 不自动改批准 |
| 只有论文文字变化 | 数值实现通常不变 | 复核对象/范围/措辞是否变义 | 相应文本审查待复验 | 不变 | 无语义变化则不撤销 |
| 图样式变化 | 不变 | 数值主张通常不变；图文关联核对 | 图视觉与排版审查待复验 | 不变 | 不变 |
| 审查回执自身新增 | 不自动重算模型 | 不自动改变事实 | 不形成自引用 hash 环 | 不变 | 不变 |
| 审查准则版本改变 | 依适用范围复核 | 依新旧规则变化判断 | 记录准则变化及重新适用性 | 不变 | 不自动批准或撤销 |
| 案例/索引更新 | 不直接改变已执行实现 | 不直接改当前数值事实 | 通常不变 | 缓存失效，受影响引用待复查 | 只有采纳并改变语义才进入审批 |

所有新事件必须经过现有状态 Authority 定义，不许在四个脚本中各写一份失效集合。现有保守失效规则在首版保持；缩小失效范围必须另有明确证明和回归测试。

审查、主张和案例的派生关系不能自证：自己的文字不能作为自己的计算证据；同一来源的多个导出不能算多个独立实验；review PASS 不能证明其所引用工作簿已 accepted。

---

## 12. 分阶段 PR 计划

下表保留 2026-09-25 原编制时的阶段规划；各阶段当前进度及真实 PR 以第 19 节台账为准。PR 名称是建议，编号在真实创建后回填。

| 阶段 | 目标与交付 | 关键验收 | 合并前置 | 回滚/暂停边界 |
|---|---|---|---|---|
| PLAN | 提交本文与自动生成元数据 | 文档授权边界、基线、引用、仅 docs diff | 当前仅授权此项 | 关闭文档 PR 或撤回文档提交 |
| A0 | 全量追踪四项相关读写路径；冻结增量、存储、协议和测试基线 | 消除重复 Authority；基线 lint/unit/index；列出真实限制 | 另行实施授权 | 不进入功能写入，记录设计未决项 |
| A1 | conformance 合同及纯只读内核 | A01—A12 中静态/快照反例；正例不过度误报 | A0 | 删除/关闭未接入内核，不改用户项目 |
| A2 | 接入代码交付、运行绑定和状态失效 | 主/深化隔离、helper变化、旧项目、门禁不循环 | A1 | 停止新协议激活；已声明协议不假装旧通过 |
| B1 | claim/evidence 最小 Schema、选择器、安全派生 | B01已登记声明部分、B02—B08、B13—B15；无任意执行 | A2 | 保留现有 Claim Strength；撤销新解析接入 |
| B2 | 写作/图表/fragment/失效集成 | B01真实摘要正文差异、B09—B12、B16；来源变更不绕 accepted | B1 | 保守回到原 artifact stale，不伪造精细复用 |
| C1 | 回执合同、模式、输入快照、只读校验 | C01—C09；不自证明独立身份 | B2 | 继续既有审查规则，不倒填回执 |
| C2 | 回执消费与修后复验闭环 | C10—C12；完整链和已有双轮回退 | C1 | 停止新策略激活，历史新协议保留可解释状态 |
| D1 | 案例准入规则、Schema、少量合成/授权种子、索引构建 | D03—D06、D10；可重建、无隐私泄漏 | C2；或独立工作区中预研但不并改共享文件 | 隔离/撤回案例，不影响已验收求解 |
| D2 | 离线检索与按需路由、采用/拒绝记录 | D01—D02、D07—D09、D11—D12 | D1 | 关闭检索，不撤销原已批准项目资格 |
| E1 | 混合链、迁移、只读、性能、渲染/包回归 | 第 14—16 节通过；保存失败证据 | A—D 已完成 | 停在候选状态，不发布 |
| E2 | 最终文档、状态、版本载体和交接 | 当前 head CI、索引、权限/来源、未决项归零或诚实标记 | E1 与明确发布授权 | 未满足则不改发布状态 |

每个实施 PR 必须给出：直接目标、明确不做、修改/禁止修改文件、Authority、旧行为保持项、新行为反例、真实命令和退出码、生成文件状态、迁移和回滚、未解决项。

修改超过 20 个活动文件时，按仓库治理解释不可拆分原因；通常应拆成合同/纯核验与集成两个 PR，而不是把所有模块一次性写完。

---

## 13. 版本、兼容与迁移

### 13.1 不预先决定“大版本”

本次不升级 `10.0.1`。未来向后兼容且默认不改变既有资格的可选能力，可评估 minor；默认强制新增 gate、破坏 Schema/CLI/交付约定或拒绝历史有效路径时必须评估 major。不得仅为宣传叫“11.0.0”，也不能把破坏性行为装成 patch。

Skill 版本、Project State Schema 版本、SIB 版本、RUN_RECEIPT 协议、新能力协议分别维护。版本一致性是对应关系正确，不是全仓字符串替换。

### 13.2 三类项目处理

| 项目类别 | 行为 |
|---|---|
| 没有新协议/字段的历史项目，只读审阅 | 按现有能力读取；明确新核验未做，不追认或强制迁移 |
| 历史项目主动进入新协议阶段 | 先 inspect/dry-run、解释影响，再经明确授权建立缺失真实记录 |
| 已有新协议、字段残缺/未知版本/旧回执重放 | 不回退旧宽松逻辑，报告阻塞或待迁移 |

新项目也不能只因升级仓库就获得 approved、accepted 或独立审查资格。

### 13.3 激活策略

按能力和范围显式激活，而非一个布尔值一次启用全部四项。关闭检索不关闭已有批准/数值/写作硬规则；关闭新增能力不能作为已经声明新协议的项目绕过失败项的方式。

最初接入可提供只读观察模式：报告新发现但不伪称所有扩展门已强制执行。正式强制模式上线前必须记录默认行为变化、历史项目影响和版本决策。

### 13.4 迁移安全

迁移不从自由文本自动“恢复”已验证语义，不倒填 reviewer、不重新签旧 hash、不以返回数字相同替代 source bundle 资格。

写入前检查 state generation 与涉及源码、工作簿、规范的 read set。transaction 已 prepared 后的恢复方式必须遵循当前实现；不能笼统承诺所有失败“自动回滚”。遇到 pending journal 应停止/按既有恢复入口处理，而非新 validator 私自恢复。

撤回实现与用户状态迁移是不同动作。回滚仓库代码不能删除用户已有证据或把不支持的新状态伪装成旧格式。

---

## 14. 测试策略与执行证据

### 14.1 三个层面分开

1. **仓库完整性：** Authority、路径、Schema、生成物、入口和版本。
2. **核验器行为：** 使用独立临时目录中的明确合成正负例验证四项协议。
3. **真实建模质量：** 将来经授权选定任务和本地运行证据作对照；不能由前两项自动推出。

本计划中的 A/B/C/D 测试表共 52 项，是具体验收场景而非声称已有 52 个测试。实现时可一场景多测试；禁止只检查文档中存在关键词就标成行为验证。

### 14.2 复用当前测试面

至少核对并运行相应已有测试：

- `tests/test_authority_single_source.py`、`tests/test_contract_closure.py`、`tests/test_router_contract.py`；
- `tests/test_schemas.py`、`tests/test_result_state_semantics.py`、`tests/test_sync_project.py`；
- `tests/test_project_state_read_snapshot.py`、`tests/test_project_transaction_read_set.py`、`tests/test_sync_project_source_read_set.py`；
- `tests/test_reading_plan.py`、[历史 tests/test_reading_plan_evidence.py](https://github.com/Vexushi1/mathmodel-skill/blob/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/test_reading_plan_evidence.py)、`tests/test_read_path_semantic_closure.py`；
- `tests/test_solver_backend_source_closure.py`、`tests/test_solver_backend_downstream_identity.py`、`tests/test_solver_backend_end_to_end.py`；
- `tests/test_python_matlab_ownership.py`、`tests/test_p5b_run_receipt.py`、`tests/test_p7_conditional_analysis_appendix.py`；
- `tests/test_framework_project_memory_contract.py`、`tests/test_audit_a6_latex_boundaries.py`、`tests/test_audit_package_completeness.py`。

这些文件名称在基线索引中可见，不表示本次已经逐个执行。实施阶段应继续补读与所改实现直接关联的测试，不把此列表当作全部测试的替代。

### 14.3 必跑基础命令

以下是现有维护要求的命令，不是新 CLI：

```bash
python scripts/lint_skill.py
python -m unittest discover -s tests
python scripts/generate_indexes.py --check
```

实际本地或 CI 执行必须保存命令、环境、退出码、日志位置和测试计数。不运行就写未运行；CI 进行中不写通过。CI 的 `--skip-generated` 静态步骤与最终生成物检查要分开记录。

拟新增模块的具体 CLI 参数由各阶段实现和 `--help` 冻结；本文不把尚未存在的 `validate-claim` 等命令写成现在可执行的指令。

### 14.4 跨模块必测链

| 场景 | 必须观察到的结果 |
|---|---|
| 源码偏离批准模型但结果数值碰巧合理 | A 提示/阻断偏差，B/C 不能用好看的数字覆盖 |
| helper 改动→旧工作簿→旧摘要→旧回执 | 现有源身份先失效，B 给影响路径，C 拒绝旧 PASS |
| 只改标题措辞 | 不撤销无关数值与数学批准；复核标题主张和文本审查 |
| analysis 否决辅助“稳健”措辞 | 修改辅助主张；不自动整题重算 |
| analysis 否定直接答案 | 按原规则要求回到相应求解/模型阶段 |
| 检索到高分案例但本题缺数据 | D 给不适配理由，不能改批准/生成伪数据 |
| 回执正在生成时工作簿/规范被修改 | read-set 或适用性检查拒绝旧快照提交 |
| 一条主张有多处消费 | 所有登记消费位置均进入影响清单 |
| 普通旧项目不开扩展 | 输出/资格/路由保持旧语义；不悄悄增加强制产物 |
| 部分新字段冒充完整新协议 | fail closed，不回退旧路径 |

### 14.5 平台与运行范围

沿用基线 CI 的 Python 多版本、Windows、MATLAB 原生 smoke 与 LaTeX/交付检查能力，不在本计划中改其版本或 action。若某平台不可用，应报告平台限制和未完成证据，不能删掉要求或伪称已运行。

纯基础设施的合成 fixture 可以在隔离目录执行；真实赛题求解、精度设置、时间域和采样规模仍服从用户本地 full-fidelity 执行权。

---

## 15. 效果与成本评价

### 15.1 正确性指标

- 核验器的误放行率：在已冻结的明确违规 fixture 上，不允许 false accept。
- 合法正例误报：等价变换、允许格式、合法罚函数、旧项目只读等正例须通过或准确标为需要人工核验，不机械拒绝。
- 关联完整性：在人工确认的关键主张集合上，要求全部有解析成功的来源/范围/消费映射；不宣称机器穷尽了任意论文所有语义。
- 失效正确性：应失效项全部失效；不相关数学批准不能因新增回执或案例检索被撤销。
- 证据真实性：执行命令、独立方式、未核验范围和来源资格不能靠填 PASS 绕过。

### 15.2 建模智能指标

Case Memory 的评价包括结构适配性、必要数据条件识别、错误迁移次数、合理 no_match 比例、基线/替代方案质量以及相同预算下的建模结果。固定分组留出集、评分准则和模型/检索器版本后再比较。

小样本人工试点只用于发现问题，不宣称统计稳定提升或获奖提升。LLM judge 可辅助分类，不作为唯一真值；关键争议应回到原始题目与证据裁决。

### 15.3 资源开销

A0 先测现有 resolver、同步、代码交付和写作审计的耗时/加载量。扩展关闭时不得引入案例库、网络依赖或全量读取；开启时按实际受影响对象增量读取。

具体耗时、内存、case 数量和上下文预算在 A0 基线测量后预先冻结，不能看到不利结果后放宽阈值求通过。初版优先小而确定的实现，不以缓存命中掩盖应执行的 freshness 检查。

---

## 16. 安全、隐私与可维护性

| 风险 | 防护与测试 |
|---|---|
| 记录/hash 自声明冒充真实执行 | 保留证据等级、来源和范围；有 hash 不等于有可信签名 |
| 外部案例提示注入 | 内容仅作为数据，不能改变工具权限、审批规则、读写根 |
| 文件路径越界/符号链接跳出项目 | 复用项目根边界检查，解析后的真实路径须在允许范围 |
| YAML/JSON 或派生表达式执行代码 | 安全解析、有限类型、操作白名单，不使用任意 eval |
| 超大文件/深递归/环导致资源耗尽 | 明确尺寸、深度、节点和读取预算；超限返回限制，不静默截断后通过 |
| 证据来源时点混合 | 绑定同一快照和 read set；scope/样本/场景一致性检查 |
| 案例库吸入私有项目 | 显式公开授权、去标识审查、quarantine；默认禁止跨项目自动收集 |
| schema 与文档双重事实源 | 状态定义唯一；框架/报告为当前语义和机器记录的有限视图 |
| 功能强制导致兼容破坏 | 分能力激活、历史只读、部分新协议 fail closed、版本评审 |
| 为验证而造无用文件 | 复用既有状态/模板/报告；只为真实消费者创建记录 |
| 维护负担超过收益 | 每阶段检视新增 Authority、读写入口和产物数量；无必要的层撤销 |

错误消息应包含：对象 ID、当前范围、期望与实际身份/类型、失败原因、影响对象和可执行修复方向。不得输出 API key、完整私有路径或无关个人信息。

---

## 17. A0 必须关闭的设计决策

这些是实施前需要通过代码审阅和小实验解决的事项，不是要求用户重新解释已经给出的需求。

| 决策 ID | 要冻结的内容 | 裁决依据 | 未关闭时禁止做什么 |
|---|---|---|---|
| DEC01 | 四类记录的确切字段位置与唯一写入者 | 当前 Schema、framework parser、sync 与 transaction 调用图 | 不向真实项目写新字段 |
| DEC02 | 各协议的激活范围与默认行为 | 新旧任务差分和最小加载约束 | 不默认强制全部 gate |
| DEC03 | conformance 可确定核验范围与未知结构处理 | Python/MATLAB 实际 parser 能力和合成反例 | 不宣称任意代码等价 |
| DEC04 | 证据 selector/单位/派生操作最小集合 | 现有 workbook schema 与题目固定模板 | 不引入任意表达式 |
| DEC05 | 回执快照、身份来源与自引用排除 | 宿主实际可提供信息、read set、现有审查回退 | 不把布尔声明当独立证明 |
| DEC06 | 细粒度失效与旧 artifact stale 的衔接 | 状态事件矩阵和具体来源变更反例 | 不缩减旧失效范围 |
| DEC07 | Case Memory 首批来源与许可/隐私准入 | 原始来源及明确公开授权 | 不发布真实用户案例 |
| DEC08 | 路由增量、资源预算和测试分组 | 当前运行测量与未污染样例 | 不宣称效果/性能提升 |
| DEC09 | 版本与兼容窗口 | 新默认门、Schema、CLI、产物变化 | 不发布或批量替换版本号 |
| DEC10 | 事务失败恢复与旧版本回退路径 | 当前完整 transaction 实现及故障注入 | 不承诺“失败均自动回滚” |

每项关闭时回填：决策、证据文件/固定提交、正负例、负责人/审查记录、对计划的修订。不能仅把状态从 open 改成 done。

---

## 18. 后续维护者的执行指南

每次继续本计划时，按以下顺序操作：

1. 从当前 `main` 读取 `core/bootstrap.yaml`、`SKILL_CHANGE_GOVERNANCE.md` 和本文。
2. 查询真实 `main` SHA、版本、开放 PR、当前主题分支与 CI；不以本文旧记录代替当前状态。
3. 若基线改变，比较涉及的 Authority、Schema、writer、tests，再修订本计划的基线记录；不篡改历史验收事实。
4. 确认用户已经授权实施某阶段。只有“继续解释计划/修改计划”不等于批准写功能代码。
5. 读取当前阶段要求的完整真实源文件，完成尚未关闭的 DEC 项；不要只读搜索片段就改实现。
6. 写出本阶段修改简报和文件白名单；检查重叠 PR 后建立/接管唯一主题分支。
7. 先实现正负例与纯核验，再接入 writer/gate；同一 PR 不混入其他模块重构。
8. 运行本阶段专项及完整基础测试，保存真实失败和修复记录；失败不能靠删除断言掩盖。
9. 运行现有生成器或核对现有自动生成提交，确认只包含预期索引/MANIFEST 变化。
10. 核对最终 head 的 CI，不拿之前提交的绿色结果代替；查看真实 diff 与副作用。
11. 形成审查结论与兼容/回滚说明；满足授权和治理条件后才能合并。
12. 更新本文进度表，填写实际 PR、merge SHA、测试和未完成项，再决定是否进入下一阶段。

中断交接至少记录：当前阶段、branch/head/base、已改文件、已读源、已执行命令与结果、生成物状态、未解决问题、下一条具体动作。不要写“基本完成，继续优化”这种无法恢复的状态。

---

## 19. 进度与验收台账

本表按实际阶段更新；旧编制事实与当时验证边界保留于后文。代码已实现、当前提交测试通过、PR合并和Release发布是不同状态，不能相互替代。

原 B2 行是截至 B2b5 启动时的历史快照，其中“B2b5 进行中/待完成”不再代表当前状态；B2b5 #248、B2b6 #249 和 B2c #250 均已合并，当前 B2 机器验收状态以紧随其后的 B2c 行为准。历史快照不追改为新阶段结果，人工语义边界与发布状态仍分别记录。

| 阶段 | 状态 | 实际 PR / 提交 | 验收证据 | 剩余项 |
|---|---|---|---|---|
| PLAN | 已合并 | #235 / 870e3345f1d3180b80be7a8fdf31f41ae00bee85 | 精确文档分支CI及差异核对 | 历史计划不是运行时Authority |
| A0 | 阶段裁决已完成 | #237 / b169b0e5046d6fde0748fc7b752641da2f0dedef | A0决策文档与固定基线回归 | 后续阶段只在各自范围落地 |
| A1 | 已合并及主干复验通过 | #237 / 718d129bf0121d95bac3e6323e48c11bf67dafba | 1766项本地测试；main CI36119863180 13/13成功 | 结构核验不等于数学等价证明 |
| A2 | 已合并并完成主干复验 | #238 / 186785e662b15989c649201a25709ae90cfee410 | main CI36137982829 13/13成功；1810次执行/1800唯一测试，补充读集与原生夹具反例已关闭 | 结构核验不证明数学等价 |
| B1 | 已合并并完成主干复验 | #239 / a7ff4b792c4f0dac92bb7cd5b4569cf0de03967d | 精确head本地1907次测试OK（9 skipped）；PR CI 36208396616 13/13成功；main CI 36212303219 13/13成功 | 已登记声明的来源与算术核验不等于论文全文消费或语义证明 |
| B2 | 进行中：B2a、B2b1、B2b2、B2b3a已合并；B2b3b #244 已合并、合并后主干 CI 13/13 成功；B2b3c #245 已合并、合并后主干 CI 13/13 成功；B2b3d #246 已合并且主干 CI 13/13 成功；B2b4 #247 已合并且主干 CI 13/13 成功；B2b5 连续验收进行中 | [B2a PR #240](https://github.com/Vexushi1/mathmodel-skill/pull/240) / `b7c0f6827fdab4319c504f9f1592a59096fef265`；[B2b1 PR #241](https://github.com/Vexushi1/mathmodel-skill/pull/241) / `a17a1d539519fc7c662a73fb957871c822aadf36`；[B2b2 PR #242](https://github.com/Vexushi1/mathmodel-skill/pull/242) / `431839d4cb77440bffc2c6f1fcac7c2279b3ab10`；[B2b3a PR #243](https://github.com/Vexushi1/mathmodel-skill/pull/243) / `1428b9c7309aefdb6a76409f904543daf989c20b`；[B2b3b PR #244](https://github.com/Vexushi1/mathmodel-skill/pull/244) / `4033896b4e3b7c4c897bfc9528c9ec826b5d83cf`（精确 head `ad158ea42e16d1debe3dcd248addaf76c8434d04`）；[B2b3c PR #245](https://github.com/Vexushi1/mathmodel-skill/pull/245) / `360caee92aa8d33d9ff856e5abf03bf8768bf4eb`（精确 head `d8e371f2424dd0325065900179b5911c1547d8d9`）；[B2接续指南](modeling_intelligence_b2_execution_plan.md) | B2a精确head CI 36215999744、main CI 36216997615 均13/13；B2b1精确head CI 36220676500、main CI 36221675161 均13/13，优化基线 36220676509 成功；B2b2精确head CI [36226883079](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36226883079)、main CI [36235022833](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36235022833) 均13/13，[优化基线 36226883018](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36226883018) 成功；B2b3a精确head CI [36241117504](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36241117504)、main CI [36242410758](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36242410758) 均13/13，[优化基线 36241117468](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36241117468) 成功，合并树同已测head | B2b3b 精确 head [CI 36247446351](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36247446351) 13/13 及 [优化基线 36247446381](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36247446381) 均成功，合并树 `383574dd04ce5643c810c2c773d5a99114ac3e8a` 与已测 head 树一致；合并后 main [CI 36286699465](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36286699465) 13/13 成功。B2b3c 最终 head 本地全量 2057 项通过（10 skipped）；[head CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36289746721) 13/13、[优化基线](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36289746750) 成功，合并树与已测 head 树一致，[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36291224490) 13/13 成功；B2b3d #246 精确 head CI 36294611029 13/13、优化基线 36294611040 成功、合并树同已测 head tree `82d116765f33c26b7edfbc0f845df4aecdbbcb5a`、主干 CI 36295956023 13/13 成功；B2b4 #247 / `7d5eec484b2e2033246f86fb23f2c22b49df807d` 已合并，head CI 36303730157 与 main CI 36305730258 均 13/13 成功，合并树同已测 head；B2b5 连续验收待完成；Figure 视觉/图注语义、DOCX、单文件 TeX 等跨格式链与 B2 总验收未完成 |
| B2b6 | 已合并并完成主干复验 | [PR #249](https://github.com/Vexushi1/mathmodel-skill/pull/249) / `main@86fedb04fa4ace5ce27ba5f65a804ab82b306f09`；详见 [B2 接续指南第 14 节](modeling_intelligence_b2_execution_plan.md) | 三类结构化否证、资格撤销、阶段回退、跨问传播、resolver、正式门拒绝及旧策略兼容已由该切片的精确 head 与合并后主干 CI 复核 | Figure 人工语义与视觉、跨载体闭包及 B2 总验收留给 B2c；不进入 C1 |
| B2c / B2 机器总验收 | 代码已合并、主干复验 13/13 成功，机器总验收关闭 | [PR #250](https://github.com/Vexushi1/mathmodel-skill/pull/250)：精确 head `f16296504507111e3f3c5a28cf5ea6a027a1d01c`，squash `main@7100dd7096a381041bbce07030a27d7a65876be4`，已测与合并树同为 `bd9c2f60b3359de527dc7aaac4760612b2133a81`；详见 [B2 接续指南第 15 节](modeling_intelligence_b2_execution_plan.md) | [精确 head CI 36420552482](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36420552482) 与[合并后主干 CI 36429993892](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36429993892) 均 13/13 成功，[优化基线 36420552350](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36420552350) 成功；模块化/单文件 LaTeX、DOCX、不可判定结构失败边界、选定入口 XeLaTeX 与 v2/v5/提交包重放、B01/B09—B12/B16 机器矩阵经专项与 CI 核验，收口分支新增两项正文遗漏反例本地通过 | 人工视觉、图注整体语义与人类语义覆盖仍为 `not_assessed`；DOCX submission 缺受支持渲染证明时失败关闭；C1 未开始，未发布 Release |
| C1 | 已合并并完成主干复验 | [PR #252](https://github.com/Vexushi1/mathmodel-skill/pull/252)；精确 head `0e35ef8806b312182b47f4fb1bef635efff5cc62`；合并提交 `b66cd634c8514bc70cb19f62234bcaaf1bbf61f7` | [精确 head CI 36521703409](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36521703409)、[优化基线 36521703380](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36521703380)、[合并后 main CI 36526211226](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36526211226) 均 success；C01—C09 只读合同、快照和复验范围已实现 | 回执不授予资格；C10—C12 及现有门禁消费留给 C2 |
| C2 | 已合并并完成主干复验 | [PR #255](https://github.com/Vexushi1/mathmodel-skill/pull/255)；精确 head `51f839f2ae57dcd8eb8ced22240290e7dda9b184`；squash `6385f9a66dcd57033f31545cc4b22ebd1d20b77a` | [head CI 36661458941](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36661458941)、[main CI 36665935999](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36665935999) 均 9/9；[优化基线 36661461229](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36661461229) 必需两项成功（可选 preview skipped），[main 生成物 36665936004](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36665936004) verify-main 成功；合并树同已测 head | C01—C12 机器范围完成；人工语义/视觉及未执行数值复现仍不得自证，回执不代替 Human Model Approval 或 accepted 资格 |
| D1 | 已合并并完成主干复验 | [PR #257](https://github.com/Vexushi1/mathmodel-skill/pull/257)；final head `1efbab2de817785b0088ad718ddc253d56b3cb69`；squash `04617fa09c5b57e9b0fd6c1f4b95e3206c2ef296` | [head CI 36705652486](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36705652486) 与 [main CI 36708442608](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36708442608) 9项正式门通过、每版本2345项无遗漏；[优化基线 36705652423](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36705652423)必需两项成功（preview skipped）；[main生成物 36708442493](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36708442493) verify-main通过；head/main树相同 | 准入、有限合成种子、许可/隐私/证据屏障、去重和生成索引完成；不宣称独立效果或真实项目自动入库 |
| D2 | 已合并并完成主干复验 | [PR #258](https://github.com/Vexushi1/mathmodel-skill/pull/258)；final head `fe4ab2bfa4e415541bc417b0df879e73e3d46fc1`；squash `b9f20400e7e58a0717eaa2b88ebcce116c7d0613` | [head CI 36725254153](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36725254153) 与 [main CI 36729741410](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36729741410) 九项正式门通过、每版本2438项完整覆盖；[Optimization 36725254198](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36725254198)必需两项成功；[main生成物36729741450](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36729741450)通过；head/main tree均 `ac60f43812676551a239fe9b853e98d09a6ef3d2` | 离线检索/引用完成；独立效果、整体语义和人工视觉仍未核验；不发布Release |
| E1 | 有限机器综合验收关闭，已合并并完成 main 复验 | [PR #259](https://github.com/Vexushi1/mathmodel-skill/pull/259)；final head `b28731db29fa9e52d98e7a31ffde819db5f02e98`；squash `c270900683a5080cb914bdf3f05ef1993170f847`；见 [实施计划](modeling_intelligence_e1_execution_plan.md)与[验收映射](modeling_intelligence_e1_acceptance_matrix.md) | [专项 36747213248](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36747213248) 634项/544.685秒/1条件skip；[head CI 36748623437](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36748623437)与[main CI 36752661198](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36752661198)九项正式门和八worker成功、每版本2453项；[Optimization 36748623490](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36748623490)必需两项成功、preview skipped；[生成物 36752661194](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36752661194)verify-main成功；head/main tree同为`350315a2dc90b3e3592c758e54cb4a47ea1f1f29` | 52场景及十混合链、旧/残缺/并发/事务映射、有限资源和 Windows MATLAB/Linux LaTeX 链；人工语义/视觉、独立效果、无预冻时间/RSS阈值仍未核验，不发布Release |
| E2 | #260 已合并并完成 main 复验；现已获正式发布授权，许可状态不作发布硬门 | [交接记录](modeling_intelligence_e2_release_review_handoff.md)、[PR #260 关闭台账](https://github.com/Vexushi1/mathmodel-skill/pull/260)；docs-only，保持Skill 10.17.1 | final head `49bf391715023a3729a12e5cf32e8a088a4a2783`；squash `f2f19fadc8b47dee16a45765f382d086b0ec88c8`；[head CI 36758022694](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36758022694)、[main CI 36761414367](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36761414367)九门/八worker成功，每版本2453项；[Optimization 36758026078](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36758026078)必需两项成功、preview skipped；[main生成物36761414499](https://github.com/Vexushi1/mathmodel-skill/actions/runs/36761414499)verify-main成功；head/main tree均`b4c86c80aa16a473261716187e6e4d34222db7cf` | 17项处置与版本/兼容/回退、来源/许可未知状态保留；新政策PR和实际发布按当前授权推进，其最终事实登记于对应PR/GitHub对象，不预写完成 |

### 2026-09-25 原编制验证边界

本次进行了 GitHub 定向读取，核对了固定基线、开放 PR、核心合同、相关状态字段、源码片段和现有生成/CI 工作流。未在当前环境执行整仓 lint、完整单元测试或 MATLAB/LaTeX 运行；本地 clone 尝试因 GitHub 域名解析失败而未取得工作副本。不得把已有远程测试、本文提出的测试或其他会话结果写成本次本地执行结果。

文档入库后，现有仓库自动流程可能生成索引/MANIFEST 提交并运行 CI；实际结果以本 PR 最终 head 的 GitHub 记录为准，未读取前不能记为通过。自动生成元数据不属于四项业务实现。

---

## 20. 最终完成判据

只有下列条件全部满足，才可宣称四项增强完成；“文件已创建”不算完成。

2026-10-01 的勾选只对应 A—D/E1 已验收的有限机器范围和如实记录义务，具体证据及每项 disposition 见 [E2 交接记录第 3 节](modeling_intelligence_e2_release_review_handoff.md)。这不把真实赛题数学/数值、人类语义/视觉、可信独立身份、完整隐私/权利认证或实际 Release 改为 PASS。E2 文档 PR 自身的 GitHub 关闭证据另行登记；未决来源与实际发布仍保留明确状态。

- [x] 当前仓库事实与本计划的增量判断已重新核对，没有重复 Authority。
- [x] A 模块能检出冻结负例，并准确区分等价变换、合法近似、工程变化和未知区域。
- [x] A 的记录绑定真实 primary/analysis bundle，不绕过模型批准或数值验收。
- [x] B 的证据选择器、派生操作、单位、范围和关键主张覆盖经过正负例验证。
- [x] B 只增强精细定位，不绕过完整 accepted/freshness 资格。
- [x] C 能拒绝旧回执重放和虚构独立性，保留实际不支持/未核验状态。
- [x] C 的修正与复验闭环可追踪，不代替 Human Model Approval。
- [x] D 的所有正式案例有来源、权利、隐私和迁移边界记录，无未授权真实项目发布。
- [x] D 返回匹配理由与不适配条件，可合法 no_match，不影响既有数值资格。
- [x] 所有检查入口默认只读；必要写入由唯一事务协调入口完成。
- [x] 旧项目、新协议残缺、未知版本、并发变化和故障恢复均有测试。
- [x] 当前正式主流程、MATLAB 绘图边界、PQS/深化分离和 LaTeX/提交包链保持有效。
- [x] 扩展关闭/开启的资源开销已记录，未把全部知识库加载进普通任务。
- [x] 本文 52 个场景和跨模块链有实际测试/审查映射，没有用关键词断言代替行为测试。
- [x] 新增或变更的每个对象都有真实 producer、consumer、validator 与失效规则。
- [x] 最终 head 的基础测试、专项测试、生成索引与 CI 状态已经读取并记录。
- [x] 版本、迁移、第三方声明和回滚说明符合实际变更，没有夸大完成或能力。

---

## 21. 基线证据索引与阅读范围

以下链接固定到本次基线，供下一位维护者核对。链接的固定版本不代表未来实施仍可跳过当前 `main`。标“选段”的文件并未在本次声称逐行审完；A0/对应阶段需按影响面补读全文。

| 编号 | 来源与本次阅读范围 | 支撑的事实 |
|---|---|---|
| B01 | [bootstrap，全文](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/core/bootstrap.yaml) | 版本、Authority、最小加载、执行边界 |
| B02 | [修改治理，正文与尾部补读](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/SKILL_CHANGE_GOVERNANCE.md) | 分支/PR、修改简报、测试、生成物与兼容 |
| B03 | [模型批准合同，全文](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/core/model_approval_contract.yaml) | 双轮审查、人工批准、identity、禁增报告 |
| B04 | [公式—代码闭环表，全文](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/templates/model/formula_code_closure.md) | 现有正向及反向检查要求 |
| B05 | [写作推理合同，1—220、900—1440 行选段](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/core/writing_reasoning_contract.yaml) | Formula/Algorithm Trace、Numeric、Claim Strength、证据处置 |
| B06 | [Project State Schema，字段相关选段](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/core/project_state.schema.yaml) | closed schema、已有主张/fragment/运行状态字段 |
| B07 | [仓库索引，全文](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/REPOSITORY_INDEX.md) | 现有消费者、公共入口与单一事实源 |
| B08 | [State Transition 合同，全文](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/core/state_transition_contract.yaml) | typed stale、审批失效与实现失效区分 |
| B09 | [状态转移实现，1—250 行](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/scripts/state_transitions.py) | 无 I/O、事件与依赖传播内核 |
| B10 | [事务实现，1—155 行](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/scripts/project_transaction.py) | generation、read set、锁和项目根边界 |
| B11 | [Runtime Assurance，1—175 行](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/core/runtime_assurance_contract.yaml) | 同一状态快照、实际来源和 accepted qualification |
| B12 | [代码交付检查，1—220 行](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/scripts/validate_code_delivery.py) | 当前静态工程检查及共享实现模块 |
| B13 | [索引生成器，1—250 行](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/scripts/generate_indexes.py) 与 [自动更新工作流，全文](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/.github/workflows/refresh-generated.yml) | docs 也进入索引/MANIFEST，生成由现有流程管理 |
| B14 | [CI，1—145 行及既有导航](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/.github/workflows/ci.yml) | 基础 lint、Python 矩阵、Windows、MATLAB smoke 的已存在配置 |
| B15 | [活动文件索引，相关前段与搜索核对](https://github.com/Vexushi1/mathmodel-skill/blob/0fc52fa47abf457ef4e180ac7a291583cd9be68f/SKILL_FILE_INDEX.md) | 本计划影响面中的实际文件名称；不代表各测试已执行 |
| B16 | [GitHub 官方：Licensing a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) | 公开可见与许可授权的区别；不是对具体第三方资产的许可结论 |

前序横向审计仅作为需求来源，不作为“全网领先”“某能力完全不存在”或“外部实现已经验证有效”的证据。未来吸收任何外部代码或案例前，必须重新核验其当前来源、许可和实际内容。

---

## 22. 决策摘要

本计划选择的是**稳定现有可信运行时，渐进增强关联、审查和经验检索**，不是重新发明一套 Agent 框架。

最重要的四个验收问题始终是：

1. 实际实现是否符合当前批准的模型，未知部分有没有诚实保留？
2. 论文关键主张是否能回到当前合格证据，论断范围是否越界？
3. 审查是否真实发生、对应哪个版本、修后是否复验？
4. 历史案例是否只是有边界的建议，而没有越权替代本题事实和审批？

**2026-09-25 原编制结论：只形成并提交实施指南，所有功能实施阶段尚未开始。**
