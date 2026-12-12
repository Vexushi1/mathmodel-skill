# 把真实求解过程写成论文算法

用户要求论文算法，或当前框架选用 `stepwise`、`pseudocode` 时，按[求解段](../../modules/05_writing/paper_writing_protocol.md#说明算法和求解前提)放置算法。呈现方式见 `core/writing_reasoning_contract.yaml#algorithm_presentation`。

## 选择写法

| 模式 | 什么情况下用 | 写什么 |
|---|---|---|
| `not_needed` | 解析式、直接代入、单次求解器调用，或相邻公式已交代顺序 | 用正文说明求解对象、方法适配、参数、停止与核验条件。 |
| `stepwise` | 多个数学阶段依次产生下阶段输入 | 每一步写明输入、数学操作和新对象。如先按已证可行域生成候选，再局部精修，将解逆映射到原变量，最后回算原约束。 |
| `pseudocode` | 循环、分支、状态更新、回退或停止判定决定结果 | 给算法本题专用名称，列输入与输出，按真实实现排列判定、更新与返回。仅对正文需要回指的步骤引行号。 |

步骤数随真实求解链确定。算法前说明本问为何需要它，算法后解释输出进入哪个结果或检验。沿用当前模板的算法环境；需要分页时可用普通列表或可分页表格。文件路径、DataFrame 操作、日志、异常处理和完整代码留在工程或附录。

## 核对 Algorithm Trace

对照项目框架中的 current Algorithm Trace，将公式、命题或约束对应到执行它的代码段、停止条件、输出和工作簿位置。公式给出数学关系，Trace 记录各步如何用它更新状态、选择分支和交回结果。没有 Trace 时，在原框架补齐 `core/writing_reasoning_contract.yaml#algorithm_presentation.internal_trace` 所列字段。

- 搜索域缩小时注明 `exact / proven_sufficient / heuristic`、证明或验证位置。启发式只覆盖已搜索范围，保留弃置域检查。
- [连续进出事件](../task/mechanism.md#连续事件的边界定位)可能出现 `0→1→0` 或多段达标。先辨明各候选区间，再按符号或相位建立局部 bracket。逐个细化边界，写明左右端点更新规则、容差、何时转下一段；相切或平台按原模型的判据处理。
- 若 solver applicability probe 决定分支，写出输入、适配判据、选用的求解器及 fallback。参数与终止阈值按 `numerical_parameter_evidence` 的现有依据填写，采用实际代码的终止或预算耗尽条件。
- [代理或分解求解](../task/optimization.md)须将代理决策恢复到完整决策，并做 original-model reevaluation，核验原目标和全部原约束。

只调字号、缩进、换行或行号时沿用核实过的步骤。改变状态、搜索域、更新、分支、修复或停止规则时，按 `semantic_change_categories=algorithm` 更新受影响的代码、结果与论文。
