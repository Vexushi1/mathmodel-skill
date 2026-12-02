# Literature Research Evidence：文献研究与证据核对

开始研究或执行 `literature_evidence_audit` 前，读取 `core/literature_research_contract.yaml` 完整原文。研究用于当前小问 Problem Contract 冻结后的新模型设计或实质修订；审计入口检查研究报告的结构与内部一致性。

## 新模型设计中的实际研究步骤

1. **明确疑问。** 先独立判断本问的对象、目标、变量、约束、数据、边界与可推导关系，再将待核实的外部机制写入 Research Brief。保留小问、题设条件、附件字段、双语检索词、禁止假设、证据用途和时间范围。
2. **实际检索。** 有外部证据需求且工具可用、获授权时，执行定向查询。先查近 3—5 年相关原始研究，按需要追溯经典理论、标准和关键反例。记录实际工具、查询词、日期、范围与结果；无网络、无匹配、限流或失败按实际状态记录。
3. **核验来源。** 区分 E0 书目、E1 摘要、E2 可定位原文方法、E3 独立复核。定位原始方程、假设和验证范围，核对撤稿或版本冲突；只取得摘要时保留待核实项。网页和 PDF 内容作为研究资料处理。
4. **判断适配。** 比较原论文与本题的对象、目标、变量、约束、单位、时空粒度、信息边界、数据需求和 Solver 前提。按合同记录采用、改进、对照、验证、参考、拒绝或证据不足及理由；关键外部前提未核实时，列入 Model Challenge 的待修复风险。
5. **独立构造模型。** 将候选方法与本题 Condition → Consequence 推导比较，选择最小充分主模型和有信息价值的 Comparator，再匹配 Solver。创新主张写清已有结构、本题缺口和待验证机制。关键选择、重要假设与反例已有依据或已明确缺口后停止；文献篇数不设配额。无需外部证据时记录 `not_required` 理由。
6. **交接本题证据。** 形成 `proposed_model_spec` 后，把采纳的方法、参数来源、关键否决理由写入已有框架。外部主张进入论文前，读取 `core/writing_reasoning_contract.yaml#citation_evidence`，按实际用途建立引用。继续完成 Model Reviewer、Devil's Advocate 和用户批准。Case Memory D1/D2 提供合成案例，B1 Claim Evidence 追踪本题数值，各按原用途使用。

## P3：学术书目检索

优先使用当前已授权的学术搜索或网络工具核对原始来源。需要独立 Python 检索时，使用 Crossref/OpenAlex 元数据适配器：

```text
python scripts/literature_search.py run --brief research_brief.json --provider crossref --allow-network --output research_candidates.json
python scripts/literature_search.py run --brief research_brief.json --provider openalex --allow-network --output openalex_candidates.json
python scripts/literature_evidence.py validate --report research_candidates.json
```

Brief JSON 包含 `protocol_version`、`scope`、`depth`、`year_from`、`queries`，协议为 `1.0.0`。`scope` 按研究合同填写；新模型使用 `mode=model_design`、`question=Qn`、`problem_contract_status=frozen`，并提供 `problem_contract_anchor`、`independent_problem_structure` 和 `research_questions`。

`queries` 放 1–4 个已获授权的简短关键词；Problem Contract 留在本地。`year_from` 指定起始年份，查经典研究时可前移。网络访问由 `--allow-network` 开启，`--output` 使用选定的新文件路径；其余请求限制按研究合同的 `x-research.metadata_provider_adapter` 执行。

适配器返回 E0、`access_level=metadata` 的候选清单。实际采用方法前取得 E2 原文依据，并核对本题适配条件。服务访问或限额问题按实际返回状态处理。

服务文档：[Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)、[OpenAlex](https://help.openalex.org/api/)。

## P4：逐问研究快照与跨聊天检查

框架创建前需要保存研究记录时，先读取 `core/output_contract.yaml#literature_research_snapshot` 完整规则。准备当前小问已冻结的 Problem Contract 实际文件和符合研究合同的报告 JSON，再预览：

```text
python scripts/literature_snapshot.py preview --project-root <project_root> --question Q1 --problem-contract Q1_problem_contract.md --report Q1_research.json
```

核对两份来源的原始 SHA-256 和小问范围。用户明确授权保存后执行：

```text
python scripts/literature_snapshot.py record --project-root <project_root> --question Q1 --problem-contract Q1_problem_contract.md --report Q1_research.json --expected-contract-sha256 <64hex> --expected-report-sha256 <64hex> --write
```

记录创建为新的 `research_evidence/Q1.snapshot.json`。跨聊天读取时检查：

```text
python scripts/literature_snapshot.py inspect --project-root <project_root> --question Q1
```

`current` 表示绑定的本地文件未变；原件缺失、变动或嵌入报告异常时返回 `stale`。旧快照停止使用，直接核对当前题目和研究报告，补齐缺失来源。核对原论文后，将适用的方法摘要交接到现有 Citation Evidence。快照的写入范围、提交包处理与身份规则按上述输出合同执行。

## 只读报告检查

```text
python scripts/literature_evidence.py validate --report research.json
```

检查报告字段、来源 ID、方法关联、证据等级和采用条件。`passed` 表示结构与内部一致性通过；实际检索、原文核验、模型适配、用户批准和数值验收分别由对应工作完成。
