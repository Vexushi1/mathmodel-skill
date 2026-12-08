---
governance_version: 1.1.0
applies_to_skill: ">=6.3.0,<13.0.0"
status: active
---

# HSK Skill 修改治理规范

仓库维护以 `main` 上生效的治理规范为准。准备修改活动文件时，按第 2 节确认目标分支和修改范围。

---

## 1. 适用范围

以下行为均属于“Skill 修改”，必须遵守本规范：

- 修改全局规则、工作流、题型分类、产物契约或目录结构；
- 修改 Python、MATLAB、DOCX、LaTeX 模板及其职责边界；
- 新增或删除模块、Pack、Schema、脚本、模板、测试和 CI；
- 调整版本号、命名规范、交付流程、项目状态或同步机制；
- 修复可能改变实际执行行为的文档表述；
- 合并、拆分、重命名或迁移活动文件。

单纯修正不影响含义的错别字也应使用分支和 PR，但可采用精简审查流程。

---

## 2. 开工前核对

1. 从远端 `main` 读取 `core/bootstrap.yaml` 和 `SKILL_CHANGE_GOVERNANCE.md`，确认当前 Skill 版本、默认分支和最新提交。
2. 按第 6 节确定 PR 目标分支（base），核对其最新提交、涉及的权威文件和范围重叠的开放 PR 或分支。
3. 写出修改简报，再从核对过的目标提交建立主题分支。若版本、重叠 PR 或权威来源无法确认，先补齐再写入。

---

## 3. 修改简报

修改活动文件前，按 [PR 模板](.github/pull_request_template.md) 写明目标、变更等级与版本、目标分支和基准提交、权威文件、修改范围、验收及回滚方式。涉及公开行为时说明兼容和迁移安排。仅修正错别字可简写。将简报写入同一主题的 PR 描述。

---

## 4. 单一事实源与正文写法

从 [启动清单](core/bootstrap.yaml) 查全局规范、机器合同和工具入口，从 [模块清单](core/module_manifest.yaml) 查业务模块、模板和产物。赛事差异由 `config/competition_profiles.yaml` 和对应赛事 Pack 维护。例如，逐问论文的组织与表达由模块清单的 `writing_protocol` 定位。

每条业务规则在负责文件中写一次，其他位置直接引用。用短句交代何时做、做什么、怎样判断完成。把仍有效的历史补丁并回对应主题，合并同义复述，删去版本沿革、无用免责声明和防御性表述。专项细节放到使用它的阶段或 Pack。脚本要读的字段和校验格式写在机器合同。发布变更记录写入 Changelog。

---

## 5. 变更等级与版本规则

### 5.1 docs

仅调整表述、索引或说明，不改变执行行为、Schema、CLI、目录和模板输出。

- 通常不升级 Skill 版本；
- 仍需分支、PR 和 GitHub Actions 的基础 lint；
- 若“文档修正”实际上改变行为口径，则不得标为 docs。

### 5.2 patch

修复错误，保持现有接口和项目结构兼容。

示例：解析器错误、校验遗漏、模板字段判断错误、测试缺口。

版本：`x.y.z -> x.y.(z+1)`。

### 5.3 minor

新增向后兼容的能力、模块、可选字段或工作流。

示例：新增同步检查、增加可选 capability、增加不破坏旧调用的 CLI 参数。

版本：`x.y.z -> x.(y+1).0`。

### 5.4 major

改变公开目录、Schema、CLI、命名或职责并打破兼容时，升级到下一个主版本。按第 10 节说明受影响的调用者、旧项目重放方式、兼容窗口及升级和回滚路径。

---

## 6. 分支与 PR

| 修改方式 | PR 源分支（head） | PR 目标分支（base） |
|---|---|---|
| 普通修改，包括紧急修复 | 独立主题分支 | `main` |
| 大版本分批集成 | 各批次的独立主题分支 | 本次指定的集成分支，例如 `upgrade/v12-integration` |
| 大版本发布 | 已冻结的集成分支 | `main` |

一个 PR 一个主题。人工和 Agent 通过 PR 合入目标分支，禁止直接写入 `main` 或集成分支。同一会话可依次负责多批，每次只编辑当前主题分支。接管他人未合并的工作分支时，先确认用户授权并读完现有 PR 状态。

集成分支基于经确认的 `main` 提交建立。若前置治理已合入 `main`，已有集成分支先纳入该提交。每批合并后按第 8 节取得远端集成分支最终提交，再从该提交开下一支。冻结后由集成分支发起发布 PR。

重叠 PR 改到同一权威文件时，先排定先后。在基础 PR 合入后，按实际目标分支最新提交更新后续主题分支，重新验收新的 head。

---

## 7. 影响面检查

修改某类规则时，至少检查下列关联文件。此表是“检查范围”，不是要求每次全部修改。

| 变更对象 | 必查关联 |
|---|---|
| Skill 版本 | `core/bootstrap.yaml`、`.codex-plugin/plugin.json`、`core/output_contract.yaml`、lint、Changelog、入口文档 |
| 路由 | `core/workflow_router.yaml`、`scripts/resolve_runtime.py`、`core/module_manifest.yaml`、现行兼容入口 `scripts/resolve_workflow.py` 及路由测试 |
| 题型分类 | `core/task_taxonomy.yaml`、`packs/task/classifier.md`、状态 Schema、解析器、测试 |
| 产物或目录 | `core/output_contract.yaml`、Manifest、状态 Schema、同步器、模板、检查器、测试 |
| 工作簿 | `core/workbook_schema.yaml`、`result_io.py`、产物检查器及 Python、MATLAB 对工作簿的交接测试 |
| 后端读取规则 | 工作簿 Schema、相应后端模板、交接代码、绘图模块及测试 |
| 项目同步 | `scripts/sync_project.py`、状态 Schema、Manifest、输出契约、同步测试 |
| 命题证明 | 命题 Pack、模型设计模块、DOCX/LaTeX 模板、终审规则、测试 |
| LaTeX | 写作模块、编译配置、模板、CI 编译任务、引用检查 |
| 生成索引 | `scripts/generate_indexes.py`、生成工作流、MANIFEST；禁止手工伪造 |

修改完成后，PR 必须说明“检查了哪些关联，哪些无需修改及原因”。

---

## 8. 生成文件与远端刷新

[生成器](scripts/generate_indexes.py) 定义受管产物，包括索引、MANIFEST、阶段阅读指南、全读分卷和案例索引。[刷新工作流](.github/workflows/refresh-generated.yml) 负责收集与提交。退役或增加产物时，同批核对生成器输出、工作流收集范围与 CI 的生成物检查。现行 V622 兼容索引在实际退役前照常生成。

维护者提交源文件。工作流在受支持的开发或集成分支上重建产物，有差异才追加提交。在 `main` 上只运行 `--check`。检查生成差异和远端最终 head，按第 9 节验收。合入集成分支后，等该分支的刷新完成，再取得远端最新提交。有无生成差异均以实际 SHA 为准。

工作流查找以推送分支为源分支的开放 PR。有 ready PR 时走完整验收，无 PR 或仅有草稿时走专项。生成检查通过后运行正式 Python 分片。同一最终 head 已有等价完整运行时，核对其范围与状态后复用。禁止手改生成文件或哈希来通过检查。

---

## 9. 测试与验收

现行测试从真实入口核对行为与产物。措辞、注释或行号变动复用原用例。行为变化只补能检出该差异的最小用例。旧版逐字校验在原发布提交按需重跑。

### 9.1 分层验证与正式平台

开发分支与 draft PR 在 GitHub Actions 运行专项和基础检查。冻结为 ready 的普通 PR、子 PR、发布 PR 都对最终 head 做完整验收。`main` 的 push 和显式 full dispatch 也运行完整验收。源码或生成文件产生新提交时，验收新的 head。

正式 Python full regression 仅有 Windows + Python 3.10、Windows + Python 3.14 两套。覆盖参考仍为 `python -m unittest discover -s tests -p "test_*.py"`；CI 每版本按测试文件分为 4 个独立进程分片，保留标准 discovery 的全集与 fixture 语义。每版本汇总必须核对所有分片的实际 checkout commit、Python 版本、分组、discovery ID 全集和结果，拒绝重复、遗漏、失败、缺失或未完成证据。保留现有 `Python 3.10` 与 `Windows Python 3.14` 正式 check 名称作为汇总门；不能把缺失分片或上游失败变成通过。所有正式 job 显式 checkout 同一 source head，分别记录 PR source head、实际 checkout commit 和 GitHub event SHA，不能以旧 head 的日志或产物代替当前验收。

已提交的耗时种子仅用于确定性文件分片调度，保存来源 commit、run、Python 版本和原始报告哈希。完整执行但门禁失败的历史报告也可提供度量，不能保存或复用 PASS。Python 3.14 度量用于 3.10 时仅作运行时长估计；各版本仍按当前 head 独立完成全部覆盖与正式验收。新增文件用种子的平均秒数/测试作调度估计；汇总从当前 checkout 重读种子并核对内容哈希、实际权重与分组。

最终 head 还须通过 Static contract lint、Generated file contract、MATLAB native contract、LaTeX CUMCM、Production LaTeX attestation 及适用的 Optimization baseline 等远端检查。所有分片无论成功或失败均保存日志及逐项/文件/收集耗时；报告每版本 wall time 与所有分片总 runner time，实测后才说明收益，不用解析微基准替代完整回归证据。

Linux runner 可以用于 LaTeX / TeX Live、静态工具、生成文件、Git 来源快照等工具作业；作业内部调用 Python helper 不构成 Linux Python 正式兼容承诺。不得在没有明确兼容目标与验收依据时无限扩展完整 Python 矩阵，也不得在其他 workflow 隐藏执行 Linux 整仓完整 unittest。

仓库维护仅以 GitHub Actions 验收，本地运行测试和生成器均非前提。用户要求 GitHub-only 时不运行本地诊断。合并后复核实际目标分支的合并提交、刷新后提交及对应运行。集成分支推送只触发专项时，如实记录该模式。合入 `main` 后复核主线完整 CI。若要改正式 check 名称，先核对所有受影响目标分支的 required checks。无法核实时保留原名称及验证语义。

这项远端验收规则仅适用于 Skill 仓库维护。真实用户赛题的 Python / MATLAB 数值代码仍由用户在实际环境按 `full_fidelity` 执行，并按原有工作簿、回执与验收契约交付。

正式 MATLAB 原生数值 CI 在 Windows Server 2022 + MATLAB R2024b 上实测主求解和独立深化分析，核对已验收 XLSX 的交接和实际生成的 `RUN_RECEIPT`。用真实运行产物检验模型与代码的绑定，以及论文主张从主求解和深化工作簷取数的过程。绘图预览单独检查渲染结果。

### 9.2 解析复用的安全边界

普通等价 YAML 解析可以使用 PyYAML 已有的 `CSafeLoader`，不可用时回退 `SafeLoader`；无需编写 C 代码。有限容量的进程内解析缓存按当前内容哈希与 Loader 语义区分，核对真实字节并返回独立副本。每次读取仍观察当前字节；read-set、budget、currentness 和提交前重检继续执行。严格重复 key/alias/depth 限制与自定义构造器不能被普通 helper 替换。不得缓存 gate PASS、批准、回执资格、工作簿数值或项目可变事实。须保留纯 Python / 禁用缓存的远端诊断和回滚路径。

### 9.3 按影响面追加

按影响面在 GitHub Actions 中安排并核对：

- 路由或分类：从 `scripts/resolve_runtime.py` 验证代表性场景，兼容入口仍对外提供时同步验证；
- 同步器或状态：`tests.test_sync_project`、`tests.test_schemas`；
- 工作簿：`tests.test_result_io` 与 artifact checker 测试；
- MATLAB：模板静态测试与真实表头唯一匹配，涉及原生执行时核对 native job；
- LaTeX：编译 CUMCM HSK，检查成品与引用；
- 目录或产物契约：contract closure 和 structure 测试；
- 版本升级：版本一致性和远端生成索引检查。

测试失败时不得合并。不得通过删除测试、降低断言或把错误加入例外列表来掩盖真实冲突。

---

## 10. 兼容与迁移

旧项目沿各自固定的提交和启动约定重放。退役公开格式、目录或命令时，在发布说明列出受影响入口、替代方式、兼容窗口、旧提交获取方式、已验证的运行环境，以及显式升级和回滚步骤。采用原提交承担兼容时，新主线可以删除旧实现。仍提供的适配须写明退出条件。活动代码从当前权威读取规则，历史材料归档在 Git 或 `legacy/`。

主版本退役旧项目格式时，在首次写入前识别项目版本。对于旧版或版本不明的已有项目，写工具报告原因和原提交重放办法，零写入退出。验收时从初始化、同步等实际写入口执行，核对前后目录及文件内容。需要升级时，经用户明确选择，在副本上迁移并列明需重新验收的证据。

退役时同步调整生产者、消费者、公开入口、导航、生成范围和对应测试。用现行协议在真实入口验证仍需保留的能力，包括批准与模型绑定、实际工作簿数值和残差、论文与图表来源、编译及当前 PDF 检查、模型变化后的依赖失效。

---

## 11. 版本与验收证据

Skill、机器合同和产物格式按实际接口变化分别调整版本。保留仍有效的约束及其反例测试，生成差异由生成器给出，测试结果以对应提交的真实运行为准。

---

## 12. PR 描述

在第 3 节简报上补充实际改动、关联入口和远端验收记录。若修改超过 20 个活动文件，说明每组文件的职责以及需要在同一 PR 修改的原因。

---

## 13. 完成报告

写明改动的权威文件、行为或兼容性影响，以及以下结果。

- PR 的源分支、目标分支及合并状态。
- 最终 PR head、实际 checkout SHA、GitHub Actions 运行链接或 ID 和正式门禁结果。
- 已合并时，附目标分支的合并提交、刷新后的最终提交及核实的运行模式与结果。
- 检查仍在运行、失败或尚无证据时，注明具体项目和状态。

---

## 14. 快速判定：是否应该修改 Skill

只有同时满足以下条件，才应修改仓库：

1. 需求具有跨项目复用价值，而不是单个赛题的临时偏好；
2. 当前规则确实无法覆盖，或存在可复现的缺陷；
3. 修改位置存在明确权威事实源；
4. 能定义验收测试；
5. 不会用更轻量的项目级配置解决；
6. 修改后的维护成本低于它解决的问题。

若仅服务当前赛题，应优先写入该项目的 `模型论文框架.md`、项目状态或局部脚本，不应污染全局 Skill。

---

## 15. 新会话开场指令

> 维护 Vexushi1/mathmodel-skill。从 `main` 读取 `core/bootstrap.yaml` 和 `SKILL_CHANGE_GOVERNANCE.md`，确认目标分支的最新提交、重叠 PR 和权威文件。先给修改简报，再按规范开主题分支、提交 PR 和核对远端验收。

---

## 16. 本规范自身的修改

治理版本独立于 Skill 发布版本。修改本规范至少按 patch 或 minor 级别审查。覆盖新的主版本前复核适用范围，在简报中写明以下事项。

- 为什么现有规则不足；
- 新规则解决什么可复现问题；
- 是否增加不必要的流程负担；
- 是否需要同步 `AGENTS.md`、`core/bootstrap.yaml`、PR 模板和仓库索引。

本规范只保留当前有效版本，历史由 Git 保存。
