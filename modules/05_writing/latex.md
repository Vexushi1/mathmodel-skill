# Module 05B：LaTeX Adapter

新稿先读 `template_manifest.yaml`、`hsk_main.tex` 和本轮活动子文件。按[当前模板的章节安排](paper_writing_protocol.md#按当前模板安排章节)写正文，按 `core/writing_runtime_contract.yaml` 选择本轮所需的环境或编译条款。模型、结果和题注取自当前项目框架与已核对的工作簿。命题治理和算法语义见 `core/writing_reasoning_contract.yaml`。

## 1. 映射标题层级

正式章节按一级至三级分别使用 `\section`、`\subsection`、`\subsubsection`。三级以下用普通段落、公式组、证明分情况或算法步骤。`\paragraph`、`\subparagraph` 及其星号形式、独立加粗行和列表不作第四级标题。自定义标题宏由审查核实实际层级，注释、宏定义及代码示例按其用途识别。

## 2. 创建工程

从仓库根目录运行：

```bash
python scripts/instantiate_latex_project.py final_latex
```

读取生成的主文件和活动子文件。按实际项目启用共享数据章、模型准备章和附录。届次已核实可传 `--edition`，需要附件可传 `--appendix`。语言、页数、封面、匿名、AI 声明和文件名以当届材料为准；届次待核时可先起稿。

迁移已有工程前，核对实际主入口、活动正文、图片、书目和交叉引用，列出目标文件及冲突。按已批准的迁移范围在新目录逐章复制，保留原稿；目标冲突先处理，不自动拆分、移动或覆盖已填正文。

调整模板时，按 `core/writing_runtime_contract.yaml#template_override_provenance` 在框架“当前写作选择”记录 `template_id / instruction_source / override_scope / affected_files / reason / official_compliance_impact / status`。仅调整载体或排版时，沿用已核实的模型批准、代码和结果；数学含义或证据变化时，返回相应环节。

迁移后核对实际装配、`label/ref/cite` 和资源路径，完成第 7 节的审计、编译，再按 [05D](../05_latex_compile_quality.md) 查看当前 PDF。

## 3. 公式和引用

给需要回指的公式设置全工程唯一的 `\label{eq:q1-core}`，正文用 `式~\eqref{eq:q1-core}`。公式含义与中间推导由[写作规则](paper_writing_protocol.md#从条件推出关键公式)确定。

## 4. 排版优化模型

目标函数单列，约束按需要合并。例：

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

按 manifest 和本问写作选择使用 `displayed / inline / omitted`，沿用本问标题。

## 5. 图、表、命题和算法环境

- 图用 `figure`。先放 `\includegraphics`，再放 `\caption`、`\label{fig:...}`。图名由题注统一给出。
- 表用 `table`。在表体上方放 `\caption` 和 `\label{tab:...}`，用 `booktabs` 排三线表。正文以 `图~\ref{...}`、`表~\ref{...}` 回指。
- 已核实的命题用 `hskproposition`，短证明可置于同框。核心证明较长时结束命题框，在普通正文流中紧接 `hskproof` 完整展开、自然分页。
- `not_needed / stepwise / pseudocode` 沿用[本问算法的呈现选择](../../packs/artifact/algorithm_flow.md)，依据已核对的 Algorithm Trace，排出真实数学操作及分支。完整代码放入附录或附件。
- 文献使用模板的 biblatex/Biber 接口。正文的 `\cite{}` 对应 `references.bib` 中的 key。

## 6. 工程装配

`hsk_main.tex` 编排正文；每个一级章或完整小问对应一个子文件。`\input` 和 `\include` 均相对工程根目录，文件与图片用稳定的 ASCII 名称。文档类、全局宏包和 document 环境放在主文件及全局配置。参考文献排在模型评价之后、附录之前。

## 7. 审计与编译

从仓库根目录运行：

```bash
python scripts/validate_template_manifest.py templates/latex/cumcm/hsk/template_manifest.yaml
python scripts/render_paper.py final_latex --profile cumcm --clean
```

`render_paper.py` 调用 `audit_latex_project.py` 递归展开实际入口、审查正文并编译。编译配置见 `core/compile_profiles.yaml`；报告、当前 PDF 和逐页检查按 [05D](../05_latex_compile_quality.md)验收。
