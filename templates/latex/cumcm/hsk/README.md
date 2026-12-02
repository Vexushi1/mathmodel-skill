# HSK CUMCM LaTeX 模板

本目录提供论文骨架、模块化源码和渲染示例。一级章节与槽位由 `template_manifest.yaml` 定义；模型、参数、结果和图表取自当前项目。

## 1. 使用入口

先读 `template_manifest.yaml`、`hsk_main.tex` 和本轮活动子文件，确定骨架与写作范围。随后按 `core/writing_runtime_contract.yaml#template_first_progressive_authoring` 逐章取得规则并写作；普通正文读 `modules/05_writing/paper_writing_protocol.md` 的对应章节，装配时读 `modules/05_writing/latex.md`。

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

按实际小问启用对应 `\input`。Q4 及以后可复制 Q3 文件并改写；每个一级章或完整小问使用一个文件，长问再按需要拆分。已有工程继续使用当前底稿；`main.tex` 和 `paper.tex` 保留为编译兼容入口，v7 迁移见 `docs/v8_writing_migration.md`。

## 2. 章节与条件槽

一级顺序按 Manifest 的 `paper_skeleton`。问题分析按实际题目设置“问题X的分析”，问题正文使用“问题X模型建立及求解”。

- **数据章：**有项目级预处理或共享数据方法时启用，放在符号说明后。
- **模型准备：**两问及以上共享实质机理、坐标、几何、状态方程、判定式或变量来源时启用，放在各问之前；只用于一问的关系写回该问。
- **AI 声明与附录：**2026 国赛 canonical 模板默认启用，实例化工具按实际赛事与届次选择。核对当前规则和真实使用情况，替换维护占位；其他届次按各自已核验规则处理。
- **2026 国赛材料：**参考文献前据实填写使用或未使用 AI 的规定声明；使用 AI 时另交 `AI工具使用详情.pdf`。附录列出实际材料和完整可运行源码，确无程序或材料时填写规定说明。“附录A/B/C”只随实际材料展开。

当前格式、语言、页数、署名与附件依据 `config/competition_profiles.yaml` 和已核实的当届材料；具体调整记入框架的“当前写作选择”。

## 3. 逐问内容与渲染

常规复杂问按 Writing Protocol §3.1 使用“XX模型的建立”“模型求解”“模型求解结果与分析”；有独立检验证据时增加“模型检验”，有实际可比模型或算法对照时使用“模型检验与对照”。简单解析题和后问继承按实际数学任务组织。

主结果、检验和直接答案在本问闭合；跨问综合检验有独立作用时再单列。写作顺序由 Writing Runtime 管理：逐问结果和评价稳定后写摘要、标题与关键词，再做初稿审查、去 AI、装配和终审。

优化模型先说明决策变量、目标与约束，再收束核心关系。目标函数与约束分开展示：

```latex
\begin{equation}
    \min_{\mathbf{x}} f(\mathbf{x})
\end{equation}

\begin{equation}
\text{s.t.}\quad
\left\{
\begin{aligned}
    g_i(\mathbf{x}) &\le 0,\\
    h_j(\mathbf{x}) &= 0,\\
    \mathbf{x} &\in \Omega.
\end{aligned}
\right.
\end{equation}
```

`displayed / inline / omitted` 是核心模型的呈现方式，由 Manifest 与写作规则选择。非优化题按实际方程或状态关系呈现。

## 4. 工程与引用

- `hsk_main.tex` 负责编排；正文子文件只写内容，文档类、宏包和 `document` 环境放在主文件及全局配置。
- `\input` / `\include` 路径相对工程根目录；项目目录、主文件、子文件和图片使用稳定的 ASCII 文件名。
- 公式、图表、命题和算法的 label 在全工程唯一，跨文件 `\ref` / `\eqref` / `\cite` 按同一文档处理；引用 key 对应 `references.bib`。
- 图题在图下，表题在表上；正式图名由 `\caption` 承担。具体环境和可用示例见 `modules/05_writing/latex.md`。

## 5. 审计、编译与终稿

正式论文工程的父目录保留当前 `模型论文框架.md`。完成内容审查和装配后，由助手在可用环境执行：

```bash
python scripts/validate_template_manifest.py templates/latex/cumcm/hsk/template_manifest.yaml
python scripts/render_paper.py /path/to/project/final_latex --profile cumcm --clean
```

`render_paper.py` 先保存 `latex_audit_report.yaml`，审计通过后按 `core/compile_profiles.yaml` 编译并生成 `compile_report.yaml`。当前顺序为 XeLaTeX → Biber → XeLaTeX → XeLaTeX。

助手按 [Module 05D 的终稿检查](../../../../modules/05_latex_compile_quality.md#终稿检查) 实际查看当前 PDF 的全部页面，在已有终审记录填写页码覆盖与发现；PDF 更新后按该规则重新检查。正式提交前完成占位替换、当届信息与引用核对，清除内部工作记录。

仓库维护的生成和验收按 `SKILL_CHANGE_GOVERNANCE.md` 在 GitHub 执行。
