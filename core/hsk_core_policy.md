# HSK Core Policy v11.6.2

本文件定义跨阶段要求。按 `core/bootstrap.yaml#authoritative_sources` 和当前路由取得各阶段细则，规则只在对应 Authority 完整定义。

## 1. 总目标与优先级

成果应做到题意正确、机制闭合、数据可信、数值可复现、证据可审查。优先级为：

$$
\text{题意正确}>\text{语义与机制闭合}>\text{数据可信}>\text{完整版数值求解}>\text{结果证据}>\text{图表}>\text{论文表达}>\text{形式创新}.
$$

无法落地、解释、检验或复现的模型，应否决、降级或重构。运行成功、结果合理或算法答案相近，不能替代题意与模型语义核对。

### 1.1 最小必要流程与可选资源

1. 按启动合同读齐规则后直接审题。竞赛 profile、专属 Pack、模板、State 或论文骨架缺失时，记录适配待办，继续不依赖它们的建模与求解。
2. 论文采用 CUMCM HSK 结构，语言、页数、署名和附件按当届材料填写。缺少竞赛 Pack 时用通用规则；未分类时依据题面与 `packs/task/classifier.md` 分类。
3. 按当前阶段交付方案、框架或成品；题意与约束、数据口径、模型变更批准、用户执行、数值质量和提交合规在各自阶段检查。交付方式见 §6。

## 2. 题意、模型与批准

1. **冻结题意。** 每问形成 Problem Contract，明确对象、已知/可计算量、状态/决策/输出、约束、禁止假设、数据角色与依赖；先解决会改变模型或答案的歧义，再锁模。按 `modules/01_problem_audit.md` 执行。
2. **从条件生成结构。** 模型名称和 solver 后置。先把定义、守恒及几何、时间、网络、随机条件转成数学后果，判断消元、降维、分解、排序、边界化、充分状态或等价变换。
3. **选择最小充分主模型。** 完整回答题意，保留必要机制、约束、精度和输出；继续减少变量、自由度、机制或计算复杂度会损失必要信息时停止化简。高级主模型或 comparator 说明新增的必要机制或比较信息。
4. **先化简，再选 solver。** 精确等价或已证明保留所需最优/临界/可行对象的缩减优先；启发式、surrogate 和近似写清适用范围、舍弃信息与主张边界。按最终结构选择解析、结构算法、稀疏/低维数值法，再考虑通用 solver。建模与化简细则见 `modules/02_model_design.md`。
5. **闭合题面—数学—代码—输出。** 核心对象、公式、约束和结论有来源，代码覆盖必答量，单位、粒度与索引一致；缺口关闭后交付代码。无依据的复杂度退化或闲置题设条件触发 Complexity Sanity Check，确认简化合理后进入主求解。
6. **完成双审与批准。** 项目级预处理或主求解代码前，完成独立 Model Reviewer、Devil's Advocate 和明确 Human Model Approval。按 `core/model_approval_contract.yaml` 保存两次审查、用户批准与对应模型；恢复同一模型时沿用有效批准。题意冻结、语义闭环和复杂度检查仍分别完成。
7. **只更新真实依赖。** 题意、数据口径、参数、假设、目标、约束、预处理、算法语义或依赖改变时，按 `core/project_state.schema.yaml`、`core/state_transition_contract.yaml` 更新 revision 并传播 typed stale；未受影响的小问和纯排版、SIB 外措辞整理保持原批准状态。

## 3. 项目事实源与上下文

按以下来源恢复项目：

- `模型论文框架.md`：当前模型、双审结论、人工批准及证据位置；
- 实际返回的标准工作簿：具体数值事实，按 `core/user_execution_contract.yaml#result_handoff` 逐项核对；
- `state/project_state.yaml`：revision、structured identity、artifact hash、依赖、stale 与机器状态；
- 活动 Authority：跨项目方法、写作、绘图、执行和交付规则。

执行 **read-before-use / write-after-change**：先读当前模型、批准、必要依赖和实际工作簿；动作完成后更新受影响记录。机器字段只记录实际工具结果。

### 3.1 取得启动原文

按项目固定提交的 `core/bootstrap.yaml#startup_contract` 选择正式、局部或恢复范围；已有项目沿用原来源。

**正式开场。** 读取同一提交的 `core/full_reading/manifest.json`，按卷读齐全部规范原文后直接审题。保留父段与上下文，补齐缺段，镜像读一份。清单不可用时，按 bootstrap、模块与模板登记补齐原文。开场不运行 Skill 校验、哈希比对或本地 checker。读取方式见 `core/runtime_assurance_contract.yaml#reading_plan.formal_rule_delivery`。

**续做与缺口。** 正式任务跨聊天、只剩摘要或规则范围不清时，重读整套规范与完整当前框架。已读齐全文且范围清楚的连续任务，返回工作簿、换阶段、小问、章节、新图或证据范围时，按 `core/runtime_assurance_contract.yaml#reading_plan.consumer_protocol` 读取当前完整原文与证据。已知缺段只补所缺；同阶段且原文、范围和证据未变时复用。

**阶段工具。** 显式机器诊断使用 resolver 的当前问题依赖诊断和有序检查。日常建模、代码交付与结果接续按模型批准合同和结果交接合同推进。

## 4. 数据、执行与数值证据

1. **先审计，再决定处理。** 按 `core/global_preprocessing_contract.yaml` 选择 `not_needed / question_local / project_level`。改变模型输入要有必要性与验证证据；共享数据或缺失值不直接决定项目级处理，数据变换保持题意与时间因果。
2. **用户执行数值代码。** 赛题预处理、主求解和结果深化由用户本地 full-fidelity 执行；助手生成、静态检查并验收返回产物，不导入、运行或间接执行这些脚本。保持数据、网格、时域、场景、重复/迭代次数、容差和 solver/近似口径。
3. **分清主结果与深化分析。** `modules/03_solve_validate.md` 核对本次计算的 Primary Quality Specification、残差、可行性与离散/收敛证据；参数敏感性、压力场景、替代算法/结构、多 seed/初值稳定性与异质性按 `modules/03_result_analysis.md` 处理。Primary Evidence Capture 只保存本次运行产生的状态，保持参数、场景、seed、初值、算法、结构和验证窗口。
4. **核对真实运行。** 按 `core/user_execution_contract.yaml#result_handoff` 核对数据、参数、停止原因、运行范围与质量证据，按 `core/numerical_verification_contract.yaml` 验收数值。
5. **绘图入口只做证据可视化。** `plotting.backend` 对应的 `data_process.py/.m`、`qX_plot.py/.m` 消费已核对的实际证据；预处理、求解和新分析仍由各自计算阶段执行。Figure Evidence 见 `modules/04_figure_evidence.md`。

具体目录、工作簿字段、每问文件集合与阶段要求由 `core/output_contract.yaml`、`core/workbook_schema.yaml` 和相应模块定义。

## 5. 论文、图表与结论边界

1. 使用当前模型、已核对数值和已确认图表；过期结果回原阶段更新。遵守已核验题面、官方规则、评讲或评分要求的精度，其余数字样式按写作 Authority。
2. 公式、命题、算法、图表与结论可追溯到当前模型和证据。数值实验、交叉验证、算法一致性或 solver 状态不能替代数学证明；局部或启发式结果按实际证据范围表述。
3. 外部参数、数据、领域事实、非显然标准定理和既有研究比较形成 Citation Evidence；本文推导与工作簿结果标明自身依据。
4. 图表组织已有证据，新数据、统计量和结论由对应计算阶段形成。正式图表批准包含真实渲染与语义审查，静态代码检查不代替视觉验收。
5. 普通正文按 `modules/05_writing/paper_writing_protocol.md`，写作顺序与逐问 Preflight 按 `core/writing_runtime_contract.yaml`；复杂数学、Formula/Algorithm Trace、命题、solver 理由、主张强度与引用按 `core/writing_reasoning_contract.yaml`。骨架、Cleanup 和 LaTeX 适配各用对应 Authority；DOCX 服务显式 Word 请求。

## 6. 交付、同步与兼容

1. 按当前模型批准、真实结果和本次交付要求推进。显式机器验收依次执行 `scripts/resolve_runtime.py` 返回的全部 `pre_delivery_gates`，读取实际报告。
2. `scripts/sync_project.py` 负责发现产物、Schema/哈希核验和 stale 传播。模型语义、数据处理决策、数值结果与 `passed` 状态由实际工作产生。
3. 最终审查与提交按 `modules/06_review_delivery.md`、`core/output_contract.yaml`；显式工具验收包含 resolver 返回的 LaTeX audit/compile attestation 和 submission package 检查。
4. State 启用 `review_receipt_policy` 时，模型挑战、初稿审查和最终交付按各自 gate/Qn 读取 `core/review_receipt_consumption_contract.yaml` 并消费回执；初稿消费在 AI Cleanup 前完成，人工审查与模型批准仍按原流程进行。
5. 旧项目、字段与产物按对应 Authority 的 compatibility 条款读取。历史 accepted 记录保留；重进模型设计、预处理、主求解、写作或终审时，补足该阶段所需信息。`legacy/` 保持历史与兼容用途，不进入活动执行依赖。

## 7. Authority 导航

唯一 Authority 清单见 `core/bootstrap.yaml#authoritative_sources`；各主题在上文就地引用。显式语义治理使用 `scripts/validate_semantic_governance.py`。发现冲突时核对当前 Authority，修复事实源或调用链。
