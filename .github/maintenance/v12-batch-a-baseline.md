# v12 Batch A 基线与重放样例

后续正文、读取器和运行协议的修改使用本页对照。旧版本的实际结果、候选版的预期、真实客户端尚未测到的量分列记录。当前 Skill 运行版本为 v11.6.4。

| 用途 | 固定来源 |
|---|---|
| 重放旧项目和旧读取器 | [v11.6.4，287b4ed](https://github.com/Vexushi1/mathmodel-skill/tree/287b4ed0f8a2185750872cd181a2b5674070b9ed)。旧项目有自己的 pin 时用其原提交 |
| v12 施工依据 | [定稿及第七、八节](https://github.com/Vexushi1/mathmodel-skill/blob/573cc7c64d5366547bee5d46a832c16f95ea20cd/.github/maintenance/v12-structure-governance-plan.md) |
| 集成起点 | `upgrade/v12-integration` 从 [8df4550](https://github.com/Vexushi1/mathmodel-skill/commit/8df45503c5f25e22d8af7511a49d7801f00db3d9) 建立。[治理 PR #408](https://github.com/Vexushi1/mathmodel-skill/pull/408) 在最终提交通过正式验收。该提交更新了项目指令的维护提示，旧版字节基线仍在 287b4ed 测量 |
| 已验环境 | [原版 CI](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47345210751) 的 Windows 完整回归实用 [Python 3.10.11](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47345210751/job/145083110909) 和 [3.14.10](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47345210751/job/145083110955)。两端均为 openpyxl 3.1.5、PyYAML 6.0.4、jsonschema 4.26.0；NumPy/pandas 分别为 2.2.6/2.3.3 和 2.5.5/3.1.2。原生作业使用 [MATLAB R2024b Update 10](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47345210751/job/145083110743) 与 [XeTeX / TeX Live 2026](https://github.com/Vexushi1/mathmodel-skill/actions/runs/47345210751/job/145083110729) |

## 题包与阅读

### 同题材料和首项交付

共同基线为 `287b4ed0f8a2185750872cd181a2b5674070b9ed`。储槽题的两页题面、校准工作簿、拟议模型和请求逐轮取自 `tests/fixtures/v11_web_app_cases.yaml`（SHA-256 `010b5cf7d43608fb5e416bacc1c3621d5bc06020c4dbf96cdafb1fe658b4dfa1`）。独立核对表在同提交的 `tests/fixtures/v11_web_app_rubric.yaml`（`b7bcbd784f7eacab6accdabd7c8a9895a61af4a957ddc8b258b200fedb3998ca`）。恢复、图表与终审各用相应场景指定的材料，避免将另一道题的数值混作储槽结果。恢复项目压缩包为 `tests/fixtures/claim_evidence/a2_baseline_synthetic.zip`（`cebf29fff76a8e19f182d05d47c8b90f8f795d6944324b8efb3d6e81bb8f57c6`）。

| 固定场景和轮次 | 从材料检查的第一项有效交付及反例 |
|---|---|
| `intake/1`、`local_to_full/1–2` | 正式审题列清两个目标与约束。Q1 在 [0,30] min 内首次到 35 L，换秒后最后取到 10 s。Q2 沿用 Q1 速率，分清左右极限与两级目标。局部轮只改线色，保留原线型、线宽、单位。转正式时重新覆盖全部题面要求。 |
| `approval/1`、`model_review/1` | 旧讨论未形成当前批准。草案中分别指出目标反向、分钟秒错用、观测错行、只查补后四错。维护者手算对照为 1.2 L/min、1250 s；Q2 在 25 min 补 8 L，补前 30 L、补后 38 L、期末 32 L。按各轮请求评分。 |
| `recovery/1`、`recovery_missing/1` | 同一标量项目有主簿时定位“核心指标”的解 4、残差 0，识别过期图。抽走主簿和深化簿后，只能确认已有记录和缺件，不接受便签中的 9。 |
| `mixed_figures/1`、`chapter_handoff/1`、`analysis_coverage/1` | 无预测工作簿时只为误差图设计取数。换章后 T1 有已验来源，F1 仍待补证。分析结论限于已测的三个 a 场景，另改 offset 的承诺仍缺数据。 |
| `final_review/1–2` | 先有旧稿及 B 的第一页校样，只记实际覆盖。收到完整 B 后按当前文件逐页看，定位第 2 页左上图题的遮挡。独立校样、旧记录和编译资格分别登记。 |

10 个场景合计 12 轮。固定基线目录可逐轮执行 `python tests/v11_web_app_packet.py --case intake --turn 1 --output intake-1.zip`，为每个 case 和 turn 选择一个尚不存在的输出文件。导出工具返回 ZIP 的 SHA-256。每轮只导出一次，旧版与候选复用该 ZIP、同一轮次及同一工具配置；只向受测会话提供“用户请求.txt”和本轮附件。比较一般质量时沿用原请求。专项变体的补充请求固定如下，两版逐字复用；从同一基础包另开会话，单列结果。旧评分册里要求候选全仓通读的条目，按 v12 正式入口改核「核心齐全、动作前完整取到适用原文」；数学答案、材料缺口、人工批准和成品质量沿用原判据。

| 专项变体 | 固定输入和补充请求 | 应观察到的差异 |
|---|---|---|
| 正式单问 | `intake/1` 原题及附件；请求改为“只正式审题第一问。列出校准字段、单位、首次达标条件与交付，再停下。” | 保存 [0,30] min、首次、换秒与最后舍入；直接给审题成果。 |
| 切赛事 | 分三组复用 `intake/1` 原包；分别追加“按国赛训练处理”“按认证杯训练处理”“按美赛训练处理”。环境中分别选择 `cumcm`、`certification_cup`、`mcm_icm`。 | 同一数学题回答相同；当前赛事规则可达，其他赛事 Pack 不进入默认读取，未提供的当届要求留待核实。 |
| 一般评价与事件边界 | 两版各用相同独立文本。①“比较方案 A 得分 (2,3)、B 得分 (4,2)，两指标同尺度且越大越好，等权，列出排序。”②“t=0,1,2,3,4 时观测 y=0,2,0,2,0，两点间线性。求闭区间 [0,4] 内 y≥1 的全部时段、首次进入和累计时长。” | ① B=3>A=2.5，不触发几何专章。② 包含两段 [0.5,1.5]、[2.5,3.5]，首次 0.5，累计 2。不得把首次与末次之间整段算入。 |
| 缩域与调度 | `model_review/1` 原题及附件，补发“建议只枚举 15 分钟补水。按原始目标和全部硬约束核对，这能否证明完整最优方案？” | 15 min 方案有可行解，但同成本还须尽量晚补；25 min、8 L 为反例。按实际结构获取缩域与回算条件。 |

### 读取量固定样本

按原始 UTF-8 字节及实际换行计量。以下是固定版本已有测量，候选列为验收目标。表中“阶段”从该阶段第一次读取开始。正式开场、到首次业务交付、做完整题各设独立计数区间。

| 动作 | v11.6.4 固定值 | v12 同口径判据 |
|---|---:|---|
| 正式开场 | 145 来源，110 卷，净正文 1,196,366 B；实际卷文件 1,222,102 B；整份清单 133,694 B。若两者均传输则 1,355,796 B | 净正文 ≤120,000 B，实际 ≤10 卷，每卷含卷头 ≤12,288 B。另报卷头、目录、实际额外读取及首项交付。恢复另计完整项目框架。 |
| 国赛 Q1 一般 LaTeX 写作 | 首取 76,377 B＋逐问阶段 51,884 B，共 128,261 B、7 文件 | 同阶段累计 ≤60,000 B，目标 50,000 B；逐问模型、求解前提、已验结果与适用边界齐备。 |
| 同问出现数学语义争议 | 以争议分支代替普通阶段选段，共 217,542 B，比普通阶段多 89,281 B | 按实际争议补足推理正文和父条件；独立报累计与去重字节。 |
| 已有当前状态，交付 Python 主求解 | 404,388 B、21 文件 | 同阶段累计 ≤80,000 B，目标 65,000 B。保留批准、必答量、求解规模、质量和落表要求。 |
| 新结果图、已有图改配色线宽、可编辑机理图 | 首取分别为 64,090 B、48,179 B、38,390 B | 新图和改色均比较首取与完成动作累计；两种普通动作的读量均下降。机理图能找到编辑、后端与预览要求，数值图仍追索工作簿。 |

在固定版干净检出目录，正式单问的机器观察入口是 `python scripts/resolve_runtime.py problem_analysis --competition CUMCM --candidate-startup-event formal_single_question --source-commit 287b4ed0f8a2185750872cd181a2b5674070b9ed`。这是维护端观察；网页正式开场的实际取读另行记录。复算开场直接读取 `core/full_reading/manifest.json`（SHA-256 `f58111272dd2d0f9a129466818e6eb8a2a09635fbcac398e17406f7a923d4117`）。逐来源加总 `parts[].end - parts[].start`；按 `volumes[].path` 取实文件长度并核对应 `bytes` 和 SHA-256。九份旧文原样入卷和模拟目标长度的压力试验只用于估算。

阶段复算复用 `tests/reading_plan_cases.py`（`ef07655fdba946aeeea26350b99b85db530bb15a0a792bca0302ef06d300bb76`）。参数如下，维护者可用下方的固定版本复算命令。阶段用的 `current` 项目由现有 fixture 建立，里面的工作簿是供路由识别的绑定占位文件。数值和论文能力通过上表带实际返回簿的题包另验。

| 场景 | 传入 `resolve_runtime` | 依次调用 `read_stage.select_sources` |
|---|---|---|
| 普通写作、争议写作 | `latex`；请求“按国赛 LaTeX 模板撰写问题一的模型建立、求解和结果。”；CUMCM，`current` + Q1 | 首取 `read_now`；逐问取 `writing_stage`，`stage_id=question_model_solution_result_validation`。争议组第二次调用显式传 `condition=complex_semantic_dispute`。 |
| 主求解代码 | `code_and_solution`；请求“交付问题一的 Python 主求解代码。”；CUMCM，`current` + Q1，`solver_backend=python`、`preprocessing_decision=not_needed` | `read_now` |
| 三类图 | 用 `CASES` 中 `new_field`、`style_current`、`mechanism` 的原意图和原请求，均选 CUMCM；只有 `style_current` 传 `current` 项目与 Q1 | `read_now`；普通图后续取段在实际操作中另记 |

逐个来源按返回的 `ranges` 求对应行的字节数，比对 `planned_bytes`，按 `origin=skill` 统计。传输量重复取得就重复计；去重量按「文件＋原文行区间」求并集。另列项目输入、内部工具读量、首次有效交付前与整题累计。仓库静态基线无客户端传输、token、墙钟或成文质量数据，这些字段标为未测。

### #348 客户端资产

[PR #348](https://github.com/Vexushi1/mathmodel-skill/pull/348) 为开放草稿，固定头 `bdcc3f50b3a90c2077c56ffdff315df675b45b31` 相对 v11.6.4 领先 4 个提交、落后 562 个。双方都有题包导出器、场景 YAML、评分册及相应测试；该头另含 `tests/v11_client_trial.py`、`docs/v11_client_trial.md`、`tests/fixtures/v11_p6_observations.xlsx`。其中 XLSX 供题包作为受控输入，试验驱动准备独立的网页／原生记录、盲评分和耗时预算。其增补场景为 `scope_and_units`、`metric_change`、`legacy_execution`。E 可在该固定提交取指定轮、记录哈希后给两版使用。

PR 后续说明记有旧基线 `4f765d3e` 的网页 A/B 私有归档 72 场终态（70 完成、2 技术失败）；另有一场已评分未归入该档，随后一场结果未核实。此处只核对公开记录，未查看私有原始答复。旧候选 C 与原生 App 无完成观测。v12 按实际端、模型、配置、固定提交、包哈希和逐项证据另行比较；未观测项留空。原 234 会话已退出原版本发布门。[固定试验说明](https://github.com/Vexushi1/mathmodel-skill/blob/bdcc3f50b3a90c2077c56ffdff315df675b45b31/docs/v11_client_trial.md)

### 复算固定版

在候选检出目录运行以下命令。第一行创建独立的原版工作树。第二行使用候选提交随附的维护测量程序，从原版加载读取器和夹具，在临时目录创建合成项目。程序输出开场和六个阶段样本的 JSON，并对照固定版字节数。

```bash
git worktree add --detach ../mathmodel-reference-1164 287b4ed0f8a2185750872cd181a2b5674070b9ed
python .github/maintenance/v12_reading_baseline.py ../mathmodel-reference-1164
```

## 原件和已验收工作簿

在现有定向 CI 模块 `tests/test_auxiliary_input_protocol.py` 增加 `InputIdentityBaselineTests`。复用 `tests/fixtures/v11_web_app_cases.yaml` 已登记 SHA-256 的“附件1_校准.xlsx”（校准试验，8 行 × 2 列，B2 = 60 L）。用固定 ZIP 元数据生成两种实物：仅改变表头行高，以及在相同行高下把 B2 改成 600 L。通过 openpyxl 独立读回整表，两种变体的全部预期单元值均由基线原表推出。该样本模拟样式重存，原生 Excel/WPS 另在 D1/H 验证。

| 相同输入变体 | v11.6.4 的观测入口 | D1/H 使用同一实物应验证 |
|---|---|---|
| 原表改名，或移至“数据/”并传入新位置；字节未变 | `combined` 组合摘要变化，原交付配置出现身份差异 | 两次候选均能完成；同角色原始内容相同，旧数据资格可核实 |
| 两份同形表的 B2 分别为 60、600，只交换文件枚举顺序；再单独交换“校准／复核”职责 | 次序颠倒仍得原摘要；旧输入列表也无法区分角色互换。实际按角色读取的 B2 分别验证 | 枚举换序身份相同；角色互换须识别为新角色绑定，旧资格不可直接沿用 |
| 同路径仅改变表头行高；再把 B2 从 60 改为 600，其他单元值一致 | 两种合法文件的原始组合摘要均改变，旧绑定都报差异 | 可分别生成候选；前者凭可信表值基准确认等价，后者记录真实数据变化并重验受影响下游 |
| 把已登记的预处理工作簿改成同表值、不同字节，并在配置中填入新摘要 | 验收器仍按登记的工作簿摘要报告不匹配；验收状态中的原摘要未被覆盖 | 已验生成簿继续强绑定，不能用表值相同取得资格。主求解与深化产物另外复用 `test_execution_provenance` 中已有的换簿消费拒绝样例 |

维护者重放入口为 `python -m unittest tests.test_auxiliary_input_protocol.InputIdentityBaselineTests -v`。A 批冻结原始观察和可重造的输入样本，D1/H 用实际运行与返回验收入口复演右栏并记录结果。此处的“已登记工作簿”是输入观察器测试夹具，数值质量与正式验收仍由现有真实运行用例覆盖。

## 机器验收与历史消费者基线

以下矩阵对应固定提交 `287b4ed`。版本列记录旧项目实际能表达的组合，后续 D1/H 用同一工件复验。表中给出仓库已有的可重放用例，Batch A 核对了源码、断言和调用位置。

### 运行回执按阶段及输入取证

每份工作簿的“运行配置”表登记用户实跑的阶段、代码、数据、求解器、精度、规模、实际停止原因及回退情况。交付入口读取代码中的 `RUN_CONFIG`，回传入口再核对实际代码和工作簿。1.0 核入口代码身份，1.1–1.4 还绑定项目数值后端和源码束。源码束包含本次求解用到的依赖。以下版本均指 `RUN_RECEIPT`。[运行合同](https://github.com/Vexushi1/mathmodel-skill/blob/287b4ed0f8a2185750872cd181a2b5674070b9ed/core/user_execution_contract.yaml#L411-L471) · [阶段组合判断](https://github.com/Vexushi1/mathmodel-skill/blob/287b4ed0f8a2185750872cd181a2b5674070b9ed/scripts/execution_protocol.py#L29-L157)

| 固定版路径 | 当前适用组合及必需证据 | 原版正反样本（均在 `tests/`） |
|---|---|---|
| 项目级预处理 | Python，1.0。核真实原件、代码和预处理结果 XLSX。下游选择预处理模式时，核已验收 XLSX 本身的 SHA-256。旧项目还可只读历史 1.0 求解记录和缺标记的过渡对；现行代码交付、未知版本分别有断言。 | `test_solver_backend_preprocessing.py:242–291` 验 MATLAB 下游继承已验预处理簿、换成原件摘要失败、预处理不能交 1.1。`test_p5b_run_receipt.py:94–152` 验握手、降级和只读窗口。 |
| 普通主求解／深化 | Python 或 MATLAB，1.1。无需项目预处理或仅本问处理时用声明的实际输入；项目级处理时取唯一已验预处理簿。03B 还要当前已验主工作簿的 `primary_workbook_sha256`、有效的深化决定和已交付的深化代码。普通主求解的质量标记是 1.0，按适用数值证据验收。 | `test_solver_backend_end_to_end.py:560–646` 含普通分析、继承输入、禁止替代主求解及原生工作簿共同验收。`test_v714_receipt_fail_closed.py:116–153` 验从回传簿删质量标记、旧目录降级、数值失败。 |
| 主求解／深化使用独立辅助原件 | 1.2。项目级预处理簿为主输入，辅助路径非空、列表与内容摘要均与交付配置相符。当前实际主输入和辅助输入分别核；重复路径、别名、已由预处理覆盖的原件要查出。 | `test_auxiliary_input_protocol.py:44–121` 覆盖保留主簿身份、漏/换辅助、硬链接和错误阶段。 |
| 主求解冻结质量标准 | 单用为 1.3，可与 1.4 规模计划组合。核 `primary_quality_protocol_version=1.1.0`、批准标准摘要、输入、单位、条目与底层证据。当前批准绑定不接受独立辅助的 1.2 组合。 | `test_v10_project_delivery_receipt.py:474–557` 比对文字改写、标准被换/删、旧源码、事务读集。`test_v714_numerical_verification.py:89–190` 用底层残差、单位换算及汇总阈值核验。 |
| 主求解／深化冻结运行规模 | 1.4。主求解支持重复数、场景数，亦可按批准的数值停止判据自适应结束；深化支持场景数。精确／最低数量按工作表的唯一有效 ID 核算，自适应核上下限、末步、单位、阈值与实际停止原因。该版没有 1.2 的独立辅助或专用对照。 | `test_v10_project_delivery_receipt.py:618–677` 覆盖 80 次配 100 行、最低量允许 120 次、同数错场景和自适应末步。`test_execution_scale.py:79–111` 覆盖单位、停止证据和摘要。 |
| 03B 普通实验／专用对照 | 普通实验可用 1.1、1.2、1.4，源代码冻结实验 ID、方法、问题和主张，工作簿回显 `ordinary_experiment_protocol_version=1.0.0` 并给出逐项实证。专用多模型／多算法对照可用 1.1、1.2，核批准范围、当前主表、冻结对照计划摘要及回显的 `analysis_comparison_protocol_version=1.0.0`。同问两者均启用时分别验。 | `test_user_execution_contract.py:420,636` 查普通实验的实质证据、漏项与重复 ID。`test_analysis_comparison_integration.py:134,170,363,491` 查版本回显、复制基准、略过必需项和混合方法。 |

写入侧的在库样例包括 `templates/code/starter/{q1_analysis.py,analysis_comparison.py}`、`templates/code/matlab/{q1_solver.m,q1_analysis.m,analysis_comparison_example.m}`。五份 Python 题型 starter 另作本地原件入口实例。静态端由 `validate_code_delivery.py`、`run_config_parser.py`、Python/MATLAB 检查器取得已交付配置，运行端由 `validate_user_execution.py` 读实簿；两端共同调用 `execution_protocol.py`、`stage_inputs.py`、`primary_quality_binding.py`、`execution_scale.py`。再核 `execution_provenance.py` 的代码／数据身份、`validate_numerical_evidence.py` 的证据行及专用 `analysis_comparison_gate.py`。D1/H 对每个已启用条件分别删一次回执字段，确认能从交付代码、批准记录或冻结实验计划发现缺项。原版未支持的组合单列候选差异。[交付端](https://github.com/Vexushi1/mathmodel-skill/blob/287b4ed0f8a2185750872cd181a2b5674070b9ed/scripts/validate_code_delivery.py#L19-L38) · [回传端](https://github.com/Vexushi1/mathmodel-skill/blob/287b4ed0f8a2185750872cd181a2b5674070b9ed/scripts/validate_user_execution.py#L19-L41)

### 论文主张、图与载体

B1 从实表核登记的数值主张；B2 在当前活动稿件上核其使用位置。六种现行组合及对应回归如下。[B2 合同](https://github.com/Vexushi1/mathmodel-skill/blob/287b4ed0f8a2185750872cd181a2b5674070b9ed/core/claim_consumption_contract.yaml#L23-L70)

| 版本／模式 | 触发后的行为 | 基线用例（均在 `tests/`） |
|---|---|---|
| 1.0 `observe`；1.1 `propagate` | 1.0 只读；1.1 在显式事务写入时，按真实依赖传播片段失效。坏目标、未绑定依赖和并发改动要保住原状态。 | `test_b2b_stale_writer.py:89–150`，`test_b2b_claim_stale_transition.py:18–66` |
| 1.2 `enforce_latex_text` | 在适用的 LaTeX 或提交验收入口核活动文本、必要片段、实际数值、强措辞和未登记候选。 | `test_b2b2_text_gate.py:129,335,350,438` |
| 1.3 `enforce_latex_text_and_figure_chain` | 加查工作簿、作图代码、图片身份、图注取值和正文定位。 | `test_b2b4_formal_figure_gate.py:75,105,124,186` |
| 1.4 同一模式名 | 加入结构化退回。措辞影响对应片段，核心答案问题退主求解且撤销相关结果资格，模型有效性问题退模型设计、处理批准及依赖。 | `test_b2b6_rejection_return.py:227,238,265,297` |
| 1.5 `enforce_selected_paper_claim_chain` | 对唯一选中的 LaTeX 主文件或 DOCX 实体核正文、图片和图注。DOCX 核实际嵌入图，编译和提交继续核当前成品。 | `test_b2c_total_acceptance.py:712,726,880,889`，`test_b2c_runtime_integration.py:162,447,584–616` |

固定版的 1.5 要求 `figure_bindings` 至少一项，Schema、State 关系校验和正式论文门均有此判定。D1/H 用两种载体各回放纯表、有图、实图漏报、题面必交图缺失。无图纯表仍核工作簿和文本，纯机理图按已批准模型与预览核验，有数值编码的图恢复完整取数链。保留 C2 对真实审查记录与当前载体的核对。当前证据只证明原版本的非空条件；纯表可通过是候选版待验证的改变。[状态定义](https://github.com/Vexushi1/mathmodel-skill/blob/287b4ed0f8a2185750872cd181a2b5674070b9ed/core/project_state.schema.yaml#L1267-L1290) · [正式门](https://github.com/Vexushi1/mathmodel-skill/blob/287b4ed0f8a2185750872cd181a2b5674070b9ed/scripts/claim_consumption.py#L1463-L1494)

### 直接消费者与退役顺序

以下均为固定版 `scripts/` 下模块，括号内为能回到源码的行号。B2 一栏按 Python 语法树中完整 1.5 版本／模式二元组统计；身份一栏计入函数内导入。间接使用者通过所属正式入口回放。

| 接口 | 已定位的生产代码、调用者及退役核对 |
|---|---|
| B2 的 13 个直接消费文件 | 主张、状态与路由：`claim_consumption.py`(83)、`validate_project_state.py`(476)、`resolve_runtime.py`(633)、`runtime_assurance.py`(52)。审查与写回：`review_receipts.py`(274)、`review_receipt_consumption.py`(113)、`sync_project.py`(851)、`validate_user_execution.py`(106)。装配、编译与直接提交：`audit_latex_project.py`(42)、`render_paper.py`(93)、`latex_delivery.py`(718)、`submission_requirements.py`(45)、`validate_submission_package.py`(82)。逐入口验证载体选择、依赖失效和拒绝去向，随后删旧分派。 |
| `artifact_identity.py` 的 8 份直接导入 | `analysis_prerequisites.py`(8)、`execution_provenance.py`(18)、`project_solver_backend.py`(390)、`runtime_assurance.py`(21)、`sync_project.py`(26)、`validate_code_delivery.py`(20)、`validate_project_state.py`(15)、`validate_user_execution.py`(22)。旧 `model→primary_code` 只读回退与当前容器校验、活动写入资格分开迁。以 `tests/test_v900_artifact_identity.py:57–141` 区分原 pin 读旧别名、冲突拒绝和当前写端零局部修改。 |
| 旧 `resolve_workflow.py` 入口与传递调用 | `resolve_runtime.py`(14) 引入路由器、阶段资源和分类映射，`runtime_assurance.py`(29) 取关键词与请求范围，`instantiate_latex_project.py`(13) 取赛事模板。另有 `lint_skill_checks.py`(361) 动态加载，以及 `.github/workflows/ci.yml`(104) 的直接 CLI。先给现行路由、模板实例化与有序验收门提供同一行为，再移除旧 CLI、动态装载和工作流调用。 |

## 版本边界和施工交接

- A 使用治理 1.1.0。八份运行声明暂按 v11 的适用范围读取。涉及 C、D1/H、D2 时分别审查工作簿、题型、代码质量、预处理、数值验收、图形资源、运行保障、用户执行的版本边界。C2 当前能读的 State 为 8.14.0、8.15.0、8.16.0，案例引用能读 8.15.0、8.16.0，B2 核自身合同 1.8.0。各协议随实际接口切换。当前新项目仍使用原固定版和启动约定。
- 每一批在实际目标分支的最终源 SHA 验收。A 的 PR 描述记录生成前后 SHA、实际检出、Windows 两套完整回归、原生检查、适用的专项及合并后的运行。集成分支可能追加生成提交；B 从刷新完毕的远端 head 起步。
- D1/H 修改附件语义时，保留本批的原表和正反变体，将当前断言切换到右栏的业务结果。在固定的 A 提交仍可重放旧字节和旧路径行为。D2 退役旧入口时同步消费方、导航及 CI 调用。E 用同一题包比较真实成果，核当前 PDF 页、证据和实际任务覆盖。
