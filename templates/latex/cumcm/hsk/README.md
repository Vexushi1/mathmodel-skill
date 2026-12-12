# HSK CUMCM LaTeX 模板

本目录提供论文骨架、模块化源码和渲染示例。`template_manifest.yaml` 定义一级章节及条件槽位，当前项目提供模型、参数、结果和图表。

## 创建工程

先读 `template_manifest.yaml`、`hsk_main.tex` 和本轮活动子文件，确定骨架与写作范围。按[按当前模板安排章节](../../../../modules/05_writing/paper_writing_protocol.md#按当前模板安排章节)选取本章写作规则。装配时使用 `modules/05_writing/latex.md`。

从仓库根目录创建新工程。以下示例用于已核实的 2026 国赛项目：

```bash
python scripts/instantiate_latex_project.py /path/to/project/final_latex --competition cumcm --edition 2026
```

选择尚未存在的目标目录。工具会准备全部子文件、文献库和 `cumcmthesis.cls`，主文件保留为 `hsk_main.tex`。父目录已有 `state/project_state.yaml` 时，赛事与届次参数须与记录一致；尚未确定时可省略这两项参数，先创建草稿。

| 工程位置 | 用途 |
|---|---|
| `hsk_main.tex`、`cumcmthesis.cls` | 主文件编排与文档类 |
| `config/` | 宏包、命令、标题、队伍编号和年份 |
| `frontmatter/abstract.tex` | 摘要与关键词 |
| `sections/01_problem_statement.tex` 至 `04_symbols.tex` | 问题重述、问题分析、假设与符号 |
| `sections/05_data.tex`、`05_model_preparation.tex` | 条件式数据章与共享模型准备 |
| `sections/06_question1.tex`、`07_question2.tex`、`08_question3.tex` | 各问模型、求解、结果与检验 |
| `sections/09_evaluation.tex`、`10_ai_tool_statement.tex` | 模型评价与 AI 使用声明 |
| `references.bib`、`appendices/appendices.tex` | 参考文献与附录 |

按实际小问启用对应 `\input`。Q4 及以后可复制 Q3 文件并改写；每个一级章或完整小问使用一个文件，长问再按需要拆分。已有工程继续使用当前底稿和实际编译入口。

## 选择活动章节

一级顺序按 Manifest 的 `paper_skeleton`。问题分析按实际题目设置“问题X的分析”，问题正文使用“问题X模型建立及求解”。

- **数据章：**有项目级预处理或共享数据方法时启用，放在符号说明后。
- **模型准备：**两问及以上共享实质机理、坐标、几何、状态方程、判定式或变量来源时启用，放在各问之前；只用于一问的关系写回该问。
- **AI 声明与附录：**2026 国赛 canonical 模板默认启用，实例化工具按实际赛事与届次选择。核对当前规则和真实使用情况，替换维护占位；其他届次按各自已核验规则处理。
- **2026 国赛材料：**参考文献前据实填写使用或未使用 AI 的规定声明；使用 AI 时另交 `AI工具使用详情.pdf`。附录列出实际材料和完整可运行源码，确无程序或材料时填写规定说明。“附录A/B/C”只随实际材料展开。

当前格式、语言、页数、署名与附件依据 `config/competition_profiles.yaml` 和已核实的当届材料；具体调整记入框架的“当前写作选择”。

## 填写本问并装配

在相应子文件按[本问写作规则](../../../../modules/05_writing/paper_writing_protocol.md#按当前模板安排章节)完成建模、求解、主结果和已有检验。评价和各问答案稳定后再定稿摘要、标题与关键词。优化模型的 `displayed / inline / omitted` 选择见 manifest，目标函数与约束的 LaTeX 示例见[排版优化模型](../../../../modules/05_writing/latex.md#4-排版优化模型)。

正文子文件通过工程根目录相对路径引入，文档类和全局配置归主文件。图表、命题、算法和引用使用 [05B 的环境](../../../../modules/05_writing/latex.md#5-图表命题和算法环境)。

## 编译当前稿件

正式论文工程的父目录保留当前 `模型论文框架.md`。完成内容审查和装配后，由助手在可用环境执行：

```bash
python scripts/validate_template_manifest.py templates/latex/cumcm/hsk/template_manifest.yaml
python scripts/render_paper.py /path/to/project/final_latex --profile cumcm --clean
```

`render_paper.py` 先保存 `latex_audit_report.yaml`，审计通过后按 `core/compile_profiles.yaml` 编译并生成 `compile_report.yaml`。当前顺序为 XeLaTeX → Biber → XeLaTeX → XeLaTeX。

助手按 [Module 05D 的终稿检查](../../../../modules/05_latex_compile_quality.md#查看当前-pdf-的每一页) 实际查看当前 PDF 的全部页面，在已有终审记录填写页码覆盖与发现；PDF 更新后按该规则重新检查。正式提交前完成占位替换、当届信息与引用核对，清除内部工作记录。
