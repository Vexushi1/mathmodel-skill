# Python 题型 Starter

本目录为已选 Python 数值后端的项目提供数学骨架。`classification.py`、`evaluation.py`、`optimization.py`、`prediction.py`、`simulation.py` 用于实例化主求解入口；MATLAB 项目使用 `templates/code/matlab/`。

实例化前读取 `core/output_contract.yaml#per_question`，确定本问文件名和目录；取得 `core/user_execution_contract.yaml` 的 `code_delivery`、`code_bundle`、`returned_workbook`，按当前阶段填写配置、输入与源码绑定。工程检查按 `core/code_quality_contract.yaml`，工作表按 `core/workbook_schema.yaml`。

## 目录与入口

下面的文件均放在 `问题一求解/`，其他小问相应改名：

| 文件 | 何时形成 |
|---|---|
| `问题一求解.py` | 已批准模型的主求解代码 |
| `问题一求解结果.xlsx` | 用户运行主求解后返回 |
| `q1_plot.py` 或 `q1_plot.m` | 按独立选择的绘图后端交付 |
| `问题一结果深化分析.py` | 主工作簿验收后，Analysis Necessity Gate=`required` |
| `问题一结果深化分析.xlsx` | 用户运行已交付的深化代码后返回 |

优先形成自包含入口。需要复用 IO 时，先读 `templates/code/hsk_pipeline/README.md`，把实际使用的 `hsk_pipeline/` 放在本问入口目录内，通过正常静态导入调用，并登记全部源码依赖。

## 主求解实例化

1. 从框架恢复本问当前模型、双审和用户批准，按 `modules/03_solve_validate.md` 接续主求解。根据 `preprocessing_decision` 使用原始数据、本问局部变换或已验收的统一预处理工作簿。
2. 选择所需题型骨架，复制为本问主入口，替换题目、输入、数学结构、求解器及 Primary Quality Specification（PQS）。`PipelineConfig` 和数学钩子只是骨架，当前交付还需补齐执行配置与真实回执。
3. 定义唯一顶层静态字典 `RUN_CONFIG`，填写实际任务输入、`stage="primary"`、`solver_backend="python"` 和主质量协议。`code_dependencies` 登记实际 helper 的项目相对路径与原始文件摘要，不含入口自身。种子、容差、求解范围和输出位置由配置驱动。
4. 按需求编号逐项连接“计算 → 返回 → 组表 → 写出”。使用完整管线时，通过 `answer_sheets=("站点峰值", ...)` 声明专属答案表；直接使用 IO 时，先调用 `validate_answer_tables` 再写出。保存对象键、单位、全部并列值与事件状态。
5. 按 PQS 实现当前计算所需的质量检查，并保存 Module 03A 的 Primary Evidence Capture：本次运行已有的决策、逐对象/时刻状态、约束、轨迹、预测与残差等。优先落入 Schema 已有明细表，按实际结构选表。
6. 执行前绑定输入和源码，写出前重检；由实际运行构造 `RUN_RECEIPT`，写入既有 `运行配置(项目, 值)`。助手检查并交付代码，用户运行后返回工作簿，助手按 `core/user_execution_contract.yaml#result_handoff` 核对答案与底层证据。

在项目根目录运行已交付入口：

```text
python "问题一求解/问题一求解.py"
```

主求解检查当前计算的数值有效性，保留已有状态。参数敏感性、压力场景、替代算法/结构、多 seed/初值稳定性等改变计算条件的检验，留到主工作簿验收后的 03B。

## 配置与回执选择

按执行合同 `code_delivery` 的对应条款选用现有协议，并实现其运行记录：

| 用途 | 回执与条款 |
|---|---|
| 常规主求解或深化分析 | `1.1.0`，`run_receipt_protocol` |
| 统一预处理之后使用独立辅助附件 | `1.2.0`，`auxiliary_inputs` |
| 无独立辅助附件的主求解绑定已批准 PQS | `1.3.0`，`approved_primary_quality` |
| 显式记录正式执行规模 | `1.4.0`，`execution_scale`；可按合同结合已批准 PQS |

数据身份按 `code_delivery.data_identity_mode`：`project_level` 保留已验收预处理 XLSX 的普通文件摘要，其余两种决定使用实际输入的组合摘要。辅助附件、执行规模和比较协议的组合条件继续按对应条款处理。主质量协议与运行回执协议分别填写；`solver_version`、停止原因和平台等来自实际运行。项目级 Python 预处理仍使用 `1.0.0`。

## 条件式深化分析

主工作簿验收后冻结主求解入口及其依赖，按 `modules/03_result_analysis.md` 执行 Analysis Necessity Gate：

- `not_required`：记录 `result_analysis_requirement_reason`，继续使用已有主结果证据；不生成深化代码或工作簿，也不据此声称稳定性已验证。
- `required`：按同一项目数值后端建立独立分析入口，读取已核对主工作簿及当前允许的数据源，绑定 `primary_workbook_sha256`。先登记检验 ID、目标主张和判据，再输出各项真实观测与 `support/modify/reject` 处置。

`q1_analysis.py` 是普通敏感性的自包含示例：对 `a*x=b` 的各个声明系数计算解和相对基准的绝对偏离。实例化为 `问题一结果深化分析.py` 时，同步替换 `RUN_CONFIG.ordinary_experiments` 的 ID、目标、主张、计算和判据。它当前实现 Python 回执 `1.1.0`；采用其他协议时补齐相应输入、身份和输出实现。

分析入口使用 `stage="analysis"`，继承主结果的数据身份，保持主代码和主工作簿。代码交付后由用户单独运行：

```text
python "问题一求解/问题一结果深化分析.py"
```

具体实验和表列读取 `core/user_execution_contract.yaml#ordinary_analysis_experiments` 与 `core/workbook_schema.yaml#result_analysis_workbook`。返回证据按目标主张处置；涉及主模型或主计算变更时回到相应阶段。

## 两类比较示例

`analysis_comparison.py` 与 `comparison_numerics.py` 演示真实 QR/SVD 比较：以已验收二阶 QR 结果为基准，计算一阶 QR 和同模型二阶 SVD。多模型表使用冻结留出点，多算法表使用全部声明评价点，保留差异、残差、版本和停止原因。

复制入口及 helper 到本问目录并登记依赖，替换数学范围、输入、共同评价和判据。正式 analysis 从已验收主簿取基准；文件中的 primary 分支供维护 fixture 使用。当前 Python 示例使用 `1.1.0`；专用比较的范围批准、计划及 `analysis_comparison_protocol_version` / `analysis_comparison_plan_sha256` 按 Module 03B 和 `core/user_execution_contract.yaml#analysis_comparison` 处理。

## 绘图与兼容

数值入口保存真实底层证据；正式绘图阶段读取 `modules/04_figure_evidence.md`，按项目 `plotting.backend` 交付同目录 `q1_plot.py` 或 `q1_plot.m`。主结果图使用实际主工作簿；目标图需要 03B 证据时，再读取对应分析工作簿。绘图只消费当前 Figure Contract 允许的数据源，不重新求解。

配置嵌入阶段代码，运行事实写入阶段工作簿，不生成独立 YAML、回执文件、运行说明或校验报告。旧 `sync_primary_framework` / `framework_sync_hook` 调用已退出；当前状态与框架由既有验收和同步流程更新。旧 `FULL_*`、P5a 和历史回执按执行合同 `legacy_compatibility` 只读接续。
