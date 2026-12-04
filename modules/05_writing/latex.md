# Module 05B：LaTeX Adapter

本模块负责把已确定的论文内容放入当前 LaTeX 模板，提供环境、引用、工程和编译接口。

按 `core/writing_runtime_contract.yaml#template_first_progressive_authoring` 执行 Template-First：新稿先查 manifest/main 并逐章完成正文；本 Adapter 在命题/伪代码需要载体实现或 `latex_assembly_audit_and_compile` 阶段读取。

职责来源：

- `templates/latex/cumcm/hsk/template_manifest.yaml`：共享模块化骨架、一级顺序、问题一级标题和模板文件组合；
- `modules/05_writing/paper_writing_protocol.md`：普通正文组织与表达；
- `core/writing_reasoning_contract.yaml`：数学与证据语义，包括 Model / Solver / Validator、命题治理、Algorithm Trace 和 Claim Strength；
- `core/writing_runtime_contract.yaml`：逐章取读、条件分支与完整推理读取要求；
- 当前 `模型论文框架.md`、按 `core/user_execution_contract.yaml#result_handoff` 核对的工作簿和图表映射：项目事实与证据。

来源冲突时先核对并修复上游事实或规则，再装配正文。

## 1. Adapter 拥有与不拥有的内容

本模块处理模板复制、`main.tex` / 子文件装配、公式/图表/命题/算法/附录环境、`label / ref / eqref / cite`、工程路径、objective / constraints 渲染及审计编译。

一级骨架、二三级标题与正文组织由上述 Authority 确定；模型、solver、validator、参数、结果、验证、页数、命题预算和主张强度沿用当前项目与审查结论。

本 Adapter 只执行已确定的标题层级映射：正式论文一级、二级、三级分别使用 `\section`、`\subsection`、`\subsubsection`。`\paragraph`、`\subparagraph` 及其星号形式不得作为新的正式第四/第五级章节，也不得用 `\textbf{...}` 独立行、列表项等排版技巧伪装更深章节。三级以下仍需细分时用普通段落、公式组、证明分情况或算法步骤。宏定义、注释、verbatim/listing 示例本身不是已生成论文标题；无法解析的自定义 sectioning 宏交由 Review 复核，不由 Adapter 猜测层级。

## 2. 模板实例化

从 CUMCM HSK 创建论文工程：

```bash
python scripts/instantiate_latex_project.py final_latex
```

读取生成的 `final_latex/hsk_main.tex` 和各活动子文件，按实际文种撰写正文。核实届次后可传 `--edition`，需要附件时传 `--appendix`。依据当前赛事材料核对语言、页数、封面、匿名、AI 声明、文件命名与附件，在框架的“当前写作选择”记录来源和调整。赛事未知可以起稿，正式交付以已核实的规则为准。

数据章和模型准备章均为条件插槽。是否启用只取决于当前项目事实和 manifest 的 activation 条件，不因示例文件存在而自动启用。

在 CUMCM HSK 内调整版式时，在 `模型论文框架.md#当前写作选择` 记录 `template_id / instruction_source / override_scope / affected_files / reason / official_compliance_impact / status`。

## 3. 槽位填充接口

将 Writing Protocol 组织好的正文放入 manifest 指定槽位。公式的来源、推导与去向按 Protocol §7，载体使用环境和引用：

```latex
\begin{equation}
    F(x,\theta)=0,
    \label{eq:q1-core}
\end{equation}
```

正文使用 `式~\eqref{eq:q1-core}`。不得在子文件中重复声明文档类、全局宏包或 `document` 环境。

## 4. 优化模型的确定性渲染

复杂优化模型需要展示核心模型时，目标函数与约束分开渲染：

```latex
\begin{equation}
    \min_{\mathbf{x}} f(\mathbf{x}).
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

目标函数不得为了大括号整齐而塞进约束系统。`displayed / inline / omitted` 的选用由 Template Manifest 与 Writing Protocol 决定；Adapter 不强制独立“核心模型汇总”标题。

## 5. 图、表、命题和算法环境

- 图使用 `figure`，先 `\includegraphics`，后 `\caption` 与唯一 `\label{fig:...}`；
- 表使用 `table`，先 `\caption`，再以 `booktabs` 三线表承载内容；
- 正文核心图表必须以 `图~\ref{...}` / `表~\ref{...}` 显式引用；
- 命题只在上游已批准其数学作用时使用 `hskproposition` / `hskproof`；短证明可在命题框内完成，较长的核心证明可让命题陈述结束于 `hskproposition` 后，在普通正文流中紧接 `hskproof` 完整展开并正常分页。Adapter 不因框高或篇幅把核心证明迁入附录；
- `not_needed / stepwise / pseudocode` 的选择与算法语义服从 `packs/artifact/algorithm_flow.md`；
- 伪代码环境只呈现数学对象和控制逻辑，不复制代码工程细节；
- 参考文献使用模板既有的 biblatex/Biber 接口，`\cite{}` key 必须存在于 `references.bib`。

图表解释和结果与验证的衔接见 Writing Protocol。命题与算法按 `core/writing_runtime_contract.yaml` 的当前写作条件读取推理规则。

## 6. 工程规则

- `hsk_main.tex` 只编排，正文按一级章或完整小问拆分；
- `\input` / `\include` 路径相对工程根目录；
- 主文件、子文件、图片与导出资源使用稳定 ASCII 文件名；
- label 在整个工程唯一；
- 子文件不得包含 `\documentclass`、`\begin{document}`、`\end{document}` 或全局 `\usepackage`；
- 正式图的整体标题由 LaTeX caption 承担；
- 参考文献位于问题章节和模型评价之后、附录之前；
- 旧的单文件 LaTeX 项目保持只读兼容，新项目默认使用模块化结构。

## 7. 审计与编译

助手负责内部模板检查与正式编译。模板 manifest 仍须单独校验：

```bash
python scripts/validate_template_manifest.py templates/latex/cumcm/hsk/template_manifest.yaml
python scripts/render_paper.py final_latex --profile cumcm --clean
```

`render_paper.py` 已调用正式 `audit_latex_project.py`，递归展开当前 include graph 并消费 prose audit 与 v8 surface audit，无需把独立 audit 重复列为常规步骤。独立审计接口供助手按需诊断；编译顺序和正式 attestation 继续由 `core/compile_profiles.yaml`、`modules/05_latex_compile_quality.md` 和 `scripts/render_paper.py` 管理。

## 8. v7 兼容索引（非 Authority）

- v7 核心模型收束模式的可读映射由 `core/writing_reasoning_contract.yaml#v8_compatibility` 唯一定义；
- v7 将本文件称为“正文结构与表达权威”的说法已废弃，替代项分别是 Template Manifest、Paper Writing Protocol 与本 Adapter；
- 完整迁移边界见 `docs/v8_writing_migration.md`。
