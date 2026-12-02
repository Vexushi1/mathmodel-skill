# D1 案例库

维护案例前，读取 [schema.yaml](schema.yaml) 全文（含 `x-admission`），按其中的状态、证据、授权、发布筛查、分组和资源上限处理。实际实现见 [scripts/case_memory.py](../../scripts/case_memory.py)。真实项目资料保留在原项目，仓库收录独立编写的合成案例。

现有七条案例覆盖预测、评价、连续约束优化、守恒动力学、网络调度、随机仿真和跨问依赖。失效条件是迁移反例，基线与建议检验尚未运行；`reviewed` 表示合成内容的 `author_self_check`。本题模型批准和数值验收按各自合同执行。

## 来源与身份

`sources.json` 独立保存来源；`cases.json` 用来源 ID 和 SHA-256 关联。计算哈希时递归统一 CRLF/CR 为 LF、排序映射键、保留数组顺序，以紧凑 UTF-8 JSON 编码，拒绝非有限数值；来源记录不包含自身哈希。语料身份使用同一编码覆盖解析后的 Schema、sources 和 cases，排版变化不改变身份；每次操作另行重检原始字节，读取途中变化则停止。

实现固定支持的 Schema 语义身份。修改规则时，在同一 PR 审查协议和支持的身份；资源上限可在实现限额内收紧。Schema 键保持唯一，引用使用本地 JSON pointer。证据文本须在换行规范化后与来源章节逐字一致；适用性另行判断。

## 检查与生成

从仓库根目录执行：

```text
python scripts/case_memory.py validate
python scripts/case_memory.py build-index
python scripts/case_memory.py check-index
```

三条命令均接受 `--corpus-root PATH`，只读且不执行案例文本：`validate` 返回准入结果和原始字节读集；`build-index` 将确定性 JSON 输出到 stdout；`check-index` 检查现有索引，缺失或过期时返回非零。Python API 另支持语料根目录内的索引路径。

提交源文件，由 GitHub `refresh-generated` 调用 [generate_indexes.py](../../scripts/generate_indexes.py) 写入 `index.json`、导航和 MANIFEST。索引按同源关系、空白与大小写规范化后的相同决策核心合组，取最小案例 ID 为代表；近似重复先核对来源组，再标为 `reviewed`。

撤回案例时，将 `status` 改为 `retired` 并填写 `status_reason`，再由 GitHub 重建。语料身份随之改变，旧索引失效。

## 按需检索与引用

需要比较既有模式时，读取 [检索 Pack](../../packs/artifact/case_memory_retrieval.md) 与 [D2 检索合同](../../core/case_memory_retrieval_contract.yaml)，用 `scripts/case_memory_retrieve.py query` 检索。普通建模按原路线推进，案例库按需读取。

记录本题采用或拒绝决策时，读取检索 Pack 及其指定的 Project State 引用定义，再用 `scripts/case_references.py` 执行 `preview / record / inspect`。授权写入沿用项目事务，只更新本问引用与 state generation；来源或项目变化后重新核对。

实现与验收记录见 [D2 计划](../../docs/modeling_intelligence_d2_execution_plan.md) 和 [E2 交接](../../docs/modeling_intelligence_e2_release_review_handoff.md)。
