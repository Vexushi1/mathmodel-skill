# HSK 公式—代码闭环检查表

填写本问实际登记的 Python/MATLAB 主求解或深化入口，以及当前实现依赖的辅助源码。用本表双向核对公式与实现。

| 公式编号 | 公式作用 | 关键符号 | 正文解释是否充分 | 对应代码文件 | 对应代码变量/函数 | 是否参与求解 | 风险 |
|---|---|---|---|---|---|---|---|
| (1) | 目标函数 | $Z,x_i,c_i$ | 是/否 | `当前主求解入口` | `objective(x)` | 是/否 |  |
| (2) | 约束条件 | $g_j(x)$ | 是/否 | `当前主求解入口` | `constraint_violation()` | 是/否 |  |
| (3) | 评价指标 | $S_i,w_j$ | 是/否 | `当前已声明实现文件` | `compute_score()` | 是/否 |  |

## 闭环判定

- 核心公式有编号和正文引用，符号在符号表或邻近文本中解释。
- 目标、约束和评价指标对应真实代码变量或函数；理论说明和关键桥接式写明作用与去向，可不直接进入求解。
- 重要实现变量能回溯数学来源；“是否参与求解”按实际情况填写。

## A1 可选只读结构核验

先读 `core/model_code_conformance_contract.yaml`；声明格式见 `core/project_state.schema.yaml#/$defs/implementation_conformance_record`。

```bash
python scripts/model_code_conformance.py <project_root> --question Q1 --stage primary
```

深化入口用 `--stage analysis`。加 `--inventory` 查看当前 SIB 条目、源码符号和有限反向候选，作为填写导航；它不生成通过记录。

声明写入 `subproblems.Qn.implementation_conformance.{stage}`，按合同覆盖实际 SIB 条目并绑定当前模型和本阶段完整源码。每项填写数学作用、真实相对路径、唯一符号和片段 SHA。

表达式比对只读取已批准 SIB 中的 `implementation_expression`，支持范围见合同。新增参考表达式先走模型变更流程；等价变换、近似和数值选择注明依据。没有参考时作语义复核，不从函数名或注释猜公式。

`structure_verified` 表示声明覆盖、身份与静态引用闭合；数学等价、约束实际参与、独立双审和工作簿验收仍分别完成。反向候选说明属于作者声明。工具只输出 stdout；`structure_verified / blocked / needs_review / not_assessed` 的退出码分别为 `0 / 1 / 2 / 2`。

## A2 交付与验收的可选消费

本问本阶段显式启用 A2 时，按 `core/model_code_conformance_contract.yaml#activation.integration` 在现有交付、回执和同步中完成绑定。交付与验收状态由原工具写入；本表保留对应关系。

工程变化使旧绑定失效时，保留来源，重新交付并核对原回执；单纯工程变化沿用有效数学批准。
