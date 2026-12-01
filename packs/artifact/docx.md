# Artifact Pack：DOCX 草稿

本 Pack 只负责 **Word/DOCX 载体、可编辑性交付与迁移**。普通正文结构与表达服从 `modules/05_writing/paper_writing_protocol.md`，跨竞赛推理、规则等级、命题预算和 Citation Evidence 服从 `core/writing_reasoning_contract.yaml`，Word 专属排版服从 `modules/05_writing/docx.md`；`modules/05_writing/latex.md` 仅在迁移到正式 LaTeX 时作为载体 Adapter。

## 一、进入条件

用户要求 Word/DOCX 草稿、基于现有底稿修改、批注版论文，或明确要求在 LaTeX 之前进行 Word 审稿时加载。

- 用户已上传并人工修改 DOCX 时，以最后版本为唯一底稿；
- `模型论文框架.md` 必须存在且为 current；
- 当前模型、数据口径、核心结果和命题计划达到可审查状态；
- 图表已有真实结果、合同或明确占位，不得填入虚构数字；
- 新稿沿用 CUMCM HSK 结构。续写时保留底稿的页眉页脚、题注和编号。

具体数值按 `core/user_execution_contract.yaml#result_handoff` 从实际工作簿复核。

## 二、内容边界

DOCX 草稿按题型覆盖所需的模型、推导、求解、结果、检验、图表、参考文献和附录说明。

项目框架中 pending/stale 的模型、命题、Citation Evidence 或结果只能保留明确占位，不能写成确定结论。

## 三、Word 交付要求

- 交付可编辑 `.docx`，不以 PDF 或截图替代；
- 同时交付完整最新版 `模型论文框架.md`；
- 待补项写明来源、负责人或前置条件；
- 记录需要迁移到 LaTeX 的图、表、公式、命题、引用和交叉引用；
- DOCX 结构、命题位置、图表位置或引用位置发生实质变化时，同步更新框架；
- 内部 QA 表、批注和修订痕迹在终稿迁移前清除。

## 四、验收条件

交付前执行 `templates/writing/docx_check.md`，至少确认：

- 框架 current 且只保留当前有效口径；
- 核心数值与工作簿一致；
- 命题前提、结论、证明和下游作用完整；
- 表格为 Word 原生对象，图题/表题和编号连续；
- 正式图、图注、数据和正文结论映射一致；
- Citation Evidence 在正文有实际使用位置；
- 摘要与各问当前结果一致；
- 不存在未说明占位符、错误交叉引用或样式污染。
