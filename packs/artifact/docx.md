# Artifact Pack：DOCX 草稿

本 Pack 用于 Word/DOCX 可编辑稿的交付与迁移。章节内容见[按当前模板安排章节](../../modules/05_writing/paper_writing_protocol.md#按当前模板安排章节)，排版按 `modules/05_writing/docx.md`。数学或证据争议按 `core/writing_reasoning_contract.yaml` 复核，迁移 LaTeX 时再用 `modules/05_writing/latex.md`。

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

按 `modules/05_writing/docx.md` 第六节交付可编辑 `.docx`、完整最新版 `模型论文框架.md` 和 LaTeX 迁移说明。待补项写明来源、负责人或前置条件；结构、命题、图表或引用位置变化时同步框架。终稿迁移前清除内部 QA 表、批注和修订痕迹。

## 四、验收条件

交付前完整读取并完成 `templates/writing/docx_check.md`，在该表记录检查结果与修改位置，并按表内分级处理发现。
