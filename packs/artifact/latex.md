# 交付可编译的 LaTeX 工程

用户要求 LaTeX 源码、可编译终稿、PDF 或从 DOCX 迁移时，按[当前模板](../../modules/05_writing/paper_writing_protocol.md#按当前模板安排章节)和[载体规则](../../modules/05_writing/latex.md)装配。用当前 `模型论文框架.md` 恢复各问、命题与图表位置，按 `core/user_execution_contract.yaml#result_handoff` 从已验收工作簿核对摘要、正文、表格与附录中的数值。

## 安排源码与依赖

新工程按 `config/competition_profiles.yaml#default_latex_template` 实例化。共享模板的主文件是 `hsk_main.tex`；已有工程使用其实际入口。主文件编排配置、前置部分、各问、文献与附录。目录布局见[共享模板说明](../../templates/latex/cumcm/hsk/README.md)。

一个一级章或一个完整小问默认对应一个 `.tex` 文件。若长问中的模型、算法与结果各自独立，可由 `sections/q3/q3.tex` 组合。在子文件中也写 `\input{sections/q3/model}`，按主文件所在工程根目录解析。正文子文件不重设文档类、全局宏包或 document 环境。

在已有 Paper Fragment Dependency Map 登记实际文件，如 `q1_model` 对应 `sections/06_question1.tex`。局部结果变化时更新依赖它的章节、表格和图题，核对 `frontmatter/abstract.tex` 中相应回答、标题主张和精度。正式数值图保留所用工作簿和 Python/MATLAB 绘图来源。

## 正式编译和验收

共享工程用 `cumcm` 配置运行 XeLaTeX → Biber → XeLaTeX → XeLaTeX。既有 MCM/ICM 工程使用 pdfLaTeX 与 BibTeX 时保留 `mcm_icm`；既有电工杯 XeLaTeX 与 Biber 工程可沿用 `diangong`。识别不了的工程指定 `--profile`。旧版 `cumcmthesis.cls` 的字体回退由渲染脚本处理。

局部 preview 可检查语法和版式。正式交付从实际主文件运行 `scripts/render_paper.py`，必要时用 `--clean`。脚本调用 `audit_latex_project.py`，核对根目录相对路径、缺失或孤立文件、递归引用、重复 label 和跨文件引用，再审计完整正文与 BibTeX。`latex_audit_report.yaml` 使用当前框架；处理 blocking 和剩余 review_required。引用是否支撑该句仍需核对原文。三线表过宽时按比较维度拆分，保留正文字号和单位。

交付现用 `.tex`、模板类和样式、图片、`.bib`、PDF 与最新版框架。框架通过 `scripts/validate_model_paper_framework.py`，正式 `compile_report.yaml` 状态为 passed，source bundle/PDF hash 对应当前文件。按 [05D](../../modules/05_latex_compile_quality.md#查看当前-pdf-的每一页)逐页检查这份 PDF，记录实际覆盖和发现。
