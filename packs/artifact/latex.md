# Artifact Pack：LaTeX 终稿

本 Pack 用于 LaTeX 工程和交付。章节内容按[按当前模板安排章节](../../modules/05_writing/paper_writing_protocol.md#按当前模板安排章节)，环境、引用和编译见 `modules/05_writing/latex.md`。出现数学或证据争议时，再取 `core/writing_reasoning_contract.yaml` 的相应规则。

## 一、进入条件

用户要求 LaTeX、可编译终稿、PDF 终稿或从 DOCX 迁移时加载。

进入终稿前，从 current `模型论文框架.md` 恢复模型、逐问结果、主要图表映射和命题，确认这些状态已锁定、Citation Evidence 可审查。摘要、正文、表格及附录的具体数值按 `core/user_execution_contract.yaml#result_handoff` 从实际工作簿复核；stale 内容先回上游更新。

## 二、输入与工程契约

- 新建各赛事论文按 `config/competition_profiles.yaml#default_latex_template` 实例化共享模块化工程；
- 工程根目录、主文件、图片和文献数据库使用 ASCII 文件名与路径；
- 正式结果图来自标准工作簿与项目选定的 Python/MATLAB 绘图脚本。

新建且模板支持的工程采用**模块化 LaTeX 源码**。下例 `main.tex` 泛指工程主文件；共享工程保留实际名称 `hsk_main.tex`，命令和审计使用实际入口。最低工程：

```text
项目根目录/
├─ 模型论文框架.md
└─ final_latex/
   ├─ main.tex
   ├─ config/
   │  ├─ preamble.tex
   │  ├─ commands.tex
   │  └─ metadata.tex
   ├─ frontmatter/
   │  └─ abstract.tex
   ├─ sections/
   │  ├─ 01_problem_statement.tex
   │  ├─ 02_problem_analysis.tex
   │  ├─ 03_assumptions.tex
   │  ├─ 04_symbols.tex
   │  ├─ 05_data.tex              # 按 preprocessing_decision 决定是否存在
   │  ├─ 06_question1.tex
   │  └─ ...                      # 按实际小问与论文结构扩展
   ├─ appendices/
   │  └─ appendices.tex
   ├─ references.bib
   ├─ figures/
   ├─ 模板类/样式文件
   └─ 最终 PDF
```

唯一论文模板和装配入口见 `templates/latex/cumcm/hsk/template_manifest.yaml`。赛事身份、语言及当届提交条件由项目材料核定。

CUMCM 工程使用仓库旧版 `cumcmthesis.cls` 时，`scripts/render_paper.py` 应用幂等的字体回退补丁。

### 2.1 Modular LaTeX Source Contract

模块化源码是 **Default**。语义 fragment 与物理 `.tex` 文件对应，使局部 stale 落实为局部源码修改。

#### `main.tex` 的职责

`main.tex` 编排 `\documentclass`、`\input{config/...}`、文档环境、`\maketitle`、frontmatter、sections、bibliography、appendices 和全局命令。摘要、模型推导、结果分析及公式、图表、算法主体放入相应子文件。

#### 子文件职责

- `config/preamble.tex`：宏包、全局环境、编译相关设置；
- `config/commands.tex`：项目级可复用命令；
- `config/metadata.tex`：题号、队号、标题、成员等元数据；
- `frontmatter/abstract.tex`：摘要与关键词；
- `sections/*.tex`：正文一级语义单元；默认粒度为“一章或一个完整小问一个文件”；
- `appendices/*.tex`：附录与复现说明。

正文子文件不得重新声明 `\documentclass`、`\begin{document}`、`\end{document}`，也不得重复加载全局宏包。跨文件的 equation/figure/table/proposition label 仍处于同一文档命名空间，必须保持全局唯一。

#### 自适应拆分粒度

默认一个一级章节或一个完整小问对应一个 `.tex` 文件，不把每个公式、表格、三级小节机械拆成独立文件。只有当某一小问本身明显过长，且其模型、算法、结果分别形成稳定语义单元时，才允许第二级目录，例如：

```text
sections/q3/
├─ q3.tex
├─ model.tex
├─ algorithm.tex
└─ results.tex
```

其中 `q3.tex` 仅负责编排该问内部子文件。**所有 `\input` / `\include` 路径统一以 `main.tex` 所在工程根目录为基准**，即 `q3.tex` 中应写 `\input{sections/q3/model}`，不得依赖 `\input{model}` 按当前子文件目录解析。`audit_latex_project.py` 与正式编译采用同一根目录相对路径口径，避免出现 audit 通过而 XeLaTeX/latexmk 找不到子文件的偏差。禁止为了形式制造几十个难以维护的碎片文件。

### 2.2 Paper Fragment 到物理文件映射

当项目已启用 `Paper Fragment Dependency Map` 时，写作阶段应为可局部更新的正文 fragment 记录物理文件路径，例如：

```text
abstract      -> final_latex/frontmatter/abstract.tex
q1_model      -> final_latex/sections/06_question1.tex
q2_model      -> final_latex/sections/07_question2.tex
model_review  -> final_latex/sections/09_evaluation.tex
```

模型、参数、约束、算法或结果变化时，先按 `core/writing_reasoning_contract.yaml#paper_fragment_stale_governance` 判断真实依赖，再只修改受影响的 `.tex` 文件。不得因为局部 stale 无差别重写 `main.tex` 或整篇论文。

`abstract.tex` 是高依赖 fragment：它通常同时依赖各问主结果、Numeric Profile、Title Claim 与核心模型表述。任一直接答案变化时，应检查摘要对应句，但不自动判定全部正文 stale。

## 三、编译契约

- 采用共享工程的新稿均按 `cumcm` profile 执行 XeLaTeX → Biber → XeLaTeX → XeLaTeX；
- 已有 MCM/ICM 工程若使用 pdfLaTeX 与 BibTeX，保留 `mcm_icm` 编译配置；电工杯既有 XeLaTeX 与 Biber 工程可沿用 `diangong`；
- 未知工程无法可靠识别时显式指定 `--profile`；
- 编译统一调用 `scripts/render_paper.py`，必要时先 `--clean`。

正式验收使用实际主文件全量审计和编译；局部 preview 用于排版与局部语法迭代。模块拆分便于局部修改、定位错误和查看 diff，全局编号、跨章节引用、bibliography、目录、浮动体与分页仍由完整工程检查。

推荐迭代链：

```text
局部修改 section/abstract
→ 可选局部 preview
→ main.tex 全量 project/prose/BibTeX audit
→ main.tex 全量正式编译
→ 助手按 Module 05D 检查当前 PDF 的全部页面
```

逐页检查的承担人、证据和工具不足处理统一见 `modules/05_latex_compile_quality.md#终稿检查`。

## 四、LaTeX 特有排版要求

正文组织不在这里重复，只保留 LaTeX/工程特有要求：

- 关键词按比赛要求设置，中文国赛通常 3--6 个，不以软件名充当关键词；
- 公式、命题、图、表和文献使用可维护的 label/ref/cite 体系；
- 三线表不使用 `resizebox` 粗暴缩小整表字号；
- 图题在下、表题在上；
- 正式论文图不设置重复的整体 Python/MATLAB `title/suptitle/sgtitle`；LaTeX `\caption` 负责正式编号和图名，多面板按需仅保留 panel label；
- 正文不放完整代码，完整 Python/MATLAB 放附录或附件；
- 命题正文与短证明使用项目约定环境，呈现规则由 `packs/artifact/proposition_proof.md` 负责；
- `references.bib` 中 citation key 与正文 `\cite{}` 闭合。

## 五、Citation Evidence 与模块化工程检查

助手通过 `scripts/render_paper.py` 调用 `audit_latex_project.py`，按实际主文件所在工程根目录递归展开 `\input` / `\include`，检查工程图，再将完整正文交给 `audit_paper_prose.py` 检查 prose/structure/BibTeX/framework。结果写入 `final_latex/latex_audit_report.yaml`；模板 manifest 另按 LaTeX Adapter 第七节检查。

正式审计使用当前框架；显式提供但不存在的 `--framework` 为 blocking，`--require-framework` 保持框架必需。独立诊断接口见 `scripts/README.md`，只有 formal 模式生成的 current attestation 可进入正式证明链。`audit_paper_prose.py` 保持包装器内部实现及维护测试用途。

模块化工程应确定性检查：

- `\input` / `\include` 使用 `main.tex` 工程根目录相对路径，且指向的项目内 `.tex` 文件存在；
- 不出现递归 include cycle；
- 子文件不重复声明 `\documentclass` 或 document 环境；
- 全工程不存在 duplicate label；
- 正文 section 文件不是未被入口链引用的孤立文件；
- 跨文件 cite/ref/label 在递归展开后闭合。

允许机器判断：缺失 cite key、重复 bib key、明显未使用 bib 条目、`\nocite{*}` 风险，以及上述确定性模块化工程错误。

禁止机器仅凭 key 存在判断文献是否真的支持某个 claim、标准定理是否适用或来源质量是否足够；这些由写作/终审语义审查完成。

## 六、验收条件

- 模块化工程交付当前 `.tex` 模块、模板类/样式文件、图片、`.bib`、PDF 和完整最新版 `模型论文框架.md`；
- 框架通过 `scripts/validate_model_paper_framework.py`；
- 模块化项目由 `audit_latex_project.py` 递归覆盖主文件引用的全部当前 `.tex` fragment，且未留下 blocking，未解释的 review_required 已处理；
- 正文核心图表有显式引用并与真实工作簿及所选 Python/MATLAB 绘图来源一致；
- citation key 全部可解析，参考文献数据库无结构性冲突；
- `scripts/render_paper.py` 自动生成的 `compile_report.yaml` 为 passed，当前 source bundle/PDF hash 与编译时记录一致；
- CUMCM HSK 工程通过仓库编译检查；
- 正文数值、命题、图表和参考文献与当前框架/工作簿一致。

交付前完整读取 `modules/05_latex_compile_quality.md`，完成日志、证明链、编号与版式检查。助手按其中“终稿检查”查看当前 PDF 的全部页面，并在已有终审记录中填写实际覆盖与发现。
