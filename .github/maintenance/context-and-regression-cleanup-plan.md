# 数学建模 Skill 减负计划：CUMCM 唯一默认模板、充分读取与历史测试清理

**审查基线**　2026-12-01，从 `main` 读取 v11.4.0，提交 `514acfda7edd1b1f27ee749406a4b0d3fd418446`。本文供维护者评审。分支交付一份计划，实施另走单主题 PR。实施时重新取得主线、适用合同和开放 PR 差异。下文固定提交的行号及实验均以本基线为准。

**论文模板**　主线已只保留 CUMCM HSK。新建、续写、审阅和编译共用这一套，其余论文模板及参考稿已删除。[对应改动和验收](https://github.com/Vexushi1/mathmodel-skill/pull/369)。

**充分读取是验收条件。** 新项目显式启用 `v11_full_read`，正式建模、正式单问和从咨询转入正式任务都先从同一固定提交读齐当版全部现行规范原文，再审题。跨会话、仅剩摘要或适用范围无法确定时，重取全套正文及完整当前《模型论文框架.md》。同一会话换阶段、小问、章节、新图或证据范围时，读取适用完整原文，保留前言、父级条件、例外及条件触发的来源。截断主动补读；条件未知时查明事实或按现合同保守扩大。维护和局部咨询按范围取读。普通用户无需为此新增启动校验、哈希比对或本地 checker。

**实施顺序**　固定对照、CUMCM 唯一默认模板、首批现行验证与旧版重放拆分已完成。#370 完成数值模板 README 的三处维护说明精简，#372 精简逐问写作与共用审查的重复说明，#373 完成导航分区。#375 完成四个任务包、两份 README 和两处 A2 的八段重复说明精简；#376 完成三份 Schema 的历史投影拆分；#377 完成 P2 旧 solver 例外拆分。#378 已完成 claim、A2 与 integration 的历史投影拆分；#379 已补齐现行 P2 反例；#380 已迁移旧 P2 驱动、81 个历史方法及其辅助链。#381 已拆分 writer 测试；#382 已拆分 G1A 当前比较保护与旧比较测试。#383 已退出旧 G1A 比较器，保留现行捕获和比较。#384 已退出 23 份固定历史夹具。#385 已退出剩余 R1/R3 逆推模块。#386 已修复分块覆盖的缺段报告。第6批进入归档与发布复核。现行正文直接写明触发条件、动作和交付。每项要求由一处说明，其他入口按需指向它。全读保留完整原文；体积按实际变化记录。继续使用项目统一的数值后端并保留可选能力。

**正文修改怎样验收**　措辞或注释精简，直接用原有用例对照固定参照和候选提交。读取来源、范围与顺序、适用条件、门禁或成品行为发生变化时，针对具体差异更新测试。旧版逐字还原从原发布提交取驱动、夹具与正文。PR 分列正式原文字节、分卷字节、测试净增减及对应行为用例。[首批实现与验收](https://github.com/Vexushi1/mathmodel-skill/pull/368)。

## 1. 二次审查的范围与测量结果

分别从正式启动清单、阶段读取计划、人工导航、维护 CI 四个入口追到实际文件。正式清单以 source part 的半开字节区间计数，按每个卷的登记长度独立求和，并核对提交中卷与来源字节。静态导入分析从七个历史模块起步，对 417 个 Python 文件解析语法树，再查文件路径动态装入、子进程和工作流命令。历史版本号、文件名和文件大小都只用来找候选。

| 入口 | 固定版本实数 | 改造时如何解释 |
|---|---:|---|
| 正式开场、正式单问的规范正文 | 149 个规范源，其中 131 个取全文、18 个取选段，229 段，**1,355,424 B** | 模型选择、触发条件、必要上下文、例外以及证据要求均计入。安装镜像只有 1 个，已按别名去重 |
| 传输这些正文的分卷 | 126 卷，**1,383,436 B**，其中包装 28,012 B | 分卷是上述正文的载体。不要将这两行相加。跨聊天恢复还需本项目的完整当前框架 |
| 元数据与整文件 | manifest JSON 为 143,652 B。149 个原文件整文件为 1,608,192 B | 实际获取多少元数据取决于接口。选段文件不能按整文件长度计费。上述各项均为 UTF-8 字节 |
| 文件导航 | `SKILL_FILE_INDEX.md` 的 Active Runtime & Reference 节有 794 条，含 368 个 `tests/`、4 个 `.github/` 路径 | 这 372 行合计 16,387 B（含清单语法和行尾）。若读取整个索引，只移动分区仍会读到这些字节 |
| 历史资料 | 7 个逆向重建模块 556,520 B。22 份来源区间 JSON 182,646 B，合计 **739,166 B** | 是仓库文件原始长度。它们作为规范源入卷的内容为 **0 B**。清理将降低维护阅读、导入和联动更新成本，不能把这个数字记为开场节省量 |

当前目录声明把 `tests/`、`.github/`、`legacy/` 整树列为非规范源。反过来，`docs/v8_writing_migration.md` 虽带旧版本号，3,230 B 全文仍被当前写作委托引用。`docs/semantic_state_runtime_refactor_plan.md` 全长 45,844 B，其中 2,622 B 是正式兼容规则。按 `docs/` 或旧版本号整目录清理会删到实际业务能力。本计划采用已按整树排除的维护路径，自身不占正式分卷正文。

历史参照：#365 已做过一轮规则精简。比较其合并前主线 `63e8dbac` 与本基线，规范源和卷数相同，卷总量从 1,394,992 B 降到 1,383,436 B。已经取得的 11,556 B 减量不计入本计划。剩余大文件必须以具体重复条款立项。条件模板与条件包合计 391,179 B，即使某次执行尚未激活相应业务阶段，正式全读仍须交付它们。

[启动与范围规则](../../core/bootstrap.yaml) · [登记及排除规则](../../core/rule_corpus_sources.yaml) · [正式分卷清单](../../core/full_reading/manifest.json) · [分卷构建器](../../scripts/rule_corpus.py) · [上轮精简 #365](https://github.com/Vexushi1/mathmodel-skill/pull/365)

### 阶段读取要单独核算

取仓库 19 个既有合成场景中的六个，按当前驱动读取首批 `read_now` 的计划值。不要在两行之间用不同的项目状态计算“优化率”。

| 请求与证据 | 首批 Skill B | 首批项目 B |
|---|---:|---:|
| 只同步已验收结果摘要，有有效项目证据 | 39,738 | 4,217 |
| 同样的摘要同步请求，未提供项目 | 316,349 | 0 |
| 已登记图只改配色与线宽，证据有效 | 52,701 | 4,262 |
| 仅改配色与线宽，未提供项目 | 290,263 | 0 |
| 修改图样式并要求平滑数据 | 552,252 | 4,217 |
| 调整 CUMCM 摘要措辞，渐进写作 | 79,111 | 0 |

这些数字排除了后续按条件补读、附件和对话历史。该驱动的 `actual_read_tokens` 为空。缺项目、证据失效或要求改变数据可以合法扩大读取范围。切换阶段、小问、章节、图设计或证据身份时，按当期规则补取正文。正式场景维持全文。只有同阶段且证据与适用原文仍完整可见时才复用。收益报告分别写正式卷字节、同场景阶段读取字节、维护作业时间。只有真实客户端实测才能另报 token 或耗时。

[读取合同](../../core/runtime_assurance_contract.yaml) · [阶段案例](../../tests/reading_plan_cases.py) · [计划字节定义](../../scripts/reading_plan.py)

### 写作阶段的实测优先级

在固定版本上，用 `read_stage.select_sources` 解析 CUMCM 写作合同的阶段，合并同一文件重叠区间后统计 `planned_bytes`。下表是对应阶段选择的 Skill 原文，未包含项目事实、题面、附件及客户端传输。上一表 79,111 B 是摘要措辞修改场景的首批路由量，两种测量范围分别报告。

| 阶段或条件 | 选取正文 |
|---|---:|
| 问题重述 / 问题分析 / 假设、符号与准备 | 1,899 / 6,496 / 2,750 B |
| 摘要、标题与关键词 | 5,849 B |
| 逐问模型、求解、结果与检验 | 52,744 B |
| 同一逐问阶段，另启用命题或证明 | 154,176 B |
| 草稿语义审查 / 终审交付 | 214,805 / 229,649 B |

逐问先检查重复的公式、算法与证据说明；草审聚焦内容和论证，终审另含成品与交付，分别对照职责。凡主张是重复项，列出两个来源的原文区间、原触发、唯一保留处及各调用入口。验证正常问、含证明问、含伪代码问、某问证据过期四种状态；草审不能提前授予最终交付资格。允许条件复杂的问读取更多。复测同一项目各阶段首批、追加和累计读取量，并用同一题面、框架、工作簿、图与既有输出比对论文内容。普通场景、条件场景各自报告。没有实测客户端 token 或真实论文质量数据时，仅报告字节与所覆盖行为。

[阶段读取实现](../../scripts/read_stage.py) · [写作状态与阶段](../../core/writing_runtime_contract.yaml) · [写作推理原文](../../core/writing_reasoning_contract.yaml)

## 2. 直接影响建模上下文的删改清单

### 2.1 只保留国赛论文模板

唯一主文件为 [CUMCM HSK 主稿](../../templates/latex/cumcm/hsk/hsk_main.tex)，章节由[模板清单](../../templates/latex/cumcm/hsk/template_manifest.yaml)编排。所有赛事在同一骨架中写作，题面决定语言、篇幅、匿名和声明。项目按需交付 Word。

| 位置 | 操作与验收 |
|---|---|
| 文件与全读清单 | 删除其他论文起稿、独立示例、参考稿和专用起稿说明，同步清单与索引。扫描论文模板目录，只能找到一个可编译主稿。 |
| 路由与写作 | 已知、未知、未指定赛事都选中同一主稿。保留项目真实身份、完整推理原文、审批与跨会话读取。 |
| 编译与 CI | 只用 CUMCM HSK 的 XeLaTeX/Biber 配置。实际编译同一模板的电子稿与打印稿并逐页检查。移除旧模板加载、编译、取回和展示入口。 |
| 测试 | 按[仓库治理第 9 节](../../SKILL_CHANGE_GOVERNANCE.md#9-测试与验收)从当前入口验证起稿、读取和成品。 |

### 2.2 入卷文字的精简候选

| 候选与位置 | 拟执行的最小修改 | 保留内容与否决条件 |
|---|---|---|
| **两条纯维护指针，已由 #368 完成**。基线 Python `templates/code/starter/README.md` 第 54 行、MATLAB `templates/code/matlab/README.md` 第 42 行末尾各有相同的“合成用例见 …” | 已删除两处指向 `tests/audit_auxiliary_smoke.py` 的句尾。保留真实用例与维护者的检索路径。它仍由现有测试直接导入。两份 README 中的其余正文在此试点不动 | 不能把同一行的回执语义一并删掉。独立复查 1.0/1.1/1.2、主辅来源、真实输入、摘要和旧读器拒收行为 |
| **混有维护命令的三处文字**。MATLAB README 第 38、50 行，Python starter README 第 62 行 | 把仅面向仓库维护者的合成案例路径、如何派发 CI 等信息留给对应维护入口。按句迁移 | 明文保留项目统一后端、支持的历史读取、新项目混用后端的拒绝、真实运行与批准的区别、旧工具对不支持比较扩展的处理。五条含测试路径的正文行共 2,650 B，绝不按整行删除或全数计作收益 |
| **四个任务包的比较说明**。mechanism 第 99 行、optimization 第 120 行、prediction 和 statistics_ml 各第 30 行 | 四处各有逐字相同的 222 B 段落。每个包保留“主结果核对后、需要比较时”的触发句，指向 `modules/03_result_analysis.md` 的“按需多模型检验与同模型多算法检验”。共同要求由该节维护 | 单独从任一包进入也须取得完整规则。保持同后端、合法数据、共同评价、独立证据、多模型与同模型多算法的判别。如果某个入口只给标题或必须多读大段无关内容，保留该入口的局部说明 |
| **双语言 README 的辅助输入说明**。上述两行各有逐字相同的 746 B 段落（行尾换行除外，含此前提到的维护指针） | 句尾试点已完成。后续再判断能否让公共规范归属 `core/user_execution_contract.yaml` 的 `code_delivery.auxiliary_inputs`，模板只留语言所需提示、触发和明确入口 | 两边都要能取得完整字段、版本和失败规则。分别走“只打开 Python 模板”和“只打开 MATLAB 模板”验证。复制到项目后的可用性也要查。与前两项有范围交叠，不能叠加毛收益 |
| **主求解与独立深化的 A2 条款**。`modules/03_solve_validate.md` 第 159 行、`03_result_analysis.md` 第 157 行共享 306 B 文句 | 列为后备。仅在两种独立阶段都能按触发读取 `core/model_code_conformance_contract.yaml` 的对应范围时收拢 | 默认路径继续保持 A2 自愿启用。代码一致性、明确人工批准、实际运行和结果验收各自成立。否则保留两处 |
| **大体量但有唯一职责的正文**。写作推理合同、论文写作协议、状态 Schema、模型设计、绘图规范、条件模板与包 | 按第 2.1 节保留 CUMCM HSK，清除其余论文范本。按当期登记读齐规范。每项精简给出原句、承接处、差异与反例 | 必须保留完整规范、例外、条件、父级段落和脱离特定模板时的回退。按字数、版本前缀或关键词删整卷不予通过 |

**试点实测。** 在固定源码的临时读取视图中，只拿掉上述两处各 51 B 的相同句尾，用仓库的无写入构建函数重新分卷。得到 149 源、126 卷、229 段，路径／角色／别名相同，只有这两个源的内容身份变化。正文从 **1,355,424 → 1,355,322 B**，减少 **102 B**。含包装的卷总量从 **1,383,436 → 1,383,335 B**，减少 **101 B**。封装偏移也占字节，因此两个量可以不同。这两句已随 #368 合并并完成该 head 的回归，后续不重复计入收益。其余候选的净收益待测。

[Python 模板说明](../../templates/code/starter/README.md) · [MATLAB 模板说明](../../templates/code/matlab/README.md) · [运行业务合同](../../core/user_execution_contract.yaml) · [比较类型与证据](../../modules/03_result_analysis.md) · [A2 合同](../../core/model_code_conformance_contract.yaml)

## 3. 导航误导与历史维护负担

### 3.1 修正人工查阅的默认入口

`scripts/generate_indexes.py:135–152` 对大多数非 `docs/` 路径返回 `active_runtime_reference`。生成索引又将该组表述为默认活动导航。结果是维护者或助手手动查看导航时容易打开 368 个测试文件条目，甚至跟入版本逆向重建代码。选择器和正式语料采用另一套显式登记，已排除这些路径。另有两份兼容文档出现在迁移分区，却含正式读取的全文或选段。

拟改生成器的展示分类。将 `tests/` 与 `.github/` 分入测试／仓库维护区，仍可检索。保留兼容文档所在分区，同时在分区说明或条目旁标明正式委托的全文／选段及其登记来源。保持原有文件索引覆盖、模板索引例外、MANIFEST 完整性和镜像。验收时比较两份索引的分类、条目并集和规范语料身份。导航改动若使建模端加载索引或维护目录，应回退。既有 `test_v931_repository_hygiene_index.py` 锁定部分分区，须同步更新对应展示断言和更强的覆盖断言，不手工改生成清单。

[索引分类实现](../../scripts/generate_indexes.py) · [现有索引](../../SKILL_FILE_INDEX.md) · [索引分区测试](../../tests/test_v931_repository_hygiene_index.py)

### 3.2 逐类处置七个历史重建模块与 22 份区间夹具

七个起点位于[固定历史提交的 `tests/`](https://github.com/Vexushi1/mathmodel-skill/tree/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests)：`writing_slimming_reference.py`、`w2_numeric_display_reference.py`、`w3_proposition_reference.py`、`v1120_release_reference.py`、`r1_continuity_reference.py`、`r2_answer_reference.py`、`r3_concision_reference.py`。七个模块登记的身份／重写路径去重后共 90 个，其中 86 个也是现行正式规范源。**待退出日常依赖的是这七个模块对旧版本的字节逆变换。它们提到的 86 个现行规范源继续受保护。**

#380 已移出 W1、W2、W3、v11.2 与 R2 五个逆推模块。#385 经[主线依赖盘点](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46746421825)退出 R1、R3，两个原件合计 457,898 B，与固定 `81393802` 的 Git blob 一致。历史重放保持原驱动、夹具及断言。

基线有 22 份来源区间 JSON（13 份 v10、9 份 v11）和 1 份 G2 批准差异 JSON，共 204,681 B。23 份均与[固定历史夹具](https://github.com/Vexushi1/mathmodel-skill/tree/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/fixtures)的 Git blob 一致。#383 已完成现行比较器切换；#384 经[主线依赖盘点](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46731908990)确认现行调用已解除，移出夹具及路径触发，固定重放命令保留。另保留 `tests/fixtures/r2_answer_delivery/`，它给真实 Python／原生 MATLAB 答案交付提供样本。名字中的 R2 与历史反推文件相似，用途完全不同。

| 文件／调用 | 当期应保留 | 归档或改接方式 |
|---|---|---|
| `tests/module06_sources.py` | 17 个直接测试调用方中 14 个只用 `review_text()`，当前评审源由入口及两份叶文档组成。1 个仅取历史函数，2 个混用 | 抽出只读当前文本的小夹具，先改 14 处 import。不要为多个旧版本继续给同一辅助函数增加条件 |
| `tests/reading_plan_observer.py`、`current_reading_behavior.py` | 当前 19 个场景保留动作、资源、范围、资格和暂停点；现行反例覆盖元数据、产物资格、输出及写作两份运行镜像 | 原 `test_reading_plan_evidence.py` 的 81 个方法及旧驱动在固定提交 `81393802` 完整重放；辅助链退出默认收集 |
| `tests/test_runtime_consistency_repairs.py` | 30 项中 12 项动作／路由、3 项当前读取、5 项图表行为留在默认回归 | 前 10 项是历史投影。拆类后移走不必要的顶层 import。混合测试仍要逐断言核对 |
| `tests/test_v10280_source_span_migration.py`、`v10270_runtime_measurement.py` | 36 项迁移测试中，第 406–429 行的“整节读全”有现行业务价值。以真实选择器校验目标键、父条件、相邻节与实际字节 | 旧 2055→2059 行及跨版本摘要留在冻结重放。固定版本内部的哈希核对继续保留 |
| `test_optimization_baseline.py`、G1B 观察驱动 | 无批准禁求解、已有有效批准后等待用户运行、恢复只读、显式意图优先、渐进写作必须能独立失败 | G1B 结尾将缺少正向动作记为诊断，对安全冲突才返回非零。把真正必需的动作交给现行测试，并保留合法延迟与等待 |
| 主张证据、图、CUMCM、数学写作 | 验收期间读取策略变化时阻断。图生成、碰撞、预览批准、替换产物后失效。守恒、整数可行、留出误差与反解容差的小例。跨竞赛使用唯一模板时的真实赛事边界、复杂写作回退和缺配置处理 | 按断言拆旧摘要和版本投影。图套件共 39 项且向其他套件提供生成器和样本。不要整文件退役。正文 0–4 条命题与旧编号可读都应继续测试 |

**可复现的误拦。** 状态 Schema 末尾只加一行注释，YAML 语义相同，旧检查先因摘要变化报错。即使临时更新摘要仍因 2059 行限制失败。在 `core/output_contract.yaml` 的 `per_question` 前加空行，生产选择器仍为 `exact`，选中原文逐字节相同，区间从 [470,516] 移到 [471,517]，R3 逆变换却拒绝。现行测试要接受新提交里合法移动的原文，同时能拒绝同一提交中的伪造、截断或缺段。

[历史来源范围检查](https://github.com/Vexushi1/mathmodel-skill/blob/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/v10270_runtime_measurement.py) · [场景比较器](https://github.com/Vexushi1/mathmodel-skill/blob/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/reading_plan_evidence.py) · [整节读取测试](../../tests/test_v10280_source_span_migration.py) · [现行答案交付](../../tests/test_solver_backend_end_to_end.py)

### 3.3 CI 与冻结重放

1. `.github/workflows/ci.yml` 同时涉及明确列模块的 targeted 模式和双 Windows 版本的正式分片。专项模式也先发现全体测试，再筛选模块。只删命令行中的模块名可能留下收集阶段的导入错误。
2. `optimization-baseline.yml` 的 P1 以两个固定版本对比。P2、G1A 会把旧版与当期候选比较。后续还有 G1B 和实验探针。区分每一步是在验证当期行为、复现历史还是提供诊断。当前必需测试独立出结果，历史回放在维护者显式调度时仍能严格失败。保留单独开启的真实 MATLAB 渲染预览、产物和无写入检查。
3. `refresh-generated.yml` 能在生成内容有变且为 full 模式时调度 Optimization。必须同时检查 bot、PR 事件、路径过滤和手动触发。同步维护 `test_ci_platform_policy.py`、`test_generated_workflow_hardening.py`、`test_p6b_matlab_preview_contract.py` 的有效保护。按治理调整适用的 Optimization 验收，保留同一最终提交上的正式 check 名称及验证责任。
4. 冻结重放应有完整 Git 对象与独立干净工作树。#366 候选重放的比较端为 P1 左端 `8a92a792`、P1 右端兼 P2 左端 `0eecaf92`、G1A 左端 `5b7828ec`、候选 `81393802`。当前合并提交另为 `514acfda`。保存完整 SHA、tree、实际 checkout、驱动／案例／声明身份、环境、原始输出与复算命令。单靠 ZIP 或报告内的版本标签不足以运行依赖 Git blob 的检查。对历史计时记录 runner 及差异，不要求跨环境复出同一毫秒值。
5. 已于 2026-12-01 取得 #366 的 `optimization-source-inputs` 与 `optimization-p2-evidence` 原始 ZIP，SHA-256 均与 GitHub artifact 记录一致（ID 分别为 `15017151154`、`15017351087`）。P2 原始报告已留存；来源包用于核对候选提交与 tree，固定重放仍使用完整 Git 对象。GitHub 所列到期时间分别为北京时间 **2026-12-02 19:22:07**、**2027-02-23 19:22:01**。

[主 CI](../workflows/ci.yml) · [Optimization](../workflows/optimization-baseline.yml) · [生成后调度](../workflows/refresh-generated.yml) · [CI 收集与汇总](../../scripts/ci_unittest.py) · [已发布候选的运行](https://github.com/Vexushi1/mathmodel-skill/actions/runs/45603758892)

## 4. 实施顺序、依赖与回滚

**已合并（2026-12-02）。** #368–#386 已进入主线，后续实施基于 `f3c028dc945fb1fc03f2211d47d31d377a070644`。#373 合并提交的 [main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46640478607)和 [main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46640478608)通过；#374 合并后 [main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46649825873)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46649825887)通过。

- [#368](https://github.com/Vexushi1/mathmodel-skill/pull/368)：合并提交 `9dda894dfd4f76113ff5a7707f0d5ff16e520113`。最终 head `d2be57f5` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46555055984)与 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46555056010)通过。
- [#369](https://github.com/Vexushi1/mathmodel-skill/pull/369)：合并提交 `0a474227dc14a578141a1617681b38c9dda1be36`。最终 head `46a7d287` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46576432122)与 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46576432116)通过。
- [#370](https://github.com/Vexushi1/mathmodel-skill/pull/370)：三处数值模板维护说明已精简，正式原文与分卷各减 838 B。合并提交 `df747555354ca2c35b64a08c9d4fc774692b3fd4`；最终 head `609cd90e` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46611811719)与 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46611811707)通过。
- [#371](https://github.com/Vexushi1/mathmodel-skill/pull/371)：完整分片已启动时复用同提交运行，避免重复派发；完成状态仍核对正式汇总门。合并提交 `d26612de6c106631bd144a683d6d30ff0f806e79`；最终 head `ac860b3e` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46613712410)通过。
- [#372](https://github.com/Vexushi1/mathmodel-skill/pull/372)：逐问写作与共用审查精简，正式原文减 846 B、分卷减 983 B、测试与夹具减 8,611 B；旧 module06／P3B 证明改由固定提交重放。合并提交 `34aa7ebf048add5f3f41c2dc592047a3fc858a66`；最终 head `fe1ec4ed` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46615231755)与 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46615231751)通过。
- [#373](https://github.com/Vexushi1/mathmodel-skill/pull/373)：888 个索引条目完整保留，默认活动区由 792 条变为 413 条，379 条维护记录单列，正式原文及分卷不变。合并提交 `df16139a2e460e258bc31b62e8f210d77f5f6f8c`；最终 head `037b1872` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46615581957)与 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46615581814)通过。
- [#374](https://github.com/Vexushi1/mathmodel-skill/pull/374)：治理第 4 节明确 Skill 写作简洁、直接说明触发、动作与交付，治理版本升为 1.0.9。合并提交 `78351a5cf87d47b5e6c1904e92bb355ee9bfb678`；最终 head `02996e6b` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46644789752)与 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46644794480)通过。

- [#375](https://github.com/Vexushi1/mathmodel-skill/pull/375)：正式原文及分卷各减 1,232 B，145 个来源、221 个片段不变，125 卷合为 124 卷。合并提交 `7be8588852aeae9aa80489a7ddc60f3bb373f2ba`；最终 head `adf6d5bd` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46650431365)及 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46650435760)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46656232013)通过。
- [#376](https://github.com/Vexushi1/mathmodel-skill/pull/376)：三份 Schema 测试保留现行 9 个方法，旧 11 个方法在固定提交重放。合并提交 `b154ff7a1cfedb9614bcdbef5ec2eb4c9b6e0b07`；最终 head `be4f5af3` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46656729376)及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46656729558)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46662934915)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46662934887)通过。

- [#377](https://github.com/Vexushi1/mathmodel-skill/pull/377)：旧 solver 两个方法转入固定重放，现行读取增加重复加载与指纹反例。合并提交 `4644af17f152a530e99bb0bc1cad220e32d3fc39`；最终 head `d525eb35` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46664447652)及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46664447448)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46669776707)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46669776625)通过。
- [#378](https://github.com/Vexushi1/mathmodel-skill/pull/378)：claim、A2 与 integration 保留 15 个现行方法，补 1 个 Schema 方法，旧 24 个方法固定重放。合并提交 `9880dc83c64d19fb9e15b0934d7add91d81625f6`；最终 head `aeba382d` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46671452996)（双版本各 3221 项）及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46671453089)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46678827337)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46678826878)通过。
- [#379](https://github.com/Vexushi1/mathmodel-skill/pull/379)：现行 P2 测试由 7 个增至 10 个。合并提交 `fbfdd3eed7537a2cef868f55223936858c3502b2`；最终 head `cdd06f40` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46680754686)（双版本各 3224 项）及 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46680754853)通过；合并后 [main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46686807817)与 [main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46686807918)通过。
- [#380](https://github.com/Vexushi1/mathmodel-skill/pull/380)：P2 旧驱动及十个历史文件退出默认依赖，源码净减 456,907 B；原 81 个方法固定重放。合并提交 `a2dd901afcfffcb6265034c06bb425a203b75257`；最终 head `6dbab529` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46687987071)（双版本各 3143 项）及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46687987417)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46694453177)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46694453269)通过。
- [#381](https://github.com/Vexushi1/mathmodel-skill/pull/381)：保留 writer 三个当前方法，原六个方法固定重放。合并提交 `b9acd4bf1ec8965691cae343c1b3d5362880006d`；最终 head `28505559` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46695677929)（双版本各 3140 项）及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46695678110)通过；[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46702268183)通过。
- [#382](https://github.com/Vexushi1/mathmodel-skill/pull/382)：现行 G1A 六项验证保留，旧八项固定重放。合并提交 `d5c93761e855f90c34528f10b04a51d2f0e807eb`；最终 head `0ff0c543` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46703378372)（双版本各 3136 项）及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46703377818)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46715383538)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46715383654)通过。
- [#383](https://github.com/Vexushi1/mathmodel-skill/pull/383)：旧 G1A 比较器退出，保留九个现行函数与六项测试。合并提交 `33c77ebde1b05fd3f131f8278ce24725bc8e73ea`；最终 head `9894d785` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46717471808)（双版本各 3136 项）及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46717471892)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46730252960)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46730253209)通过。
- [#384](https://github.com/Vexushi1/mathmodel-skill/pull/384)：23 份历史夹具退出，减 204,681 B。合并提交 `c150bae69c8355e06c9d4bff17c4b75565189ae8`；最终 head `5ac28da7` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46732667435)（双版本各 3136 项）及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46732667444)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46745605322)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46745605116)通过。
- [#385](https://github.com/Vexushi1/mathmodel-skill/pull/385)：R1/R3 两个历史逆推模块退出，减 457,898 B。合并提交 `b17e585297a306dd54455ffe90df5ad026cde2e4`；最终 head `bb9eafc0` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46747296001)（双版本各 3136 项）及 [Optimization／历史重放](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46747295696)通过；[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46759807782)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46759807787)通过。
- [#386](https://github.com/Vexushi1/mathmodel-skill/pull/386)：修复分块覆盖缺段报告，保留健康块；合并 `f3c028dc945fb1fc03f2211d47d31d377a070644`，最终 head `cd61fdbc` 的[完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46761002574)及 [Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46761002573)通过，双 Windows 各覆盖 3136 项、汇总无错误。历史重放条件未触发，沿用 #385 固定历史证明。[main 生成](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46770977727)通过，[main 完整 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46770977849)待复核。

每批在实施 PR 中记录改动与验收。下表只将已合并的工作记为完成；原始测量与 46 项清单保留基线口径。

| 批次 | 交付与主要动作 | 验收和回退 |
|---|---|---|
| 1　固定前后对照（已完成） | 已保存固定版本的读取范围、规范字节及当前能力样例；#366 原始产物已取得并核对 SHA。 | 对照正式读取、用户批准、工作簿及成品，核实每个退出来源。 |
| 2　统一模板（已完成） | #369 已完成第 2.1 节的文件删除、登记、路由、编译和 CI。 | 从正常入口实例化唯一主稿；正式全读覆盖当版全部规范；逐页查看真实 PDF。 |
| 3　精简实际读到的重复原文（已列明重复段落已合并） | #368 两句维护指针、#370 三处 README 维护说明及 #372 写作／共用审查精简已完成。#375 完成四个任务包的比较说明、两份 README 的辅助输入说明及两处 A2 条款精简，保留触发与完整 Authority 入口，复用现有测试 | 同题前后比正式正文、阶段初读/追加字节和成品；证明、算法、失效证据、跨问承接及真实图表去向分别跑反例。收益为负或语义不等价，恢复该条；不设统一 KB 上限 |
| 4　纠正导航（已完成） | #373 将测试与维护条目单列，为兼容文档标明正式全文／选段读取，保留 888 个条目和规范语料 | 当批 379 条维护记录移出默认活动区；正式原文和分卷字节不变。分类变更不应给建模用户新增读取任务 |
| 5　拆历史测试并切换 CI（已完成） | #368 已拆分现行读取、图夹具与冻结重放，#372 完成 module06／P3B 拆分，#371 修复完整 CI 重复调度。#376 已拆分三份 Schema 测试的旧版投影，#377 完成 P2 旧 solver 例外拆分。#378 完成 claim、A2 与 integration 的历史投影拆分。#379 已补齐现行反例。#380 已退出旧 P2 驱动及其辅助链，81 个方法固定重放。#381 已保留 writer 三个现行方法，原六个方法固定重放。#382 完成 G1A 比较测试拆分。#383 已退出旧比较器，现行九函数及六项验证保留；#384 已退出 23 份历史夹具；#385 已退出 R1/R3，保留固定重放。 | 当期消失的每条断言均有承接或可复算的旧证明。Windows 两版本各四片、实际 checkout 和汇总齐全；同一 head 上按治理检查 MATLAB、LaTeX、生成文件及适用 Optimization。漏断言或少分片就回退该批 |
| 6　归档与发布复核（进行中） | #366 原始证据已留存，#373 合并后 main 已复核。继续逐组归档默认不再使用的旧逆推模块，核对各批最终 head 和合并后 main，完成版本与迁移说明；保留旧 tag、旧项目数据及只读重放入口 | 核对无现行动态/静态反向依赖；旧 pin 回放、普通新项目、正式单问、跨会话全读恢复和当版 PDF 全页终审均有实证。未实测的客户端收益不作发布承诺 |

**独立修复项。** 实测二参数 `validate_chunk_coverage` 在可取得固定 Git 原文时收到坏块 [1,3]（只送第 1、3 行）与好块 [5,5]，会返回 `complete=false`、`missing_ranges=[]`。传入独立原文则返回 `missing_ranges=[[1,3]]`。现行 `read_stage.py` 采用后一入口。本批让一致的有效来源身份取得固定 Git 原文，不因坏块跳过核验；坏块不计覆盖，健康块保留。测试核对隐式/显式原文、准确缺段、等长替换、混源及未知 pin 的结构兼容。已由 #386 的完整 CI 验收并合并；合并后 main 待复核。

[二参数及显式原文处理](../../scripts/reading_plan.py#L178-L257) · [实际阶段读取入口](../../scripts/read_stage.py#L297-L332) · [现有截断测试](../../tests/test_reading_plan.py#L440-L451)

## 5. 如何验收唯一模板与其余现行能力

前后使用同一题目、同一项目状态、同一来源和同一观察口径。候选的规范摘要随此次合法变动更新。对同一提交的读取和对同一项目证据的审批绑定继续严格。检查独立期望与真实产物，不允许单用被测函数生成期望结果。新加试验仅补现有断言的缺口。下表用于仓库维护，普通建模用户不承担额外的本地 checker 或重复审批。

| 能力 | 正常样例必须做到 | 负例必须阻断、补读或回退 |
|---|---|---|
| 正式单问、恢复与选读 | 显式 `v11_full_read` 的新项目／正式单问取得全卷后审题。跨会话恢复全卷及完整当前框架。局部复核 Q1 取必要 Q2 上游，完整终审覆盖全题 | 缺卷、缺父级、错提交、等长替换、混合来源不能报完整。缺锚点按合同回退整份现有文件，缺来源报错。正文读取不能授予业务门通过 |
| 唯一论文模板 | 检查已知赛事、未知赛事和未填赛事全部使用 CUMCM HSK，项目身份、语言与当届要求来自实际材料。 | 模板目录、编译器及 CI 均只有一个论文模板入口。 |
| 审题、批准、用户运行 | 逐项 Qn-REQ 关联定义、返回值、工作簿位置与论文。双审后明确批准。纯措辞沿用有效批准。项目唯一后端。用户运行 full-fidelity | 漏必答量、模型语义改变仍沿用批准、无批准就交主求解、缺必要上游或状态失效被忽略，均应暴露 |
| 双后端、实算与结果交接 | Python 与原生 MATLAB 的真实微例覆盖返回值及工作表、并列峰值、精度与停止事件。辅助文件及回执绑定真实来源 | 缺结果位置、错对象／单位、漏并列或停止证据。主文件相符但辅助文件变动。把旧读器不支持的 1.2 隐式改成 1.1，须检出 |
| 深化检验 | 由必要性决定是否开展。要求时保留敏感性／稳健性、多模型、同模型多算法、共同评价与适用证据 | 只更换随机种子冒充不同算法、用敏感性替代已登记的必做比较，或验收期间证据漂移，均应失败 |
| 绘图、写作与终审 | 样式局改维持数据。改平滑触发扩大。可编辑机理图保持结构、真实预览与人工批准。模板先行逐问写作，Word／LaTeX 均遵守正文命题上限。最终 PDF 有与当版页面绑定的全页检查 | 图被替换后沿用旧批准、第 5 条命题靠旧理由放行、只查编译日志或旧 PDF 就声称新 PDF 已逐页检查，均不能通过 |
| 旧项目、CI 与回滚 | 旧项目按原有 pin、启动和读取合同继续。历史身份用于读证，当前项目按当前批准和结果接续。真实入口与分片汇总保留 | 普通启动强制校验、写回旧项目、历史哈希自行授予新批准、错 head／缺分片／漏 ID、手改 MANIFEST 或用旧成功记录顶替当前运行均须拒绝 |

**完工口径。** 正式正文与分卷实际净减、每项删掉的现行条款有可达替代、确属维护说明，或明确属于第 2.1 节有意退役的两套工程。同一组局部场景同时报告 Skill 与项目的初始及必要追加读取。核心行为反例均独立失败。旧回放可复算，当前回归不依赖历史逐版重建。按同环境比较 CI 墙钟及分片总 runner 时间。若只有仓库／导航变小，就只报告这项收益。对会话 token、实际完成率与人类输出质量，保留“未测”，需要该种结论时另用同题真实客户端对照。

[能力参考用例：正式读取](../../tests/test_formal_reading.py) · [项目与小问集成](../../tests/test_question_runtime_integration.py) · [后端与实际结果](../../tests/test_solver_backend_end_to_end.py) · [多模型与多算法](../../tests/test_analysis_comparison.py) · [命题兼容](../../tests/test_w3_proposition_body_limit.py) · [提交门](../../tests/test_c2_submission_gate_integration.py)

## 6. 实施边界、并行分支与复算口径

- #349、#350 已关闭，末提交均经 #351 纳入主线。保留其中固定来源的读取完整性功能。#339–#347 当前仍显示 open，但这九个 head 均是本基线的祖先。#355 与主线分叉，涉及把其计划归入登记表的维护排除项。#348 有独立客户端试验。实施前逐个比对真正重叠的行与来源。本计划不处理其他 PR 生命周期。
- 每个实施 PR 列出源改动、适用的治理变更、回滚点、当前与历史测试去向以及最终 head 的 GitHub 结果。受管的清单、分卷、仓库哈希由远端生成。正式保护的名称或责任若需调整，须同步处理仓库治理和平台实际设置。本计划保留充分读取的启动合同。后续实施会调整新项目的论文模板选择；旧项目及其已批准记录、工作簿和既有源码按原 pin 继续。
- 普通维护者复算正式语料可在固定 checkout 只读执行下列 Python。阶段计划的原始输入在 `tests/reading_plan_cases.py`，对应既有驱动的案例索引为 0、1、9、10、11、18。历史测试和导航适用范围另按附录逐项查。不要求建模项目用户运行这些命令。

```python
import json
from pathlib import Path

manifest = json.loads(Path("core/full_reading/manifest.json").read_bytes())
sources = manifest["sources"]
parts = [part for source in sources for part in source["parts"]]
print("source files, volumes, parts", len(sources), len(manifest["volumes"]), len(parts))
print("selected source bytes", sum(p["end"] - p["start"] for p in parts))
print("volume bytes", sum(v["bytes"] for v in manifest["volumes"]))
print("whole source file bytes", sum(source["bytes"] for source in sources))
```

[维护治理](../../SKILL_CHANGE_GOVERNANCE.md) · [汇入主线的 #351](https://github.com/Vexushi1/mathmodel-skill/pull/351) · [发布候选 #366](https://github.com/Vexushi1/mathmodel-skill/pull/366) · [主线正式 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/45608722874)


## 7. 第6批：归档与发布复核（2026-12-02）

对照正式 v11.4.0 固定提交 `514acfda7edd1b1f27ee749406a4b0d3fd418446` 与 #386 合并提交 `f3c028dc945fb1fc03f2211d47d31d377a070644`。前者 tag 未变，后者尚未发布。

| 指标 | 基线 | 当前 | 净减 |
|---|---:|---:|---:|
| 正式原文 B | 1,355,424 | 1,337,820 | 17,604（1.30%） |
| 分卷 B（含分卷载体开销） | 1,383,436 | 1,364,612 | 18,824（1.36%） |
| 原文来源 / 片段 / 卷 | 149 / 229 / 126 | 145 / 221 / 124 | 4 / 8 / 2 |
| 默认活动导航条目 | 794 | 412 | 382（48.11%） |
| tests/ 跟踪文件 / B | 368 / 5,234,283 | 338 / 3,881,844 | 30 / 1,352,439 |
| LaTeX 模板目录 B | 106,533 | 65,171 | 41,362 |
| 仓库跟踪文件 / B | 987 / 19,896,682 | 938 / 18,456,044 | 49 / 1,440,638 |
| 单版本完整回归发现数 | 3309 | 3136 | 173（5.23%） |

字节按对应 Git tree 和正式清单复算；导航按索引活动分区计数。七个逆推模块 556,520 B、23 份历史 JSON 204,681 B 全部退出当前树，属于 tests/ 净减的一部分。历史文件和导航不计入模型开场正文，不与分卷收益相加。

[当前 P2 原始报告](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46761002573/artifacts/15548107108)：同一驱动、19 个合成场景全部通过。初始 Skill 计划读取总量 5,175,556 → 5,175,434 B（18 案增加、1 案减少），项目计划读取总量 25,711 B 不变。正式全文与阶段选读分开计量。

| 同一报告的场景 | Skill 计划 B（前→后） | 项目计划 B（前→后） |
|---|---:|---:|
| facts_current | 39,738 → 39,819 | 4,282 → 4,282 |
| facts_unscoped | 316,349 → 316,463 | 0 → 0 |
| style_current | 52,701 → 52,782 | 4,328 → 4,328 |
| style_unscoped | 290,263 → 290,344 | 0 → 0 |
| style_data_change | 552,252 → 552,343 | 4,282 → 4,282 |
| cumcm_writing | 79,111 → 77,237 | 0 → 0 |

原报告实际读取字节与 token 未记录；未测条件触发追加读取、完整真实会话耗时、完成率及论文质量。

[基线 main](https://github.com/Vexushi1/mathmodel-skill/actions/runs/45608722874) 与 [#386 PR](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46761002574) 的双 Windows 四分片墙钟/runner 总时长（秒）：3.10 为 1743.591/4497.297 → 1576.081/4466.745；3.14 为 946.090/2832.264 → 1263.257/3856.556。运行有波动，不承诺加速；#386 main 完成后补同类对照。

历史验收：#368 main 46599028436 取消，后继 #369 main [46599066341](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46599066341) 成功；#370 main 46615744395、#371 main 46619700827 取消，后继 #372 main [46620265430](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46620265430) 成功。已核对祖先关系，不把取消写成通过。#373–#385 各合并 main 完整 CI 均成功。

证据归档：#366 的原始来源 ZIP（15017151154）与 P2 ZIP（15017351087）重新下载或读取归档并核对 GitHub SHA-256；#385 的[固定重放 ZIP](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46747295696/artifacts/15540302455)及 #386 来源/P2/PDF ZIP 一并归档。七份原始 ZIP 完整性检查及 SHA-256 均通过。固定历史提交 `813938026bbfb0ea86ca1354b35aa015fcd9475f` 重放 16 模式，另保留旧比较 8 案及既有冻结入口；#386 未改历史工作流。

PDF 复核：#386 [电子样稿](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46761002574/artifacts/15547328313) 3 页与[启用附录的打印样稿](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46761002574/artifacts/15546318750) 5 页均逐页渲染目视，检查标题、公式、编号、承诺/编号页及附录，无明显裁切或重叠。两份 PDF SHA-256 分别为 `1b42a8f6d5d3ec6017d6a6a368698f10f49e4ab4920bbaa5002a57c64efc82d1`、`6cdf0f99c4094a71dec2bf1b154fa800e418824256eb8f252d1af8becdbb72ca`。均为合成模板样稿，不是用户实际论文终审。

发布门：旧 pin、正式单问/恢复、新项目共享模板及 PDF 页覆盖已有当前自动化回归；真实客户端的单问、恢复、新项目和用户实际论文全页终审证据仍缺。不得用 #348 早期客户端记录或本批 CI 代替。#386 单独属于兼容性修复（patch）；累计改动须另判版本等级：`core/compile_profiles.yaml` 由三个 profile 收敛为 cumcm，`render_paper.py` 在当前树不再接受旧 mcm_icm/diangong profile 及其别名，属于跨版本 CLI 行为差异。旧固定提交仍提供原入口。不能仅因 #386 属于 patch 就把整体视为兼容 patch。若继续 11.x，先确定并验证旧调用兼容路径；若接受不兼容变更，另按治理评估版本，不在本批实施。

迁移：旧项目保持各自 pin、源码、框架、审批、工作簿及交付证据；原 MCM/电工杯论文继续在旧固定提交编译。新候选项目统一 CUMCM HSK，不自动转换旧文档。主动升级前复制完整项目与原 checkout，核对受影响身份和 gate；失败恢复整套快照。当前发布仍为 v11.4.0，默认新项目 pin 仍为 `514acfda7edd1b1f27ee749406a4b0d3fd418446`。本批仅记录复核，不更新版本、tag、release 或 pin。

第6批：工程证据归档与复核已推进；合并后 CI、真实客户端实证及版本兼容决策未全部完成，发布暂缓。

## 附录：46 个 Python 下游文件的迁移分工

七个起点不计入 46。按静态顶层 import/from 的最短反向路径，四层分别为 11、26、4、5 个，其中 39 个文件匹配 `test_*.py`。动态加载（如 span 迁移测试按路径装入测量器）、子进程、生成器与工作流不在此计数中。下面是本次依赖迁移的初判。删除权限要靠后续逐断言核验和实际测试取得。“保留”表示现行业务或证据职责继续存在，可为解除依赖改 import。“拆分”需要区分现行与历史用途。“候选归档”必须先完成兼容替代与固定重放。

### 第 1 层 · 11 个文件

| 文件（均在 `tests/`） | 处置 | 拆改时核对 |
|---|---|---|
| [claim_schema_reference.py](https://github.com/Vexushi1/mathmodel-skill/blob/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/claim_schema_reference.py) | 固定重放（已验收） | 当前 Schema 约束由三份 Schema 测试及 claim/A2/integration 的现行方法保护；前代摘要在固定提交重放。 |
| [module06_sources.py](../../tests/module06_sources.py) | 拆分 | 当前 review_text 与历史重建共用顶层导入，抽出当前三叶读取，重建移历史层。 |
| [reading_plan_evidence.py](https://github.com/Vexushi1/mathmodel-skill/blob/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/reading_plan_evidence.py) | 固定重放（已验收） | 当前 19 场景使用 reading_plan_observer/current_reading_behavior；旧 carrier、按案许可及逆投影从固定提交取回。 |
| [test_module06_preservation.py](../../tests/test_module06_preservation.py) | 拆分 | 保留当前入口/两叶职责唯一、缺章/重复拒绝。前代十一章逐字复原移历史。 |
| [test_r3_source_projection.py](https://github.com/Vexushi1/mathmodel-skill/blob/514acfda7edd1b1f27ee749406a4b0d3fd418446/tests/test_r3_source_projection.py) | 已退出默认回归（#368） | 当前完整范围由当前 reader 测试保护；旧逐字投影从固定提交重放。 |
| [test_v10280_source_span_migration.py](../../tests/test_v10280_source_span_migration.py) | 拆分 | 保留当前语义锚、整段覆盖、来源/选择器错配负例，重写为直接针对当前 reader。冻结前代 JSON 和范围复原移历史。 |
| [test_v830_editable_mechanism_diagram.py](../../tests/test_v830_editable_mechanism_diagram.py) | 拆分 | 保留真实 XML、验证器、布局、人工预览及路由。拆出共用 base_spec/GENERATOR。旧 authority blob 与逆变换移历史。 |
| [test_v840_author_reasoning_writing.py](../../tests/test_v840_author_reasoning_writing.py) | 拆分 | 保留四种数学事实、执行阶段和模板条件触发。五章历史 SHA / 适配器复原移历史。 |
| [test_v900_phase_g_competition_runtime.py](../../tests/test_v900_phase_g_competition_runtime.py) | 保留 | 全部赛事从相同主稿起步；检查赛事事实、语言、读取覆盖以及缺失必要输入的处理。 |
| [test_v900_phase_i_writer_retirement_readiness.py](../../tests/test_v900_phase_i_writer_retirement_readiness.py) | 拆分（已验收） | 保留 AST writer、structured identity 和当前 Schema/reader 三个方法；原六个方法固定重放，inventory 留给 release carrier。 |
| [v10270_runtime_measurement.py](../../tests/v10270_runtime_measurement.py) | 拆分（已验收） | 保留观察/比较 provenance、取当前候选实测及真实行为。旧 G1A 源位移字节兼容层移历史。 |

### 第 2 层 · 26 个文件

| 文件（均在 `tests/`） | 处置 | 拆改时核对 |
|---|---|---|
| [g3a_plan_view_evidence.py](../../tests/g3a_plan_view_evidence.py) | 拆分 | G3-A明确是维护性 presentation 实验。只读证据可按需保留。先保留 source/gate 行不丢的当前测试。 |
| [test_b2b3_caption_schema.py](../../tests/test_b2b3_caption_schema.py) | 拆分 | 保留可选精度字段与范围、现行 gate 配对。predecessor schema 投影移历史。 |
| [test_claim_contract.py](../../tests/test_claim_contract.py) | 拆分（已验收） | 现行 5 个方法；保留 decimal 词法/显式只读 gate 及非默认激活。旧 schema/carrier 守卫移历史。 |
| [test_conformance_a2_contract.py](../../tests/test_conformance_a2_contract.py) | 拆分（已验收） | 现行 4 个方法；保留当前凭证、未知绑定/布尔修订以及执行权限边界。旧 A1/A2 carrier 与整份 schema 摘要移历史。 |
| [test_conformance_integration.py](../../tests/test_conformance_integration.py) | 拆分（已验收） | 现行 7 个方法；保留政策运行期间变动阻断、MATLAB/模型与代码证据、只读审查。前代整个 schema/hash 及 carrier 移历史。 |
| [test_content_packs.py](../../tests/test_content_packs.py) | 保留 | 实测 pack 职责、可选比较、图表与论文证据。 |
| [test_p3b_writing_roles.py](../../tests/test_p3b_writing_roles.py) | 拆分 | 保留条件阅读、评审/清理职责、全页审阅。前代文档冻结/快照大小与业务断言分开。 |
| [test_reading_plan_evidence.py](https://github.com/Vexushi1/mathmodel-skill/blob/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/test_reading_plan_evidence.py) | 固定重放（已验收） | 81 个原方法完整重放；当前元数据、资格、门禁、产物与写作镜像由现行方法保护，旧 .pair() 调用已移出。 |
| [test_review_receipt_schema.py](../../tests/test_review_receipt_schema.py) | 拆分 | 保留回执可选但封闭/部分/未知/自引用拒绝。首个方法还含历史投影，按断言拆。 |
| [test_runtime_consistency_repairs.py](../../tests/test_runtime_consistency_repairs.py) | 拆分 | 保留实际用户请求的意图、停点、图片与资格。前代版本组合/逆投影切分。 |
| [test_solver_backend_legacy_evidence.py](https://github.com/Vexushi1/mathmodel-skill/blob/813938026bbfb0ea86ca1354b35aa015fcd9475f/tests/test_solver_backend_legacy_evidence.py) | 固定重放（已验收） | 两项均检验旧 P2 例外；现行读取以真实计划检测重复、顺序、哈希和来源差异，backend 身份、阶段角色仍由 integration／runtime_boundaries／downstream_identity 保护。 |
| [test_v10270_runtime_measurement.py](../../tests/test_v10270_runtime_measurement.py) | 拆分（已验收） | 保留驱动/案例身份不同不可比较和暂停变化可见。旧 frozen baseline 与获准位移改归历史。 |
| [test_v716_paper_writing_spec.py](../../tests/test_v716_paper_writing_spec.py) | 保留 | 模型/求解/验证分工，保留正文数学结论依据。 |
| [test_v718_model_solution_writing_style.py](../../tests/test_v718_model_solution_writing_style.py) | 保留 | 正文和求解层级、有限适配与结构。 |
| [test_v750_writing_reasoning_architecture.py](../../tests/test_v750_writing_reasoning_architecture.py) | 保留 | 公式/推导/指标边界与能力。 |
| [test_v770_paper_semantic_governance.py](../../tests/test_v770_paper_semantic_governance.py) | 保留 | 数值显示默认两位及必要精度覆盖、术语、stale。 |
| [test_v781_algorithm_closure.py](../../tests/test_v781_algorithm_closure.py) | 保留 | 算法有真实 current Trace、正文/代码/结果关联、证明预算。 |
| [test_v801_chapter_capability_preservation.py](../../tests/test_v801_chapter_capability_preservation.py) | 拆分 | 保留当前逐章职责、真正触发条件。另有与v7.2或 legacy audit matrix 关联的审计条目，单独核实。 |
| [test_v810_cross_file_chapter_handoff.py](../../tests/test_v810_cross_file_chapter_handoff.py) | 保留 | 真实相邻与条件槽、旧框架直接兼容、取消虚假依赖。 |
| [test_v820_final_review_compliance.py](../../tests/test_v820_final_review_compliance.py) | 保留 | 全页并集/未查看页、PDF 实体绑定、合规证据状态。 |
| [test_v831_author_reasoning_voice.py](../../tests/test_v831_author_reasoning_voice.py) | 保留 | 声称强度由证据限制，普通第一人称不豁免。 |
| [test_v850_author_reasoning_speech_acts.py](../../tests/test_v850_author_reasoning_speech_acts.py) | 保留 | 话语动作、结果及留出数学试例。 |
| [test_v860_model_construction_solution_rationale.py](../../tests/test_v860_model_construction_solution_rationale.py) | 保留 | 求解器前提、事件间隙、括区及构模依据。 |
| [test_v870_question_writing_capability_preflight.py](../../tests/test_v870_question_writing_capability_preflight.py) | 保留 | 每问条件能力、项目状态、stale 命题与伪代码。 |
| [test_v931_writing_readability_w4_acceptance.py](../../tests/test_v931_writing_readability_w4_acceptance.py) | 拆分 | 保留实测标题层级、数字/术语漂移、多个输出格式。历史 T01–T18 人工/维护记录判定单独核实。 |
| [test_w3_proposition_body_limit.py](../../tests/test_w3_proposition_body_limit.py) | 拆分 | 保留当前正文上限4、旧编号可读、strict/lenient一致。W3 schema逆变换另移。 |

### 第 3 层 · 4 个文件

| 文件（均在 `tests/`） | 处置 | 拆改时核对 |
|---|---|---|
| [test_g3a_plan_view_evidence.py](../../tests/test_g3a_plan_view_evidence.py) | 拆分 | 绑定 G3-A 原型。保留当前输出若启用须保 source/gate/不可执行的行为，原型回放与历史 corpus 身份可独立。 |
| [test_solver_backend_downstream_identity.py](../../tests/test_solver_backend_downstream_identity.py) | 保留 | 当前数据变化、只读旧数据与受影响后端结果身份。 |
| [test_v11_figure_routing.py](../../tests/test_v11_figure_routing.py) | 保留 | 共享原文读取下各图证据及 gate 各自独立。 |
| [v11_evidence_observations.py](../../tests/v11_evidence_observations.py) | 保留 | 对实际 holdout、XLSX/claim、PDF 终审和章节的合成业务观察。 |

### 第 4 层 · 5 个文件

| 文件（均在 `tests/`） | 处置 | 拆改时核对 |
|---|---|---|
| [test_audit_closure_regressions.py](../../tests/test_audit_closure_regressions.py) | 保留 | 审批 revision 类型、数据变动、只读旧 resolver、当前解题门槛。 |
| [test_auxiliary_input_protocol.py](../../tests/test_auxiliary_input_protocol.py) | 保留 | 运行回执与数据输入变动、阶段传播，不重置未受影响模型批准。 |
| [test_conformance_execution.py](../../tests/test_conformance_execution.py) | 保留 | 交付/执行/验收、映射变更与读集绑定，防止错误认可当前结果。 |
| [test_python_execution_reference_closure.py](../../tests/test_python_execution_reference_closure.py) | 保留 | 当前已声明源码、依赖与执行回执绑定的拒绝/允许测试。 |
| [v11_business_baseline.py](../../tests/v11_business_baseline.py) | 拆分 | 保留14个实测业务场景及 control/target。observed_v10_35_3 记录是注释性对照，现行 CI 未选择 --require-target。 |

附录的基线复核结论为 19 个保留、24 个拆分、3 个可在替代验收后归档，已实施状态见第 4 节。这里的数量描述测试依赖的处置建议，不能外推为仓库已经减少的文件数或未来允许减少的测试数。
