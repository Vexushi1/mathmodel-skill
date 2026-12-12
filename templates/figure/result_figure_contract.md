# 结果图 Figure Contract

| 字段 | 内容 |
|---|---|
| Figure ID | 图 X |
| Core conclusion | 一句话核心结论 |
| Evidence level | L1 / L2 / L3 / L4 |
| Primary question | 该 Figure 唯一一级阅读任务 |
| Figure role | 趋势 / 分布 / 诊断 / 敏感性 / 鲁棒性 / Pareto / 空间 / 网络 / 构成 / 多维画像 |
| Available evidence dimensions | 按 `core/user_execution_contract.yaml#result_handoff` 核对的工作簿实际具备的时间、空间、样本、状态、约束、不确定性、多目标等维度 |
| Evidence structure | 简单比较 / 分布 / 时间演化 / 空间 / 机制 / 边界 / 参数响应 / 不确定性 / 多目标 / 稳定区 / 网络 / 调度 / 诊断 / 全局—局部 |
| Figure level | F1 / F2 / F3；保留既有标签描述表达结构，不作质量排序，任一级均可承担核心论证 |
| Candidate visual structures | 记录真实可行候选；一种结构已充分回答问题时记录理由，不凑第二候选 |
| Selected visual structure | 最终采用的科学视觉结构 |
| Basic-form challenge | 当前结构是否遗漏支撑结论的必要关系；简单图可充分通过，复合形式不自动代表通过 |
| Composite encoding | none 或实际采用的互补编码；说明真实补充信息和可读性增益，没有实际区间不画带 |
| Scientific Rendering Profile | Distribution / Regression-Prediction / Dynamic / Parameter Surface / Spatial / Optimization-Pareto / High-density Scatter / custom |
| Scientific value rationale | 该表达如何支撑当前结论、保留必要关系并便于阅读；有合理替代方案时说明取舍 |
| DOCX/LaTeX caption | 正式图号与图名；必要时补充样本、统计口径、时间范围和误差 |
| In-figure title | 正式论文图固定为 `none`；不设置整体 `title` / `sgtitle`，多面板按需只保留 a/b/c/d 等 panel label |
| Enhancement | 可选：none / Local Zoom / Small Multiples / Focus Highlighting / Semantic Background / Composite Diagnostic / Conditional 3D；可合理组合 |
| Enhancement rationale | 为什么基础布局不足，以及增强后增加了什么可验证信息或降低了什么视觉搜索成本 |
| Global/detail strategy | none / inset / detached zoom / overview+detail / split figures；说明全局—局部关系 |
| Rejected alternatives | 仅记录实际考虑的备选及否决原因；无合适备选时可写 none，不补造比较 |
| Source workbook | `问题X求解/问题X求解结果.xlsx` 或 `问题X求解/问题X结果深化分析.xlsx` |
| Worksheet | 中文工作表名 |
| Required headers | 绘图所需精确唯一表头及单位；按实际证据登记真实记录键、配对/排序字段与依据，不造键、不以行序冒充配对 |
| Expected positions | 可选列号，仅作结构漂移警告 |
| Plot script / backend | 按项目根已选的 `plotting.backend` 填 `问题X求解/qX_plot.py` 或 `问题X求解/qX_plot.m`；State 分别登记 `plot_script` 或 `matlab_script` |
| Panel map | a/b/c/d 或其他 axes 的证据职责；无多面板时写单图职责 |
| Statistics/error | 误差线、区间、样本量和统计口径 |
| Export files | 未导出时留空；用户实际运行、人工确认并按需导出后登记真实文件，如项目级 `figures/qx_*.pdf`、`.png` 或 `.svg`；预定名称留在图表计划中 |
| Framework registry | `模型论文框架.md` 中的对应图表登记 |
| Paper location | 预登记对应小问／共享范围＋预期论证功能；具体小节未定可说明原因，写作时落实当前实际章节路径 |
| Reviewer risk | 可能质疑点与处理 |

Figure Contract 默认登记在 `模型论文框架.md`，不生成独立 `figure_evidence` 文件。以同一 Figure ID 复用来源、caption、实际入文文件与正文引用；静态检查和用户运行/外观确认的进度记入现有闭环表或框架待办，静态通过不等于 `approved_figures`。`Candidate visual structures / Basic-form challenge / Scientific value rationale` 只记录科研表达决策，不变成样式参数表；Enhancement 只记录决策与理由，**不记录 inset 坐标、透明度等 Python/MATLAB 实现参数**。

预登记不要求先写正文或提前确定源码行号，实际引用只在入文后登记；写作交接统一见 [让图表参与论证](../../modules/05_writing/paper_writing_protocol.md#让图表参与论证)。

清楚的单折线、点图或条形图可直接成为核心图；多编码或多面板只有真实互补且更易读时才采用。同一数据的线与点不登记成两份独立证据。
