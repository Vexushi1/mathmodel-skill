# 数学建模 Skill 上下文精简与历史测试清理计划

**审查基线**　2026-12-01，从 `main` 读取 v11.4.0，提交 `514acfda7edd1b1f27ee749406a4b0d3fd418446`。本文供维护者评审。分支交付一份计划，实施另走单主题 PR。实施时重新取得主线、适用合同和开放 PR 差异。下文固定提交的行号及实验均以本基线为准。

**建议决策**　分三处动手。先纠正文件索引对测试和维护记录的分类，再解除现行测试对历史逆向重建代码的依赖。真正减少建模开场字节，靠精简已经进入正式分卷的维护说明和重复规范。对形式相似、适用条件不同的条款继续分开保留。没有等价替代和独立反例的条款留在原位。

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

## 2. 直接影响建模上下文的删改清单

| 候选与位置 | 拟执行的最小修改 | 保留内容与否决条件 |
|---|---|---|
| **先试两条纯维护指针**。Python `templates/code/starter/README.md` 第 54 行、MATLAB `templates/code/matlab/README.md` 第 42 行末尾各有相同的“合成用例见 …” | 删除两处指向 `tests/audit_auxiliary_smoke.py` 的句尾。保留真实用例与维护者的检索路径。它仍由现有测试直接导入。两份 README 中的其余正文在此试点不动 | 不能把同一行的回执语义一并删掉。独立复查 1.0/1.1/1.2、主辅来源、真实输入、摘要和旧读器拒收行为 |
| **混有维护命令的三处文字**。MATLAB README 第 38、50 行，Python starter README 第 62 行 | 把仅面向仓库维护者的合成案例路径、如何派发 CI 等信息留给对应维护入口。按句迁移 | 明文保留项目统一后端、支持的历史读取、新项目混用后端的拒绝、真实运行与批准的区别、旧工具对不支持比较扩展的处理。五条含测试路径的正文行共 2,650 B，绝不按整行删除或全数计作收益 |
| **四个任务包的比较说明**。mechanism 第 99 行、optimization 第 120 行、prediction 和 statistics_ml 各第 30 行 | 四处各有逐字相同的 222 B 段落。每个包保留“主结果核对后、需要比较时”的触发句，指向 `modules/03_result_analysis.md` 的“按需多模型检验与同模型多算法检验”。共同要求由该节维护 | 单独从任一包进入也须取得完整规则。保持同后端、合法数据、共同评价、独立证据、多模型与同模型多算法的判别。如果某个入口只给标题或必须多读大段无关内容，保留该入口的局部说明 |
| **双语言 README 的辅助输入说明**。上述两行各有逐字相同的 746 B 段落（行尾换行除外，含此前提到的维护指针） | 优先只做句尾试点。第二步再判断能否让公共规范归属 `core/user_execution_contract.yaml` 的 `code_delivery.auxiliary_inputs`，模板只留语言所需提示、触发和明确入口 | 两边都要能取得完整字段、版本和失败规则。分别走“只打开 Python 模板”和“只打开 MATLAB 模板”验证。复制到项目后的可用性也要查。与前两项有范围交叠，不能叠加毛收益 |
| **主求解与独立深化的 A2 条款**。`modules/03_solve_validate.md` 第 159 行、`03_result_analysis.md` 第 157 行共享 306 B 文句 | 列为后备。仅在两种独立阶段都能按触发读取 `core/model_code_conformance_contract.yaml` 的对应范围时收拢 | 默认路径继续保持 A2 自愿启用。代码一致性、明确人工批准、实际运行和结果验收各自成立。否则保留两处 |
| **大体量但有唯一职责的正文**。写作推理合同、论文写作协议、状态 Schema、模型设计、绘图规范、条件模板与包 | 维持其当期登记。想精简单独给出原句、承接处、差异与反例。本轮没有给整文件列删除额度 | 必须保留完整规范、例外、条件、父级段落和脱离特定模板时的回退。按字数、版本前缀或关键词删整卷不予通过 |

**试点实测。** 在固定源码的临时读取视图中，只拿掉上述两处各 51 B 的相同句尾，用仓库的无写入构建函数重新分卷。得到 149 源、126 卷、229 段，路径／角色／别名相同，只有这两个源的内容身份变化。正文从 **1,355,424 → 1,355,322 B**，减少 **102 B**。含包装的卷总量从 **1,383,436 → 1,383,335 B**，减少 **101 B**。封装偏移也占字节，因此两个量可以不同。实验只验证体量与来源结构。待实施的候选仍须通过实际调用和发布回归。其余候选的净收益待测。

[Python 模板说明](../../templates/code/starter/README.md) · [MATLAB 模板说明](../../templates/code/matlab/README.md) · [运行业务合同](../../core/user_execution_contract.yaml) · [比较类型与证据](../../modules/03_result_analysis.md) · [A2 合同](../../core/model_code_conformance_contract.yaml)

## 3. 导航误导与历史维护负担

### 3.1 修正人工查阅的默认入口

`scripts/generate_indexes.py:135–152` 对大多数非 `docs/` 路径返回 `active_runtime_reference`。生成索引又将该组表述为默认活动导航。结果是维护者或助手手动查看导航时容易打开 368 个测试文件条目，甚至跟入版本逆向重建代码。选择器和正式语料采用另一套显式登记，已排除这些路径。另有两份兼容文档出现在迁移分区，却含正式读取的全文或选段。

拟改生成器的展示分类。将 `tests/` 与 `.github/` 分入测试／仓库维护区，仍可检索。保留兼容文档所在分区，同时在分区说明或条目旁标明正式委托的全文／选段及其登记来源。保持原有文件索引覆盖、模板索引例外、MANIFEST 完整性和镜像。验收时比较两份索引的分类、条目并集和规范语料身份。导航改动若使建模端加载索引或维护目录，应回退。既有 `test_v931_repository_hygiene_index.py` 锁定部分分区，须同步更新对应展示断言和更强的覆盖断言，不手工改生成清单。

[索引分类实现](../../scripts/generate_indexes.py) · [现有索引](../../SKILL_FILE_INDEX.md) · [索引分区测试](../../tests/test_v931_repository_hygiene_index.py)

### 3.2 逐类处置七个历史重建模块与 22 份区间夹具

七个起点位于 `tests/`：`writing_slimming_reference.py`、`w2_numeric_display_reference.py`、`w3_proposition_reference.py`、`v1120_release_reference.py`、`r1_continuity_reference.py`、`r2_answer_reference.py`、`r3_concision_reference.py`。七个模块登记的身份／重写路径去重后共 90 个，其中 86 个也是现行正式规范源。**待退出日常依赖的是这七个模块对旧版本的字节逆变换。它们提到的 86 个现行规范源继续受保护。**

`tests/fixtures/*source_spans*.json` 在该固定提交有 22 份，包括 13 份 v10 文件和 9 份从 v11 候选开始的文件。这些夹具并非同时失去作用。v11.4 R3 仍为当前 CI 的直接输入，其他版本在历史及兼容断言中被读取。仅在现行保护已迁移、历史运行可用固定提交独立复算后，才从日常入口移出。另保留 `tests/fixtures/r2_answer_delivery/`，它给真实 Python／原生 MATLAB 答案交付提供样本。名字中的 R2 与历史反推文件相似，用途完全不同。

| 文件／调用 | 当期应保留 | 归档或改接方式 |
|---|---|---|
| `tests/module06_sources.py` | 17 个直接测试调用方中 14 个只用 `review_text()`，当前评审源由入口及两份叶文档组成。1 个仅取历史函数，2 个混用 | 抽出只读当前文本的小夹具，先改 14 处 import。不要为多个旧版本继续给同一辅助函数增加条件 |
| `tests/reading_plan_evidence.py`、`test_reading_plan_evidence.py` | 将 19 个场景中仍由现行规则要求的动作、资源、范围、暂停点等接入正常入口。81 个测试方法按断言核去向。外部测试还会借用其场景构造 | `compare` 串接多代批准映射，部分逆向函数以驱动所在目录读取文件。历史重放必须绑定被测 checkout，分隔当期测试夹具与历史比较 |
| `tests/test_runtime_consistency_repairs.py` | 30 项中 12 项动作／路由、3 项当前读取、5 项图表行为留在默认回归 | 前 10 项是历史投影。拆类后移走不必要的顶层 import。混合测试仍要逐断言核对 |
| `tests/test_v10280_source_span_migration.py`、`v10270_runtime_measurement.py` | 36 项迁移测试中，第 406–429 行的“整节读全”有现行业务价值。以真实选择器校验目标键、父条件、相邻节与实际字节 | 旧 2055→2059 行及跨版本摘要留在冻结重放。固定版本内部的哈希核对继续保留 |
| `test_optimization_baseline.py`、G1B 观察驱动 | 无批准禁求解、已有有效批准后等待用户运行、恢复只读、显式意图优先、渐进写作必须能独立失败 | G1B 结尾将缺少正向动作记为诊断，对安全冲突才返回非零。把真正必需的动作交给现行测试，并保留合法延迟与等待 |
| 主张证据、图、CUMCM、数学写作 | 验收期间读取策略变化时阻断。图生成、碰撞、预览批准、替换产物后失效。守恒、整数可行、留出误差与反解容差的小例。跨竞赛回退和必要配置错误 | 按断言拆旧摘要和版本投影。图套件共 39 项且向其他套件提供生成器和样本。不要整文件退役。正文 0–4 条命题与旧编号可读都应继续测试 |

**可复现的误拦。** 状态 Schema 末尾只加一行注释，YAML 语义相同，旧检查先因摘要变化报错。即使临时更新摘要仍因 2059 行限制失败。在 `core/output_contract.yaml` 的 `per_question` 前加空行，生产选择器仍为 `exact`，选中原文逐字节相同，区间从 [470,516] 移到 [471,517]，R3 逆变换却拒绝。现行测试要接受新提交里合法移动的原文，同时能拒绝同一提交中的伪造、截断或缺段。

[历史来源范围检查](../../tests/v10270_runtime_measurement.py) · [场景比较器](../../tests/reading_plan_evidence.py) · [整节读取测试](../../tests/test_v10280_source_span_migration.py#L406-L429) · [现行答案交付](../../tests/test_solver_backend_end_to_end.py)

### 3.3 CI 与冻结重放

1. `.github/workflows/ci.yml` 同时涉及明确列模块的 targeted 模式和双 Windows 版本的正式分片。专项模式也先发现全体测试，再筛选模块。只删命令行中的模块名可能留下收集阶段的导入错误。
2. `optimization-baseline.yml` 的 P1 以两个固定版本对比。P2、G1A 会把旧版与当期候选比较。后续还有 G1B 和实验探针。区分每一步是在验证当期行为、复现历史还是提供诊断。当前必需测试独立出结果，历史回放在维护者显式调度时仍能严格失败。保留单独开启的真实 MATLAB 渲染预览、产物和无写入检查。
3. `refresh-generated.yml` 能在生成内容有变且为 full 模式时调度 Optimization。必须同时检查 bot、PR 事件、路径过滤和手动触发。同步维护 `test_ci_platform_policy.py`、`test_generated_workflow_hardening.py`、`test_p6b_matlab_preview_contract.py` 的有效保护。按治理调整适用的 Optimization 验收，保留同一最终提交上的正式 check 名称及验证责任。
4. 冻结重放应有完整 Git 对象与独立干净工作树。#366 候选重放的比较端为 P1 左端 `8a92a792`、P1 右端兼 P2 左端 `0eecaf92`、G1A 左端 `5b7828ec`、候选 `81393802`。当前合并提交另为 `514acfda`。保存完整 SHA、tree、实际 checkout、驱动／案例／声明身份、环境、原始输出与复算命令。单靠 ZIP 或报告内的版本标签不足以运行依赖 Git blob 的检查。对历史计时记录 runner 及差异，不要求跨环境复出同一毫秒值。
5. #366 的 `optimization-source-inputs` 与 `optimization-p2-evidence` 于本次复核时均未过期。GitHub 所列到期时间分别为北京时间 **2026-12-02 19:22:07**、**2027-02-23 19:22:01**。启动实施时先核实是否已真正取得所需旧报告及其摘要。过期则记录可重建和不可恢复的部分。本文没有归档这些产物，也不以一个链接代替留存证据。

[主 CI](../workflows/ci.yml) · [Optimization](../workflows/optimization-baseline.yml) · [生成后调度](../workflows/refresh-generated.yml) · [CI 收集与汇总](../../scripts/ci_unittest.py) · [已发布候选的运行](https://github.com/Vexushi1/mathmodel-skill/actions/runs/45603758892)

## 4. 实施顺序、依赖与回滚

| 批次 | 单一交付与实施动作 | 通过条件与回退点 |
|---|---|---|
| A　冻结参照 | 用固定提交记录正式及阶段字节、实际输入和旧输出。为将退出默认回归的每条旧断言列出旧 ID、所保护事实、承接测试或历史重放、独立反例。优先使用现有 PR 描述／报告存放实施证据 | 没有解释清楚的旧断言继续运行。核实 #366 易过期证据。计划文档提交本身不构成“证据已归档” |
| B　纠正导航 | 改索引分类生成器及其测试。保留正式委托、索引全集和分发校验。此批可和当前位置的字节研究独立开展 | 372 个当期维护条目按基线可追溯，默认导航去除误标。正式分卷成员与原文不受导航展示改变。失败仅撤导航批次 |
| C　拆夹具并建立当期保护 | 从 14 个纯当前消费者开始，再拆图夹具与合成项目构造。把行为检查放回已有读取、模型批准、证据、图和写作套件。新旧测试在同一候选上并列观察 | 现行夹具可独立导入。应通过样例通过，真实破坏反例失败。未迁完的旧检查继续生效。出现缺项，先恢复该组导入和原保护 |
| D　切换 CI 与历史重放 | 先在冻结版本实跑旧流程。再切换 CI 四种触发路径和元测试，检查 head 与失败传播。清理期同时核对旧→新测试身份，不单看总数 | Windows Python 3.10/3.14 各四片独立运行、同一最终 head，零漏项、零重复。静态、生成、MATLAB 原生、LaTeX 正式检查按治理通过。旧回放缺输入或某保护失效则回退调度 |
| E　实际精简入卷文字 | 先交付第 2 节的两句试点，然后按“题型包比较说明”“语言模板公共协议”各自单主题处理。先验证新增指针能由原入口取得正文，再删重复句。维护命令仍有需要时记在已排除的维护文档中 | 对比同一输入、同一阶段的总取文字节与工具往返。对缩短入口却使必需规则消失、或局部读取显著扩大且无能力理由的改动，回退该处原文。每批提交按实际效果确定版本等级 |
| F　逐组移出历史文件 | 默认导入、动态文件装入、CI 文本路径、生成索引与文档均已核清后再退役旧文件。保有能复算的固定 Git 历史。不在现行代码里留下到归档目录的反向依赖 | 对已归档七个模块的现行默认依赖为 0。仍需履行的断言全部有归属。最终 head 和合并后的 main 按治理验收。单组出错恢复该组文件与调用 |

**独立修复项。** 实测二参数 `validate_chunk_coverage` 在可取得固定 Git 原文时收到坏块 [1,3]（只送第 1、3 行）与好块 [5,5]，会返回 `complete=false`、`missing_ranges=[]`。传入独立原文则返回 `missing_ranges=[[1,3]]`。现行 `read_stage.py` 采用后一入口。单独的小修应排除坏块、保留健康块、核验未知 pin/无独立字节兼容和等长替换。本项处理实际接口缺陷，可独立排期。索引纠错和夹具拆分无需等待它。若有批次改变分块读取，先补好反例再实施。

[二参数及显式原文处理](../../scripts/reading_plan.py#L178-L257) · [实际阶段读取入口](../../scripts/read_stage.py#L297-L332) · [现有截断测试](../../tests/test_reading_plan.py#L440-L451)

## 5. 「整体能力不变」如何验收

前后使用同一题目、同一项目状态、同一来源和同一观察口径。候选的规范摘要随此次合法变动更新。对同一提交的读取和对同一项目证据的审批绑定继续严格。检查独立期望与真实产物，不允许单用被测函数生成期望结果。新加试验仅补现有断言的缺口。下表用于仓库维护，普通建模用户不承担额外的本地 checker 或重复审批。

| 能力 | 正常样例必须做到 | 负例必须阻断、补读或回退 |
|---|---|---|
| 正式单问、恢复与选读 | 显式 `v11_full_read` 的新项目／正式单问取得全卷后审题。跨会话恢复全卷及完整当前框架。局部复核 Q1 取必要 Q2 上游，完整终审覆盖全题 | 缺卷、缺父级、错提交、等长替换、混合来源不能报完整。缺锚点按合同回退整份现有文件，缺来源报错。正文读取不能授予业务门通过 |
| 审题、批准、用户运行 | 逐项 Qn-REQ 关联定义、返回值、工作簿位置与论文。双审后明确批准。纯措辞沿用有效批准。项目唯一后端。用户运行 full-fidelity | 漏必答量、模型语义改变仍沿用批准、无批准就交主求解、缺必要上游或状态失效被忽略，均应暴露 |
| 双后端、实算与结果交接 | Python 与原生 MATLAB 的真实微例覆盖返回值及工作表、并列峰值、精度与停止事件。辅助文件及回执绑定真实来源 | 缺结果位置、错对象／单位、漏并列或停止证据。主文件相符但辅助文件变动。把旧读器不支持的 1.2 隐式改成 1.1，须检出 |
| 深化检验 | 由必要性决定是否开展。要求时保留敏感性／稳健性、多模型、同模型多算法、共同评价与适用证据 | 只更换随机种子冒充不同算法、用敏感性替代已登记的必做比较，或验收期间证据漂移，均应失败 |
| 绘图、写作与终审 | 样式局改维持数据。改平滑触发扩大。可编辑机理图保持结构、真实预览与人工批准。模板先行逐问写作，Word／LaTeX 均遵守正文命题上限。最终 PDF 有与当版页面绑定的全页检查 | 图被替换后沿用旧批准、第 5 条命题靠旧理由放行、只查编译日志或旧 PDF 就声称新 PDF 已逐页检查，均不能通过 |
| 旧项目、CI 与回滚 | 旧项目按原有 pin、启动和读取合同继续。历史身份用于读证，当前项目按当前批准和结果接续。真实入口与分片汇总保留 | 普通启动强制校验、写回旧项目、历史哈希自行授予新批准、错 head／缺分片／漏 ID、手改 MANIFEST 或用旧成功记录顶替当前运行均须拒绝 |

**完工口径。** 正式正文与分卷实际净减、每项删掉的现行条款有可达替代或确属维护说明。同一组局部场景同时报告 Skill 与项目的初始及必要追加读取。核心行为反例均独立失败。旧回放可复算，当前回归不依赖历史逐版重建。按同环境比较 CI 墙钟及分片总 runner 时间。若只有仓库／导航变小，就只报告这项收益。对会话 token、实际完成率与人类输出质量，保留“未测”，需要该种结论时另用同题真实客户端对照。

[能力参考用例：正式读取](../../tests/test_formal_reading.py) · [项目与小问集成](../../tests/test_question_runtime_integration.py) · [后端与实际结果](../../tests/test_solver_backend_end_to_end.py) · [多模型与多算法](../../tests/test_analysis_comparison.py) · [命题兼容](../../tests/test_w3_proposition_body_limit.py) · [提交门](../../tests/test_c2_submission_gate_integration.py)

## 6. 实施边界、并行分支与复算口径

- #349、#350 已关闭，末提交均经 #351 纳入主线。保留其中固定来源的读取完整性功能。#339–#347 当前仍显示 open，但这九个 head 均是本基线的祖先。#355 与主线分叉，涉及把其计划归入登记表的维护排除项。#348 有独立客户端试验。实施前逐个比对真正重叠的行与来源。本计划不处理其他 PR 生命周期。
- 每个实施 PR 列出源改动、适用的治理变更、回滚点、当前与历史测试去向以及最终 head 的 GitHub 结果。受管的清单、分卷、仓库哈希由远端生成。正式保护的名称或责任若需调整，须同步处理仓库治理和平台实际设置。此计划不改变启动合同和项目配置。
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

## 附录：46 个 Python 下游文件的迁移分工

七个起点不计入 46。按静态顶层 import/from 的最短反向路径，四层分别为 11、26、4、5 个，其中 39 个文件匹配 `test_*.py`。动态加载（如 span 迁移测试按路径装入测量器）、子进程、生成器与工作流不在此计数中。下面是本次依赖迁移的初判。删除权限要靠后续逐断言核验和实际测试取得。“保留”表示现行业务或证据职责继续存在，可为解除依赖改 import。“拆分”需要区分现行与历史用途。“候选归档”必须先完成兼容替代与固定重放。

### 第 1 层 · 11 个文件

| 文件（均在 `tests/`） | 处置 | 拆改时核对 |
|---|---|---|
| [claim_schema_reference.py](../../tests/claim_schema_reference.py) | 候选归档 | 只在测试环境逆推前代 schema 并比对固定摘要。先以真实旧记录、非法输入复核兼容约束及六个直接消费者。 |
| [module06_sources.py](../../tests/module06_sources.py) | 拆分 | 当前 review_text 与历史重建共用顶层导入，抽出当前三叶读取，重建移历史层。 |
| [reading_plan_evidence.py](../../tests/reading_plan_evidence.py) | 拆分 | 抽离候选当前解析、只读实例及异常判定。旧版 carrier/按案许可及逆投影固定回放。 |
| [test_module06_preservation.py](../../tests/test_module06_preservation.py) | 拆分 | 保留当前入口/两叶职责唯一、缺章/重复拒绝。前代十一章逐字复原移历史。 |
| [test_r3_source_projection.py](../../tests/test_r3_source_projection.py) | 候选归档 | 专测冻结源图与当前→R2字节逆变换。先把当前完整范围的检查迁入当前 reader，再归档这个版本专属套件。 |
| [test_v10280_source_span_migration.py](../../tests/test_v10280_source_span_migration.py) | 拆分 | 保留当前语义锚、整段覆盖、来源/选择器错配负例，重写为直接针对当前 reader。冻结前代 JSON 和范围复原移历史。 |
| [test_v830_editable_mechanism_diagram.py](../../tests/test_v830_editable_mechanism_diagram.py) | 拆分 | 保留真实 XML、验证器、布局、人工预览及路由。拆出共用 base_spec/GENERATOR。旧 authority blob 与逆变换移历史。 |
| [test_v840_author_reasoning_writing.py](../../tests/test_v840_author_reasoning_writing.py) | 拆分 | 保留四种数学事实、执行阶段和模板条件触发。五章历史 SHA / 适配器复原移历史。 |
| [test_v900_phase_g_competition_runtime.py](../../tests/test_v900_phase_g_competition_runtime.py) | 拆分 | 保留 CUMCM/其他/未知与缺 manifest、缺配置判断。切分含当前断言与老 golden 的单条测试。 |
| [test_v900_phase_i_writer_retirement_readiness.py](../../tests/test_v900_phase_i_writer_retirement_readiness.py) | 拆分 | 保留现行 writer/只读 reader 边界。旧 checkpoint/inventory 的文件身份移历史。 |
| [v10270_runtime_measurement.py](../../tests/v10270_runtime_measurement.py) | 拆分 | 保留观察/比较 provenance、取当前候选实测及真实行为。旧 G1A 源位移字节兼容层移历史。 |

### 第 2 层 · 26 个文件

| 文件（均在 `tests/`） | 处置 | 拆改时核对 |
|---|---|---|
| [g3a_plan_view_evidence.py](../../tests/g3a_plan_view_evidence.py) | 拆分 | G3-A明确是维护性 presentation 实验。只读证据可按需保留。先保留 source/gate 行不丢的当前测试。 |
| [test_b2b3_caption_schema.py](../../tests/test_b2b3_caption_schema.py) | 拆分 | 保留可选精度字段与范围、现行 gate 配对。predecessor schema 投影移历史。 |
| [test_claim_contract.py](../../tests/test_claim_contract.py) | 拆分 | 保留 decimal 词法/显式只读 gate 及非默认激活。旧 schema/carrier 守卫移历史。 |
| [test_conformance_a2_contract.py](../../tests/test_conformance_a2_contract.py) | 拆分 | 保留当前凭证、未知绑定/布尔修订以及执行权限边界。旧 A1/A2 carrier 与整份 schema 摘要移历史。 |
| [test_conformance_integration.py](../../tests/test_conformance_integration.py) | 拆分 | 保留政策运行期间变动阻断、MATLAB/模型与代码证据、只读审查。前代整个 schema/hash 及 carrier 移历史。 |
| [test_content_packs.py](../../tests/test_content_packs.py) | 保留 | 实测 pack 职责、可选比较、图表与论文证据。 |
| [test_p3b_writing_roles.py](../../tests/test_p3b_writing_roles.py) | 拆分 | 保留条件阅读、评审/清理职责、全页审阅。前代文档冻结/快照大小与业务断言分开。 |
| [test_reading_plan_evidence.py](../../tests/test_reading_plan_evidence.py) | 拆分 | 历史投影专测可归档。将不得豁免的 gate/资格、额外产物与新增 opt-in 范围改为当前输出断言，另有测试复用其 .pair()。 |
| [test_review_receipt_schema.py](../../tests/test_review_receipt_schema.py) | 拆分 | 保留回执可选但封闭/部分/未知/自引用拒绝。首个方法还含历史投影，按断言拆。 |
| [test_runtime_consistency_repairs.py](../../tests/test_runtime_consistency_repairs.py) | 拆分 | 保留实际用户请求的意图、停点、图片与资格。前代版本组合/逆投影切分。 |
| [test_solver_backend_legacy_evidence.py](../../tests/test_solver_backend_legacy_evidence.py) | 候选归档 | 两项都检验 P2 旧 evidence 投影插入条件，而非生产 backend CLI。先保留独立当前 solver 身份与角色否定对照。 |
| [test_v10270_runtime_measurement.py](../../tests/test_v10270_runtime_measurement.py) | 拆分 | 保留驱动/案例身份不同不可比较和暂停变化可见。旧 frozen baseline 与获准位移改归历史。 |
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

附录的复核结论为 19 个保留、24 个拆分、3 个可在替代验收后归档。这里的数量描述测试依赖的处置建议，不能外推为仓库已经减少的文件数或未来允许减少的测试数。
