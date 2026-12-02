# 案例记忆：按需检索与决策引用

题意和结构明确、需要比较既有模式时，选择 `case_memory_retrieve`，先读 `core/case_memory_retrieval_contract.yaml`。维护案例库时另读 `knowledge/case_memory/schema.yaml`（含 `x-admission`）。

## 查询与判断

1. 按本题事实填写 objective、structures、capabilities、数据制度、变量类型、信息边界和必要条件；未知项填 `unknown`。
2. 实际调用 `python scripts/case_memory_retrieve.py query --query query.json`，检查匹配依据、差异、缺少条件和不可迁移项。分数用于排序，不表示适用概率。
3. `conditional` 逐项补核条件；明确违反条件的案例排除。`no_match` 表示无匹配；关闭或 `unavailable` 时继续原建模流程。
4. 案例是合成示例。借鉴模式与检验建议，本题参数、数值和结论由本题证据确定。

## 采用、拒绝与复核

记录引用前，读取 `core/project_state.schema.yaml` 的 `$defs.case_references` 和 `$defs.case_reference_record`。

1. 选择 `reference / adopt / reject`，填写采用部分、拒绝部分、理由和本题来源。`adopt` 至少有一项采用内容及一项位置/哈希已核对的本题依据；`reference/reject` 的依据可为空。
2. 用 `scripts/case_references.py` 对已有 Qn 先 `preview`。授权写入时，`record --write` 携带预览对应的 `--expected-generation`、`--expected-state-sha256`、`--expected-retrieval-corpus-sha256`，沿用项目事务写入。`preview`、`inspect` 和不带 `--write` 的 `record` 只读。
3. 来源定位通过后，本题条件仍需结合题面判断，工具报告 `project_condition_semantics=not_assessed`。模型实质变化按原模型修订、双审和用户批准流程处理；引用只记录决策依据。
4. 后续用 `inspect` 核对案例、来源、项目范围和固定规则的当前性。变化项标为 `needs_review`，回到本题证据复核。只保存 query hash，未保存原 query，因此 `ranking_not_recomputed` 表示未重算排名；原数值资格仍由数值与回执合同判定。

普通任务按需检索，不加载完整案例库。检索离线、有界、确定性，只读案例而不执行其内容；用户资料保留在原项目。开发 query 集用于检索契约检查，按同源污染标记解读结果。
