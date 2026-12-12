# 文献研究与证据核对

当前小问题意已冻结，且已从题设独立判断模型结构后，首次设计、重选模型或实质修订时判断是否需要外部证据。题面或附件已给出处的参数、定理或方法，直接核原文。已有批准且数学含义相同的代码、绘图和续写，沿用已核对的来源。

## 本题该查什么

1. **写出疑问。** 哪个外部参数、机制、方法或适用条件会改变本题模型？研究简报记下题号、题设条件、关联字段、双语检索词、时间范围、证据用途，以及题面不允许补入的假设。题设与推导已足够时，记录理由（`not_required`），继续设计。
2. **定向检索。** 有外部证据需求且具备获准使用的工具时，先查近 3–5 年相关原始研究，按需要追溯经典来源、标准或反例。记下实际工具、查询、日期、范围与检索结果；无法访问或无匹配时标明缺口。
3. **核对原文。** 区分书目信息（E0）、摘要（E1）、可定位的原文方法（E2）和独立复核（E3）。采用方法前定位原方程、假设和验证范围，核对版本冲突及撤稿情况。只有摘要的关键条件留待查证。
4. **比较本题与原研究。** 对照对象、变量、目标、约束、量纲、时空粒度、信息边界、数据和求解前提，决定采用、改进、对照、验证、参考、拒绝或暂存。说明本题结构、已有方法的缺口和待验证的增量。关键外部前提未核实，纳入模型审查；关键选择、假设与反例已有依据或明确缺口时即可结束检索。
5. **交接。** 提出当前模型后，把实际采用的方法、参数、原文位置及关键否决理由写入既有框架，开展独立双审与用户批准。论文引用记录所支持的具体主张和适用条件。已有案例可用于比较思路；本题数值从本项目验收的实际工作簿取得。研究报告的证据等级见 `core/literature_research_contract.yaml`，引用规则见 `core/writing_reasoning_contract.yaml#citation_evidence`。

## 检索学术书目

已有获准使用的学术搜索工具时直接查原始来源。需要用 Python 保存可复现的书目查询时，用 Crossref 或 OpenAlex 的其中一个适配器：

```text
python scripts/literature_search.py run --brief research_brief.json --provider crossref --allow-network --output research_candidates.json
python scripts/literature_search.py run --brief research_brief.json --provider openalex --allow-network --output openalex_candidates.json
```

按 `core/literature_research_contract.yaml` 准备研究简报和模型设计范围，包含当前题号、已冻结的题意位置、独立结构判断、研究疑问、检索深度与起始年份。只将已获授权的 1–4 条简短检索词发给提供方，题目合同留在本地。结果写入新的输出路径；服务限流或失败按实际状态记录。适配器只返回书目候选，按上节取原文核实。[Crossref 文档](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) · [OpenAlex 文档](https://help.openalex.org/api/)

## 跨会话保存与恢复

在框架建立前需要保存研究时，按 `core/output_contract.yaml#literature_research_snapshot` 准备已冻结的本问题意文件和报告。在项目中预览，并核对题号及两个文件的实际 SHA-256：

```text
python scripts/literature_snapshot.py preview --project-root <project_root> --question Q1 --problem-contract Q1_problem_contract.md --report Q1_research.json
```

用户明确授权保存后，用预览所得指纹写入新快照 `research_evidence/Q1.snapshot.json`：

```text
python scripts/literature_snapshot.py record --project-root <project_root> --question Q1 --problem-contract Q1_problem_contract.md --report Q1_research.json --expected-contract-sha256 <64hex> --expected-report-sha256 <64hex> --write
```

跨会话恢复时核对原件和内嵌报告。状态为 `current` 时沿用该快照；状态为 `stale` 时，重新查验当前题意与来源文件后再引用。

```text
python scripts/literature_snapshot.py inspect --project-root <project_root> --question Q1
```

## 核对研究报告

显式执行 `literature_evidence_audit` 时，按研究合同核对字段、来源编号、方法关联、证据等级与采用条件：

```text
python scripts/literature_evidence.py validate --report research.json
```

通过此检查说明报告的结构和记录一致。检索是否发生、原文是否支持模型，以及本题数值是否可信，分别查检索记录、原文位置和实际工作簿。
