# HSK 数学建模 Skill 精简实施计划

> 修订日期：2026-12-04  
> 实施基线：**v11.5.0**，`ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6`  
> 维护记录：本文件随各批 PR 更新；原始计划保持既定批次顺序。  
> 当前状态：16/16 批已完成候选和主线验收。最后一批 PR-08B 已合入，维护版本为 11.6.4。

## 1. 目标与基线

减少重复规则、重复记录和无关读取，让 Skill 更短、更好懂、更容易执行。在能力、结果和运行成本满足本计划要求时，继续精简，不设必须完成的压缩比例。

### 1.1 已核对的基线

| 项目 | 当前事实 |
|---|---|
| 发布版本 | v11.5.0，2026-12-02 12:11 北京时间发布 |
| 发布与主线提交 | `ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6` |
| 发布 PR | #388，已合并 |
| 最终候选验收 | HSK Skill CI `46799235264`、Optimization `46799235276` 通过 |
| 合并后验收 | main CI `46802944433`、生成工作流 `46802944441` 通过 |
| 正式通读清单 | 145 个来源、221 个片段、124 卷 |
| 选段正文 | 1,337,823 B，约 1,306.5 KiB |
| 含分卷头的正文 | 1,364,615 B，约 1,332.6 KiB |

核对时间：2026-12-02 12:13 北京时间。来源见 [Release][release]、[PR #388][pr388]、[主线 CI][main-ci]、[全文清单][corpus]。各批从届时最新 main 建分支，并记录与本基线的差异。

本基线用于仓库维护。Hsk 当前新建模项目仍按用户指令固定 v11.4.0，commit 为 `514acfda7edd1b1f27ee749406a4b0d3fd418446`；已有项目沿用自己的固定来源和启动合同，明确升级后再切换。

### 1.2 本轮衡量的“性能”

| 方面 | 要达到的结果 |
|---|---|
| 任务能力 | 审题、建模、检验、绘图、写作和交付要求完整，关键判断有依据 |
| 执行行为 | 有效输入正常通过，错误输入得到正确处理，批准与依赖关系有效 |
| 读取成本 | 当前动作取得完整适用规则，减少重复正文、无关内容和整文件回退 |
| 工具成本 | 受影响的解析、读取、校验和同步入口没有持续的运行成本退化 |
| 维护成本 | 规则和事实单份维护，修改位置清楚，表达易懂 |

源文件变小、阶段读得更少、工具运行更快分别统计。

### 1.3 现有结构与精简落点

保持一个 `mathmodel-skill`，沿用现有目录，按职责精简。

| 层次 | 当前载体 | 精简后的职责 |
|---|---|---|
| 安装与调用入口 | `SKILL.md` 及安装镜像、`PROJECT_INSTRUCTIONS.md`、`AGENTS.md`、`agents/openai.yaml`、插件注册 | 发现能力，确定固定来源、启动范围和下一步；入口表述保持一致 |
| 规则与合同 | `core/bootstrap.yaml`、`hsk_core_policy.md`、专项合同与 Schema | 启动、全局要求和各专题分别在现有权威位置完整定义 |
| 路由与产物关系 | `workflow_router.yaml`、`task_taxonomy.yaml`、`module_manifest.yaml` | 选择阶段和资源，声明输入、输出、依赖及读取范围 |
| 阶段模块 | `modules/01…06` | 说明当前动作、判断和交接，取得所引用的合同正文 |
| 按需包与资源 | `packs/task`、`packs/artifact`、`packs/competition`，`config`、`assets`、`knowledge` | 保留领域方法、赛事差异和可用实例，按现有条件启用 |
| 模板与项目事实 | `templates/`；项目中的框架、工作簿和 State | 模板提供可用结构；项目事实按职责单份维护，支持 compact/full 和逐问恢复 |
| 实现与验收 | `scripts/`、代码与绘图模板、`tests/`、GitHub workflows | 执行已有接口，验证行为与产物；沿用用户数值执行和 GitHub 维护验收 |
| 源登记与生成表示 | `rule_corpus_sources.yaml`、全文分卷、阶段导航、索引和 MANIFEST | 登记原文角色与选段，生成可读正文和导航；正文修改回到源文件 |

正式全文与阶段选段来自同一提交的原文。GitHub 直接读取和 `read_stage` 正文读取都要完整可用；导航指针需要落实到正文。Module 06 保留“兼容入口、共用审查、终稿审查”的现有分工。结构依据见 [Bootstrap][bootstrap]、[模块清单][manifest]、[源登记][source-registry] 和 [生成器][generation]。

## 2. 写作要求

本节适用于 Skill、模块、合同、模板说明、修改计划和推进报告。

1. 用通俗、简短的句子说明动作和交付；条件影响执行时，把条件写在动作前。
2. 一段处理一项职责。规则完整定义一次，其他位置保留必要摘要和准确来源。
3. 技术字段沿用原名，解释使用常用中文。示例保留能帮助执行的内容。
4. 删除重复提醒、空泛评价、免责声明和成串的限定语。真实边界写成一条明确条件。
5. 以容易理解为准压缩文字。短小字段可用紧凑 YAML；长段落保持清晰分行。
6. 推进报告写已完成动作、实际结果和下一步，未完成项按实际状态登记。

示例：

> 返回工作簿后，核对各项必答量、单位、精度和停止证据，将结果位置写入现有框架。

规则归属和修改流程沿用 [SKILL_CHANGE_GOVERNANCE.md][governance]。

## 3. 修改边界

### 3.1 可以精简的内容

| 内容 | 修改方式 |
|---|---|
| 同一读取范围内的等义重复 | 合并为一段完整规则 |
| 跨文件复述 | 保留唯一权威定义，同步消费者的读取声明 |
| 重复导航、目录和版本说明 | 保留当前入口，其余改为简短引用 |
| 重复核查清单 | 合并检查项，保留各项实际用途 |
| 同一项目事实的多份登记 | 单份维护，用现有 Qn、Formula ID、Figure ID 等关联 |
| 等价 Schema 结构 | 按真实消费者提取公用定义，保留接受与拒绝结果 |
| 阶段读集 | 按实际动作收窄，带齐适用条件和必要正文 |

每批在现有 PR 简报按规则组写清四件事：**删什么、保留在哪里、当前阶段怎样读到、怎样验收。**

### 3.2 保留的任务能力与职责

| 领域 | 修改后的要求 |
|---|---|
| 启动与恢复 | 按项目固定来源和启动合同执行；正式新项目显式启用 `v11_full_read`，取得整套现行规范。已有项目沿用原 pin 和启动选择；正式任务跨会话或上下文丢失后取得完整规则和当前框架 |
| 阶段读取 | 换阶段、小问、章节、新图或范围时，取得适用原文、前言、父级条件和必要引用正文；同阶段小修改复用仍完整有效的原文 |
| 建模主链 | 保留 Problem Contract、条件数学化、结构化简、最小充分主模型、方法适配和复杂度复审 |
| 模型批准 | 保留 Model Reviewer、Devil’s Advocate 独立双审和用户明确批准；同一模型沿用有效批准，纯措辞与结果位置更新沿用原批准 |
| 必答量 | 保持 `Qn-REQ → 数学定义 → 计算返回值 → 实际工作簿位置 → 论文交付`，并从题干独立复核遗漏 |
| 数值执行 | 保留全项目统一的 Python／MATLAB 数值后端、完整精度和用户执行边界；结果核对对象、粒度、单位、时刻、精度及适用的并列值、事件和停止证据 |
| 模型检验 | 保留 03A 当前计算有效性与 03B 深化分析分工、Analysis Necessity Gate、多方法对照和证据处置 |
| 图表 | 保留独立的绘图后端选择、实际数据来源、图表用途、运行与视觉验收；非数值机理图按自身条件推进 |
| 写作与终审 | 保留逐问写作预检的完整状态、公式／算法／命题／引用闭环、图表落位、全文审查和 05D 当前 PDF 全页检查 |
| 项目事实 | 框架保存模型、审查、批准和证据位置；实际工作簿提供数值；State 保存结构化身份、依赖和 stale |
| 协议与身份 | 保留 A1/A2、B1/B2、C1/C2、D1/D2 各协议及版本，按原启用条件执行；SIB 身份与批准绑定、P1～P6 启用方式和 P6-A 休眠状态沿用现状 |
| 赛事与载体 | LaTeX 使用现行 CUMCM HSK 共享模板；其他赛事保留语言、届次规则和推理回退；DOCX 服务显式 Word 请求 |

普通任务按原有等待点推进。显式机器验收使用现有 resolver 及其返回的 `pre_delivery_gates`；维护验收由 GitHub 执行，用户赛题数值代码仍由用户运行。[启动合同][bootstrap] [全局规则][policy]

### 3.3 结构修改的具体边界

- **YAML 别名：**本轮取消在 `output_contract`、`state_transition_contract` 中新增 `&/*` 的方案。当前读取器遇到别名会回退全文，保留少量短结构重复更合适。
- **Schema 引用：**检查整体验证和独立子结构验证。`review_receipt_policy` 保持内联，或先让 C2 消费者携带完整 `$defs`。
- **框架合表：**共享事实集中登记，单问事实保留在各自 Qn，用现有 ID 关联。必要事实放在 compact/full 都包含的章节，同步实例化、校验和逐问读取。
- **规则迁移：**迁移正文时同步权威指针和读取声明；新增、删除、移动文件或调整选段边界时，同步 `core/rule_corpus_sources.yaml`。检查旧锚点和新正文均能正确定位。
- **读取缩窄：**已有语义的呈现与数学语义的创建、修改分别处理。命题、算法和预检争议保留其所需完整规则。
- **接口兼容：**保留现有字段含义、状态枚举、产物名称和已支持调用。接口确需改变时按治理单独处理版本与迁移。
- **生成文件：**修改源文件，由 GitHub `refresh-generated` 重建全文清单与分卷、阶段导航、Skill／模板／案例索引和 MANIFEST，再核对正文覆盖。

## 4. 已核对的问题与处理结论

| 发现 | 处理结论 | 对应批次 |
|---|---|---|
| YAML 别名触发 `whole_file_fallback` | 取消新增别名，检查已有精准读取是否保持 | PR-01、PR-02 |
| C2 单独验证 `review_receipt_policy`，未携带根 `$defs` | 抽取 Schema 前补齐消费者设计 | PR-02 |
| 逐问读取未包含部分全局事实，默认 compact 又会裁掉“论文整体框架” | 按事实粒度去重，同时保留 compact 事实并补齐读取 | PR-06B |
| 全文选段依赖源登记和唯一整行锚点 | 文件或边界迁移时同步登记，再远端生成 | 涉及迁移的批次 |
| Module 06 旧入口依赖两类审查正文及回执来源集合 | 同步旧锚点、正文映射与来源声明 | PR-08A |
| WRT 仍要求证明、算法语义变化时读完整 Authority | 先整理正文，再统一触发条件和选段 | PR-08A/B |
| 图表叙事与样式规则在不同路线取读范围不同 | 写作、绘图、草审、终审分别核对正文 | PR-08A、PR-11 |
| `output_contract` 另有过时 stale 说明 | 简短指向 State Transition Authority | PR-01 |
| 假设模板的固定数量与模型 Authority 不一致 | 模板按现行模型 Authority 表述 | PR-06A |
| 工作簿重复 Schema 的可选列说明不同 | 统一元数据来源，同步直接读取旧位置的代码 | PR-09A |
| 图表规划、入文模板和框架表列数不同 | 按各自用途合并信息，不按列数直接认定故障 | PR-07B、PR-06B |

上述判断来自当前 [读取器][reading]、[逐问路由][router]、[框架实例化][framework-instantiation]、[全文构建][corpus-builder]、[审查来源声明][review-sources]、[C2 消费者][receipt]、[写作合同][writing]、[工作簿校验][workbook-validator] 和 [图表解析器][figure-parser]。工作簿可选列说明漂移目前未体现为删列；图表规划视图也不是正式登记表的直接解析输入。

## 5. 执行顺序

按下表逐项推进，每个 PR 处理一个主题。A/B 表示同一主题中需要分开的步骤；原编号用于对应旧计划。

| 轮次 | 批次顺序 | 目的 |
|---|---|---|
| 第一轮 | PR-12 → PR-04 → PR-06A → PR-07A | 清理入口导航、模板说明和重复清单 |
| 第二轮 | PR-01 → PR-03 → PR-05 → PR-09A → PR-09B → PR-10 → PR-07B | 统一规则和工作簿来源，保留各阶段动作 |
| 第三轮 | PR-06B → PR-08A → PR-11 | 合并项目事实，完成写作和绘图规则归属 |
| 第四轮 | PR-02 → PR-08B | 验证 Schema 复用和条件读取的进一步收益 |

后批以已验收 main 为基础。涉及同一文件或消费者的修改串行合入；单项需要调整时，其余独立工作继续推进。

## 6. 分批实施内容

### PR-12：入口和全局规则

**文件：**`SKILL.md` 及其镜像、`core/hsk_core_policy.md`、`PROJECT_INSTRUCTIONS.md`、`AGENTS.md`、`agents/openai.yaml`；同时核对插件注册和 bootstrap 入口。

**动作：**合并重复 Authority 导航，缩短反复介绍的合同细节。入口保留固定来源、启动选择、原文读取、框架恢复和下一步动作。

**验收：**镜像一致，能力发现与插件入口可用；正式、局部、恢复三类入口含义一致；用户指定版本与已有项目固定来源有效。AGENTS 选段边界变更同步源登记。复用入口一致性、`test_formal_reading`、`test_stage_reading_lifecycle`。

### PR-04：写作与 LaTeX 模板说明

**文件：**`templates/latex/cumcm/hsk/README.md`，以及 `templates/writing/` 下的 `caption_explanation.md`、`docx_check.md`、`abstract_result_check.md`、`code_appendix_description.md`。

**动作：**把通用规则复述改成短说明，保留使用入口、必要示例和载体专属要求。独立使用模板时能找到并取得对应规则。

**验收：**LaTeX 与 DOCX 消费路径取得所需规则；示例保留实际用途；模板输出字段有效。复用写作、载体和模板测试。

### PR-06A：框架清单与代码说明

**文件：**`templates/model/model_paper_framework.md` 的核查清单、`formula_code_closure.md`、`assumption_audit.md`，`templates/review/result_analysis_check.md`、`code_slimming.md`，三个代码 README 和 `packs/artifact/code.md`。

**动作：**合并重复核查项；代码说明保留各语言的真实调用方式；回执、03A/03B 和执行要求引用对应合同。假设模板按现行模型 Authority 表述。

**验收：**项目事实表和语义区结构保持；重复项合并后检查内容完整；Python/MATLAB 调用示例和 compact/full 模板可用。

### PR-07A：文献与案例记忆说明

**文件：**`packs/artifact/literature_research.md`、`case_memory_retrieval.md`，`knowledge/case_memory/README.md`，审题、建模模块中的文献接入说明。

**动作：**保留何时检索、如何判断适用、如何形成引用证据以及 CLI 示例。重复准入规则集中到现有合同。

**验收：**文献与案例按需加载；接受、否决和不适用判断保留。案例记忆 Schema、检索协议及其规范化身份规则沿用现状。

### PR-01：核心合同说明

**文件：**`core/output_contract.yaml`、`module_manifest.yaml`、`workflow_router.yaml`、`runtime_assurance_contract.yaml`。

**动作：**逐条合并 `rules`、Authority 导航和产物职责中的重复说明；旧 stale 表改为读取状态转移合同；产物说明写清职责与交付。独立 `project_sync` 原读路缺少状态转移原文，本批补入完整 `core/state_transition_contract.yaml`，将新增 17,099 B 单列为完整性补读，并报告该阶段的最终净变化。

**验收：**结构化键、路由、等待点、gate 顺序及阶段输出有效；目标正文仍在实际读集中；`per_question` 等子路径保持精准读取。复用 Authority、读取计划、路由和现行行为对照；仅为独立同步的完整读取及对应说明更新精确期望，保留其他字段、顺序、身份与字节核对。

### PR-03：可选子系统与提交包说明

**文件：**`claim_consumption_contract.yaml`、`model_code_conformance_contract.yaml`、`claim_evidence_contract.yaml`、`review_receipt_contract.yaml`，`user_execution_contract.yaml` 的 conformance 说明，`packs/artifact/full_submission.md`。

**动作：**把同一启用条件、结果含义和写入职责集中定义；提交包保留当前产物清单来源和打包动作。独立 1.5 入口写清继承规则及 Authority 的原文取读位置。

**验收：**启用与未启用场景有效，协议版本和角色边界完整；现有严格 YAML 解析要求保持。复用对应 A/B/C 协议、回执和交付用例。来源切换后，当前绑定、历史 accepted_result 与旧回执按各自原始字节规则处理。

### PR-05：预处理单源化

**文件：**`modules/03_data_preprocessing.md`、`core/code_quality_contract.yaml`，建模、主求解和深化分析模块中的预处理复述。

**动作：**以 `global_preprocessing_contract.yaml` 定义预处理语义；各阶段写清判断、执行和交接。保留有用的数学表达和验证示例。

**验收：**`not_needed / question_local / project_level` 三态、共享原始源覆盖、实质变换证据和处理前后图表用途有效。复用 `test_preprocessing_decision_contract`、后端与预处理用例。

### PR-09A：工作簿 Schema 来源统一

**文件：**`core/workbook_schema.yaml`、`templates/code/hsk_pipeline/workbook_validation.py`，以及 `result_io.py` 的相关内置定义。

**动作：**统一“运行配置”“分析设计”“结论稳定性汇总”三张公共表。让旧副本的读取入口使用已有有效 Schema，再移除副本；独立复制包保留最小内置 Schema。可选列保持开放写出，沿用旧 Schema 的覆盖顺序。

**验收：**既有工作簿与独立复制包可读写；可选 ID 和额外业务列原值往返；实验设计、观测和主张处置仍逐项核对。检查公共定义、旧专项覆盖、缺列与空值，复用 result I/O、A7 与 workbook 用例。本批按兼容 patch 更新维护版本至 11.5.1，工作簿格式版本保持 2.4.0。

### PR-09B：执行与结果模块说明

**文件：**`core/user_execution_contract.yaml`、`modules/03_solve_validate.md`、`03_result_analysis.md`。

**动作：**回执、完整精度、结果交接各保留一处定义；阶段模块只说明当前动作、结果判断和下一步。将“分析验收通过”与“主张成立”区分清楚，按现行协议统一回执版本的适用条件。

**验收：**RUN_CONFIG／RUN_RECEIPT 各现行版本、用户执行边界、主结果与深化分析分工和否证回退有效。复用执行回执、数值质量与回退用例。

### PR-10：建模模块与任务包

**文件：**`modules/02_model_design.md`，`packs/task/optimization.md`、`mechanism.md`、`classifier.md`。

**动作：**合并建模主模块内部重复；任务包保留本领域的结构线索、适配判断和实例，通用规则引用现有 Authority。

**验收：**条件数学化、缩域依据、对象与量词、事件边界、solver 适配和原模型回算有效。用现有正反场景复核，结合 `test_v930_domain_reduction_cues`、`test_v931_model_design_capability_preservation`；措辞测试按规则实际归属调整。

### PR-07B：绘图规划与轻模板

**文件：**`templates/plot/python/README.md`、`templates/figure/figure_plan.md`、`figure_paper_closure.md`、`mechanism_practical_check.md`、`mechanism_qa.md`。

**动作：**减少重复规则；同一 Figure ID 连接规划、框架和正文。保留图型、用途、预期论文位置、实际导出和引用位置各自含义。

**验收：**规划信息可恢复，正式登记表继续满足现有解析器，用户交接仍使用已有框架。检查 Python／MATLAB 对等说明及机理图模板。

### PR-06B：框架事实单份维护

**文件：**`templates/model/model_paper_framework.md`、`core/output_contract.yaml#model_paper_framework`、`core/workflow_router.yaml`，以及 `scripts/instantiate_model_paper_framework.py`、`reading_plan.py` 和受影响的框架校验代码。

**动作：**按事实粒度合并公式、参数、算法、引用和图表记录。共享事实集中登记，单问事实保留在各自 Qn，用现有 ID 关联，同一事实维护一份。按问读取共享区、本问和必要上游；完整恢复和全文审查沿用整份读取。

**关键检查：**必要事实放在 compact/full 都包含的章节；同步框架模式合同、实例化、校验和读取。当前 compact 按顶级章节裁剪，“论文整体框架”内的全局表不随默认实例保留。共享区和本问的公式、参数、引用要实际存在并被读到；预期论文位置与实际导出、引用分别保存；`#### 当前模型口径` 等语义边界保持可识别。

**批准接续：**新模板用于后续实例化，已有项目按兼容路径读取。结构化 SIB 未变时沿用有效批准，框架摘要按现有流程更新。纯文本身份项目保留原语义区和历史哈希；显式迁移按 `machine_binding_rule` 核对已保存的双审与用户批准，再绑定完整 SIB。[模型批准合同][approval]

**验收：**用三问样例覆盖 Q2 独立、Q2 依赖 Q1、Q3 无关；新建 compact、写入事实、扩展 full 后，模型、双审、有效批准和证据位置完整。检查跨问图、待定图、完整恢复与旧框架；覆盖 SIB 外文字整理后批准有效、SIB 实质变化后原批准失效、旧文本身份读取与显式迁移。复用 `test_p4_compact_framework`、框架与阶段读取生命周期用例。

### PR-08A：写作规则归属

**文件：**`core/writing_reasoning_contract.yaml`、`writing_runtime_contract.yaml`，`modules/05_writing/` 下的 `paper_writing_protocol.md`、`latex.md`、`ai_cleanup.md`，`modules/06_review/content_review.md`，相关 LaTeX、DOCX、命题、算法和审稿 Pack。

**动作：**合并重复叙述，明确数学语义、写作动作和正文表达各自的权威位置；修正重复标题。规则迁移时同步既有选段，保留命题／算法语义变化时的完整 Authority 触发。

**关联：**改动审查标题或正文位置时，同步 `modules/06_review_delivery.md` 旧锚点、`module_manifest.yaml` 的 `reading_sources`、读取器映射和 `review_receipt_contract.yaml` 的来源声明。

**验收：**各赛事、未指定赛事和显式 Word 路线取得适用正文；草审、终审和独立审稿包含迁移后的规则。Module 06 草审读取入口与共用正文；终审覆盖入口、共用和终稿三类来源；未限定阶段的旧整文件请求展开为三文件正文。旧标题读到真实正文，回执来源集合完整。复用 `test_p3b_writing_roles`、`test_reading_module06`、回执、writing preflight 与现行读取对照。

### PR-11：绘图规则归属

**文件：**`modules/04_figure_evidence.md`、`packs/artifact/figure.md`、`templates/matlab/README.md`，选图、增强、draw.io 方案与核查模板，以及对应读取声明。

**动作：**通用图证据规则归入 Figure Authority；模板保留选图索引、独特增强方案、API 和语言实例；重复 Gate 说明改为当前路线能取得的引用。

**验收：**结果图设计、样式修改、非数值机理图、草审、终审分别取得适用规则。合并“图题、配色与风格”和 Publication Rendering Grammar 时，补齐审稿路线；保留机理图分流、图数据条件、运行与视觉验收。复用 `test_v11_figure_routing`、渲染和 draw.io 用例。

### PR-02：Schema 等价重构

**文件：**`core/project_state.schema.yaml`、`state_transition_contract.yaml`，受影响的局部 Schema 消费者。

**实施范围：**`claim_derivation` 的十类运算按单输入、单输入带单位、双输入、双输入带方向、聚合五组组织，合并同形分支。description 与状态转移说明各有用途，保留原文；C2 子结构继续内联，本批不增加 `$defs` 或别名。

**关键检查：**逐组保留 `required`、字段类型、pattern、范围和 `additionalProperties`；小写哈希与兼容大小写哈希、不同空白语义分开定义。C2 子结构的引用可解析，内联字段消费者和已存在的结构等价断言仍有效。状态转移保持现有 typed stale 行为。

**验收：**完整 State 与独立子结构的正反样本判定一致；缺字段、额外字段、错误运算和参数组合得到正确处理；解析成本符合第 7 节。复用 `test_schemas`、`test_claim_contract`、`test_claim_graph`、`test_review_receipt_consumption` 和状态转移用例。

### PR-08B：条件读取优化

**前置：**PR-08A 已验收，相关框架与绘图读取调整已合入。

**动作：**针对已有当前语义的命题呈现、算法呈现及明确的局部审阅，选择能覆盖动作的最小原文集合。同步 `applicability`、条件分支、`load_full_reasoning_authority_when_any` 和路由声明。

**关键检查：**选段包含角色、适用范围、父级条件和相关公共条款；集中到顶层的规则同步补读。创建／修改证明或算法语义、预检争议和完整终审按对应合同取得完整规则。工作簿审阅保留当前任务实际使用的 Schema 定义。

**验收：**每个目标场景实际读取量下降，原有语义与错误处理有效；非 CUMCM 回退、显式 Word、正式全文启动和恢复有效。逐场景验收，保留没有实际收益的原读法。

## 7. 验收与性能比较

### 7.1 每批必查

| 检查 | 通过标准 |
|---|---|
| 规则覆盖 | 被删正文的有效要求仍在该场景实际取得的原文中，条件和上下文完整 |
| 行为与产物 | 有效场景正常通过，错误场景正确处理；路由、等待点、批准、输出和 stale 符合本批设计 |
| 项目恢复 | 受影响的 Qn 能恢复当前事实及必要上游；旧项目保留固定来源和有效批准 |
| 精简收益 | 分别报告源码、全文正文、阶段规则和项目读集；逐场景说明变化 |
| 实际成本 | 结构或读取逻辑变更检查受影响入口；持续变慢时查明原因并调整 |

建模、写作或图证据的判断发生组织变化时，用同一题面与证据补一次独立语义复核。记录放入现有 PR 验收说明。

### 7.2 按影响面选择场景

| 场景 | 检查内容 |
|---|---|
| 正式启动、局部编辑、正式任务跨会话恢复 | 完整通读、按需取读与恢复边界 |
| GitHub 直接读取与 `read_stage` 正文读取 | 同一固定提交下，全文清单、阶段导航、原文锚点和机器选段取得完整适用正文 |
| compact 创建与扩展 full | 合并后的事实在默认框架中存在，扩展后事实与有效批准保留 |
| 建模、主求解、返回结果 | 必答量、双审、批准、后端与真实数值证据 |
| 03A、03B required／not_required | 当前计算检验、深化触发、证据处置和回退 |
| Q2 独立、Q2 依赖 Q1、Q3 无关 | 目标问及必要依赖事实、图表和引用 |
| CUMCM 普通写作与其他赛事回退 | 实际正文、共享模板和赛事要求 |
| 命题、算法呈现与语义变更 | 正常呈现、重新裁决及预检缺失／过期状态 |
| 结果图、样式修改、机理图 | 分流条件、图数据、视觉验收和论文落点 |
| 草审、独立审稿、终审、Word | 图文规则、证据链及当前 PDF 全页检查要求 |
| 可选协议启用／未启用、旧项目 | 启用范围、版本兼容与既有批准 |

每批复用相关既有场景，只补本批新风险所缺的最小正反例。

### 7.3 统一计量

- 体积统一记录原始 UTF-8 字节 `B`，展示为 `KiB = B / 1024`。
- 全文正文、卷头、镜像磁盘体积分别记录；同一删减只归入一个批次。
- **规则覆盖量**按同一来源的原文区间去重，用于核对实际取得了哪些规则。
- **实际读取量**按每次返回的正文累计。初读、阶段补读、重复返回、回退和重试均计入；GitHub 原文／分卷与 `read_stage` 按实际使用的入口记录，并注明 `whole_file_fallback`。
- Resolver 的 `planned_skill_read_bytes`、`planned_project_read_bytes` 只表示预计初读。未实际读取的阶段报告预计值，与实际读取量分列；Token 节省使用真实记录。
- 每批与其直接基线比较，完成后再与 v11.5.0 比较。必要补读单列为完整性修复，收益按最终净变化计算。
- 运行成本比较同类输入、Python 版本和 runner 的受影响命令；CI 排队时间单列。沿用每版本 wall time 与 runner time，发现持续退化再复测相关入口。
- 纯措辞整理复用既有验证；结构和读取逻辑变化才追加针对性的耗时观察。加速结论使用实际测量。

现有 P2/G1A 等对照器及其 v11.4.0 固定兼容基线继续使用；本计划的增量收益另与直接基线和 v11.5.0 比较。章节迁移或读取布局确需变化时更新具体预期，其他行为字段和正反例检查保留。依据见 [正文读取器][body-reader]、[当前读取对照器][reading-comparison] 和 [固定兼容基线][compatibility-reference]。

### 7.4 未通过时的处理

| 情况 | 动作 |
|---|---|
| 规则或上下文缺失 | 补齐读取，或保留原文 |
| 有效结果被误拒、错误被放行 | 修正本项实现，重验相关场景 |
| 逐问事实、批准或证据位置丢失 | 恢复字段或调整合表方式 |
| 读取扩大、无关依赖增加或工具持续变慢 | 查明原因；没有必要收益的改法撤回 |
| 生成内容、测试或正式 CI 未通过 | 修正后在新 head 验收 |

问题收敛在对应批次内，已验证的独立精简继续推进。

## 8. 提交、版本与回滚

1. 读取当前 main、治理和本批 Authority，检查重叠 PR，在现有修改简报写明范围与验收。
2. 建独立分支，提交源文件，由 GitHub 重建受管文件并形成最终 head。
3. 开发阶段使用受影响专项；冻结后按治理完成同一最终 head 的正式 CI 和适用 Optimization。Windows Python 3.10／3.14、静态与生成检查、MATLAB、LaTeX 等正式要求沿用现状。
4. 核对实际 checkout、生成差异和结果后合入，再查看 main 验收。CI 运行期间使用当前运行记录继续核对；后续独立批次可先做只读准备。
5. 纯表述变化按 docs；兼容修复按 patch；新增兼容能力按 minor；接口或职责破坏按 major。具体版本以实际变更和治理确定。
6. 在本计划进度表登记 PR、最终 head、main 提交和结果。回滚使用对应提交；有关联的后续修改按依赖逆序处理，再生成和验收。

调整现有规则和读取声明优先；新入口、状态或报告确有跨项目作用时再按治理评估。

## 9. 收益口径修订

原计划的压缩估计作为候选线索保留，验收使用实际结果。

| 原说法 | 本版采用的口径 |
|---|---|
| 总体净减 303.8～328.4 KiB | 待各批实际修改后累计，按来源区间去重 |
| 全文 124 卷降至约 92～95 卷 | 由远端生成结果给出实际卷数 |
| 框架净省 10 KiB，同时缩小 34% | 38,472 B 省 10 KiB 后约 27.57 KiB，降约 26.6%；最终按框架实际字节计算 |
| 95,473 B 的 WRC 计作 95.5 KiB | 正确值约 93.24 KiB |
| 命题／算法阶段减少 62%～66% | 先满足适用原文覆盖，再实测每个场景的净变化 |
| 任意 PR 可不受其他修改影响单独回退 | 按实际提交依赖回退，重建生成文件并验收 |

## 10. 推进记录

首批从 **PR-12 入口和全局规则** 开始，随后按第 5 节推进。每行完成后填写实际证据。

| 批次 | 当前状态 | PR／最终 head／main 提交 | 验收与净变化 |
|---|---|---|---|
| PR-12 | 已完成 | [#389](https://github.com/Vexushi1/mathmodel-skill/pull/389)；最终 head `ca87f44bc37ba374da887b16f1d2b89532579d37`；main `262de5d79559fae266b1dd51d4a3df800a83db0b` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46825192774)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46825196779)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46829230534) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46829230546) 全部通过；两套 Python 各 3,137 项覆盖。六规范源文件净减 16,375 B，正式全文正文净减 11,567 B，124 → 123 卷；27 个阶段场景预计规则读量各减 4,568 B，项目读量保持 |
| PR-04 | 已完成 | [#390](https://github.com/Vexushi1/mathmodel-skill/pull/390)；最终 head `01f92b83aac0880e1e96d4434c62d8f0d3255d76`；main `c2163de3c42d42bd1857906cef0d2c67a944d13d` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46837174486)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46837177648)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46840831207) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46840831285) 全部通过；候选与 main 两套 Python 均各 3,137 项覆盖，合并文件树一致，耗时见 PR 验收记录。五份模板 34,747 → 23,405 B，净减 11,342 B（32.64%）；正式全文正文同量减少，145 来源、219 片段保持，123 → 121 卷。27 个阶段初读场景预计规则和项目读量保持；独立消费复核与三个使用场景完成；两份既有测试作对应文案适配 |
| PR-06A | 已完成 | [#391](https://github.com/Vexushi1/mathmodel-skill/pull/391)；最终 head `ff0f6e371d799be4b16d071657086e44c2f2be6c`；main `4c63969a3aa3a7cdee1942773839a1c99e7eac2e` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46858807591)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46858812442)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46863188596) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46863188587) 全部通过；候选与 main 两套 Python 均各 3,137 项覆盖，合并文件树一致，耗时见 PR 验收记录。九份文档 78,933 → 64,639 B，净减 14,294 B（18.11%）；正式全文正文同量减少，145 来源、219 片段、121 卷保持。P2 的 8 个初读场景各减 2,940 B，G1A/G1B 各 1 个场景减 830 B；动作与项目读量保持。独立复核和两个使用场景完成，四份既有测试适配文案 |
| PR-07A | 已完成 | [#392](https://github.com/Vexushi1/mathmodel-skill/pull/392)；最终 head `b6e28face270bf3ba46effd4af2e54b1c668ec69`；main `3eb93f59f27cf9814cae84acfe794344192af171` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46875805603)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46875809538)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46880685945) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46880685836) 全部通过；候选与 main 两套 Python 均各 3,137 项完整覆盖，合并文件树一致，耗时见 PR 验收记录。五文档 77,917 → 71,622 B，净减 6,295 B（8.08%）；三份独立说明净减 3,265 B（22.68%）。正式全文正文同量减少，145 来源保持，219 → 218 片段、121 → 119 卷。P2 的 11 个初读场景预计规则读量分别减少 2,552 B 或 3,030 B，G1A/G1B 各 3 个场景减少 4,129 B；动作、项目读量与现有首段／批读样本保持。独立消费、生成与主线复核通过，四个首次使用场景完成，既有测试未改 |
| PR-01 | 已完成 | [#393](https://github.com/Vexushi1/mathmodel-skill/pull/393)；最终 head `ce07bfb4570bd18630d55b976dd846251aa9e1a7`；main `4f1f018453f415a7ee1c640d3aae14c450ff0d1b` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46905642009)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46905642127)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46910423487) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46910423264) 全部通过。候选与 main 两套 Python 均各 3,138 项完整覆盖，合并文件树一致，耗时见 PR 验收记录。四份核心合同 169,844 → 148,931 B，净减 20,913 B（12.31%）；正式全文正文同量减少，145 来源、218 片段保持，119 → 118 卷。独立复核及三个首次使用场景完成。独立同步补齐 State 原文 17,099 B、Output 选段减少 1,825 B，计划初读 44,285 → 59,559 B，净增 15,274 B；完整读取 Output 的路线各减 7,885 B。项目读量和已有首段／批读实际样本保持。原有读取行为用例合计耗时基本保持，新增完整性检查的测试成本单列。结构键、依赖、等待点、gate 顺序及双份兼容映射保持 |
| PR-03 | 已完成 | [#394](https://github.com/Vexushi1/mathmodel-skill/pull/394)；最终 head `1b0db45c595137b17e4dc61ec02f8d96d926dcce`；main `08b09b5f16c50149d6c75f558b8712463f5f5c27` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46927670190)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46927675898)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46931835140)及[main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46931835136)全部通过。候选与 main 两套 Python 均各 3,138 项完整覆盖，合并文件树一致，耗时见 PR 记录。六源文件 94,580 → 88,371 B，净减 6,209 B（6.56%）；B2 尾部 32 → 14 条。正式正文同量减少，145 来源保持，218 → 215 片段、118 → 117 卷。独立复核和四个首次使用场景完成。39 个对照场景行为保持，17 个场景计划初读各减 87 B，项目读量及已有实际样本保持。独立 1.5 入口的 DOCX／LaTeX 本合同读集各新增 14,439／14,724 B，作为完整性补读单列；程序、Schema 和测试未改 |
| PR-05 | 已完成 | [#395](https://github.com/Vexushi1/mathmodel-skill/pull/395)；最终 head `2bb2412407b3add9ffbffa16d1b98ab5204586aa`；main `bec9c10f3df2daea2bcd522b2ac55bbcf7f90b5f` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46934709279)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46934710436)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46939568032) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/46939568075) 全部通过。候选与 main 两套 Python 均各 3,138 项完整覆盖，各 3,130 项通过、8 项预期跳过；合并文件树一致，耗时见 PR 记录。五源文件 104,615 → 94,912 B，减少 9,703 B（9.27%）；03P 减少 52.41%。正式正文同量减少，145 来源、215 片段保持，117 → 116 卷。交叉审查与四个首次使用场景完成；39 个场景行为保持，17 个场景预计初读各减 907 或 1,879 B，项目读量和已有实际样本保持。程序、Schema、工程阈值和测试未改 |
| PR-09A | 已完成 | [#396](https://github.com/Vexushi1/mathmodel-skill/pull/396)；最终 head `56a845bc7039b0d8d73e2f7811dd0dcd5f04210b`；main `4bc1a6bb72018248c0cc40fe70079d39eab523da` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47040563515)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47040566915)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47043704141) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47043704037) 全部通过。候选与 main 两套 Python 均各 3,139 项完整覆盖，3,131 成功、8 个原有跳过；逐项结果一致，合并文件树一致。旧回执追加、A7、工作簿读写和原生作业全部通过。三份业务源码净减 512 B，正式全文正文净减 404 B，145 来源／215 片段／116 卷保持。39 个场景行为保持；包含完整 Schema 的场景预计初读各减 404 B，项目读量及已有实际首块样本保持。三方耗时与同分片控制未显示本批独立持续开销；测试、版本说明成本和单项波动见 PR。维护版本 11.5.1，工作簿格式 2.4.0，发布默认值仍为 11.5.0 |
| PR-09B | 已完成 | [#397](https://github.com/Vexushi1/mathmodel-skill/pull/397)；最终 head `7a4c38e73d2321f4ad047f4918d45fa3417968cf`；main `00f52bcb7fbdbce986c3f871fc4037801f353a50` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47108867628)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47108873543)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47114261891) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47114262153) 全部通过。候选与 main 两套 Python 均各 3,140 项完整覆盖，3,132 成功、8 个原有跳过；合并文件树一致。三份规范源 72,555 → 61,173 B，净减 11,382 B（15.69%）；正式全文正文同量减少，145 来源保持，215 → 213 片段、116 → 115 卷。39 个对照场景行为保持，常见完整执行合同路径预计初读减 2,792 B、独立同步减 539 B、回执/工作簿验收减 278 B；项目读量保持，实际首块样本未覆盖完整规则。读取对照保留身份与完整子树检查；独立使用复核及双平台正式验收通过，成本见 PR |
| PR-10 | 已完成 | [#398](https://github.com/Vexushi1/mathmodel-skill/pull/398)；最终 head `41e26f08cdf02a44113fff812360c9992f93d1f5`；main `f2b0ea031b247051843d3687e5f6ae698840f547` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47122806195)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47122811667)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47127421920) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47127421642) 全部通过。候选与 main 两版 Python 均各 3,140 项完整覆盖，3,132 成功、8 个原有跳过；逐项结果、跳过理由和合并文件树一致。四份规范源 77,523 → 63,620 B，净减 13,903 B（17.93%）；正式全文正文同量减少，145 来源、213 片段保持，115 → 114 卷。39 场景通过，P2 的 11 例预计初读各减 5,192 B，G1A/G1B 各 3 例各减 6,021 B；项目读量和六个实际首块样本保持。八场景独立语义审查通过；独立补读成本与运行耗时见 PR，两份原测试按规则归属适配 |
| PR-07B | 已完成 | [#399](https://github.com/Vexushi1/mathmodel-skill/pull/399)；最终 head `b676feb41234d46bbf75cfc7094b9a45d4ccab34`；main `9d0eaa0934308ef8bfb70d84545d11cdb5c999ea` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47135491325)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47135498104)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47140036641) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47140036337) 全部通过。候选与 main 两套 Python 均各 3,140 项完整覆盖，3,132 成功、8 个原有跳过；逐项结果与合并文件树一致。五份模板 18,340 → 13,231 B，减少 5,109 B（27.86%）；正式正文同量减少，145 来源、213 片段保持，114 → 113 卷。39 个场景行为保持；P2/G1B 机理图场景预计初读各减 743 B，其余规则读量、项目读量及已有实际首块样本保持。独立复核与实际使用场景完成，耗时和证据见 PR |
| PR-06B | 已完成 | [#400](https://github.com/Vexushi1/mathmodel-skill/pull/400)；最终 head `77dfd3eb3818e9c403267352c6bbc3a35b1ac7f9`；main `af34007ed517c25c86cc362c3cdc445ef340c490` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47169213520)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47169218097)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47175536125) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47175536113) 全部通过；候选与 main 两版 Python 各 3,163 个唯一 ID，3,155 成功、8 个原有跳过；旧 3,140 项保留，新增 23 项成功，合并文件树一致。39 个对照场景通过，项目读量及已有首块样本保持，具体规则读量和耗时见 PR。共享事实集中登记、旧表和逐问实现兼容；维护版本 11.6.0。正文增加 1,964 B，包装增加 100 B，145 来源、113 卷保持，213 → 214 片段；本批减少项目重复登记 |
| PR-08A | 已完成 | [#401](https://github.com/Vexushi1/mathmodel-skill/pull/401)；最终 head `751dd76032c2cda6dcbbbddec20a5df0320827c3`；main `838aab412010271ea11111818c14ff42627013cc` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47188425642)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47188425996)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47193752336) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47193753031) 全部通过；候选与 main 两版 Python 各 3,164 个唯一 ID，3,156 成功、8 个原有跳过，旧 3,163 项保留。39 个对照场景通过，五类审稿实际取得完整 Protocol 及 §13，合并文件树一致。11 份规则源净减 17,817 B；正式正文净减 17,967 B，145 来源、214 片段保持，113 → 111 卷。Word 新增完整性读取后初读净减 283 B，其他规则读量、独立语义复核和运行成本见 PR；维护版本 11.6.1 |
| PR-11 | 已完成 | [#402](https://github.com/Vexushi1/mathmodel-skill/pull/402)；最终 head `983268e3f626a6f550e9391d59d2b35e950a7145`；main `5d09dcf5993de27e505472e9cc1eeed79df183d0` | [最终 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47212670483)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47212676054)、[main CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47217504386) 及 [main 生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47217504455) 全部通过；候选与 main 两版 Python 各 3,166 个唯一 ID，3,158 成功、8 个原有跳过，旧项保留，合并文件树一致。六份规则源净减 15,287 B，正式正文净减 13,968 B；145 来源保持，214 → 212 片段、111 → 110 卷。两版审稿、MATLAB、草审与终审共 20 条实际读取路线完整；39 场景预计初读 8 项减少、18 项保持、13 项因补齐原文增加，项目读量保持。独立语义复核、实际读取量和运行成本见 PR；维护版本 11.6.2 |
| PR-02 | 已完成 | [#403](https://github.com/Vexushi1/mathmodel-skill/pull/403)，候选 `40f9cc09fac8efae2a9c84fc0a5dd0480b400e23`，main `110c26be9a513b651bc17496c67b383c21fc1d3a` | [候选 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47228065083)、[Optimization](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47228069516)、[主线 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47232841409) 和[主线生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47232841423)通过。两版 Python 各 3,168 项，3,160 项通过，8 项沿用原跳过。十种主张推导运算合并为五组，Schema 和正式正文各省 3,340 B，70 种结构和 26 个真实消费者场景结果一致。145 来源，211 片段，110 卷。维护版本 11.6.3。同机对照旧版均值 127.127 秒，新版 128.610 秒，增加 1.17%，两对变化方向相反。[同机耗时对照](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47293623419) |
| PR-08B | 已完成 | [#405](https://github.com/Vexushi1/mathmodel-skill/pull/405)，候选 `ba4f0a5fe284f4c02e147fdde2bd67b7998c3885`，main `fce98e2f536efb03518e75a73dd74d24b8990b79` | [候选 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47304079768)、[读取实测](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47304085811)、[主线 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47307998320) 和[主线生成检查](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47307998322)通过。候选与主线两版 Windows Python 各 3,170 项，3,162 项通过，8 项沿用原跳过。39 个原有场景和 3 个排版场景通过。已有证明排版的规则正文从 219,900 B 减至 160,269 B（−27.12%），分步算法和伪代码各从 225,915 B 减至 167,081 B（−26.04%）。三例各自的项目读量与基线相同，均无整文件回退。独立审阅沿用完整规则。 |

16 批完成后，正式通读正文由 1,337,823 B 减至 1,196,366 B，累计减少 141,457 B（10.57%）。最后一批补齐按动作读取的条件和条款，正式通读正文比上一批增加 2,975 B。来源保持 145 个，片段由 221 减至 211，分卷由 124 减至 110。含卷头共 1,222,102 B，比 v11.5.0 少 142,513 B（10.44%）。

## 来源

源码链接均固定在本计划基线；实施时同时读取当前 main 的适用原文。

[release]: https://github.com/Vexushi1/mathmodel-skill/releases/tag/v11.5.0
[pr388]: https://github.com/Vexushi1/mathmodel-skill/pull/388
[main-ci]: https://github.com/Vexushi1/mathmodel-skill/actions/runs/46802944433
[corpus]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/full_reading/manifest.json
[governance]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/SKILL_CHANGE_GOVERNANCE.md
[bootstrap]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/bootstrap.yaml
[policy]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/hsk_core_policy.md
[reading]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/scripts/reading_plan.py
[router]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/workflow_router.yaml
[receipt]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/scripts/review_receipt_consumption.py
[approval]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/model_approval_contract.yaml
[writing]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/writing_runtime_contract.yaml
[workbook-validator]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/templates/code/hsk_pipeline/workbook_validation.py
[figure-parser]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/scripts/claim_figure.py
[reading-comparison]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/tests/current_reading_behavior.py
[manifest]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/module_manifest.yaml
[source-registry]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/rule_corpus_sources.yaml
[generation]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/scripts/generate_indexes.py
[framework-instantiation]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/scripts/instantiate_model_paper_framework.py
[corpus-builder]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/scripts/rule_corpus.py
[review-sources]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/core/review_receipt_contract.yaml
[body-reader]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/scripts/read_stage.py
[compatibility-reference]: https://github.com/Vexushi1/mathmodel-skill/blob/ef4ecb87a23f251af12cf06ce79f9dd910bfc3a6/tests/g1a_current_behavior.py
