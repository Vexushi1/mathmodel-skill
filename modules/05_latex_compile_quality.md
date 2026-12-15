# 05D 编译与逐页检查

论文润色和装配后，由助手编译当前主文件，打开本次生成的 PDF，核对排版和页码。

## 编译当前工程

按 `core/compile_profiles.yaml` 确认主文件和工具链。Windows 工程使用英文路径，图片用英文或拼音文件名。在项目根运行 `python scripts/render_paper.py final_latex --clean`。CUMCM HSK 依次执行 XeLaTeX、Biber、XeLaTeX、XeLaTeX。入口会准备缺少的 `cumcmthesis.cls`。缺少 Times New Roman 或 SimSun 时，分别使用 TeX Gyre Termes 或 FandolSong。

核对 `latex_audit_report.yaml`、`compile_report.yaml`、实际日志及本次 PDF。审计对应当前框架、活动源码和项目实际启用的正文、图表证据。缺少编译记录、章节缺编、致命错误或引用未解析时修正工程并重编。编译报告用 `.fls` 和 `.log` 记录输入、工具链和输出，规则见 `core/output_contract.yaml#delivery_attestation`。主文件、实际依赖、框架或编译配置变化后重新审计和编译。仓库模板的 `--template-smoke` 用于预览模板。

## 排查编译错误

先看第一条实际错误。`fontspec cannot-use-pdftex` 时核对 XeLaTeX 引擎；Biber 报路径或编码错误时核对主文件名和工程路径。缺少 `.bbl` 或引用未定义时，查首次 LaTeX 和 Biber 日志、`.bib` 文件名与引用配置。遇到书签或写入错误，检查标题中的特殊字符和公式。改主文件、引擎或路径后清理旧辅助文件，按配置完整重编译。

## 查看当前 PDF 的每一页

用 `python scripts/audit_pdf_presentation.py 论文.pdf --main 主文件.tex --log 编译.log` 预查摘要页、空白页、越界、匿名信息与日志。用 `--identity` 指定要查的姓名或校名。比对打印版时加 `--print-pdf`、`--print-main` 和 `--print-log`。国赛按实际情况填 `--cumcm-edition`、`--ai-use used|unused` 和 `--support-zip`。

从第一页看到最后一页，核对漏编章节、分页、越界、裁切、遮挡、缺图和字体。逐项查目录页码、公式与图表引用、命题和附录编号。按[摘要规则](05_writing/paper_writing_protocol.md#撰写固定格式摘要)查看成品中的首段行数及摘要与关键词总页数。

在[原终审矩阵](../templates/review/final_review_matrix.yaml)的 `rendered_page_surface` 记录实际检查页码、发现、返修及未覆盖范围，并核对 `review_context.compiled_pdf_sha256`。PDF 更新后重新逐页查看。部分页面打不开时注明页码和原因，将该项记为 `unverifiable`，取得完整页面后补查。检查方式按实际填写 `manual` 或 `hybrid`；有独立人工审查记录时才登记 `human_review` 来源。
