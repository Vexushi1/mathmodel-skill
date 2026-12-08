import unittest
from pathlib import Path

from module06_sources import review_text

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASK_PACKS = [
    "mechanism", "optimization", "prediction", "evaluation", "statistics_ml",
    "simulation", "spatial", "graph_network", "scheduling", "game_decision",
]
HEADINGS = [
    "## 1. 进入条件", "## 2. 初始化结构化简优先项与 comparator 选择", "## 3. 变量与公式闭环",
    "## 4. 必做验证与输出", "## 5. 否决或降级条件",
]


SPECIALIST_DELIVERABLES = {
    "mechanism": ("几何与物理判据", "连续事件的边界定位", "残差", "主工作簿通过验收后", "不收敛"),
    "optimization": ("多资源的共同作用", "原模型回算", "约束违反量", "主工作簿通过验收后", "已验证的范围"),
}


class TestContentPacks(unittest.TestCase):
    def test_task_packs_are_executable(self):
        for name in TASK_PACKS:
            path = ROOT / "packs" / "task" / f"{name}.md"
            text = path.read_text(encoding="utf-8")
            criteria = SPECIALIST_DELIVERABLES.get(name, HEADINGS)
            for criterion in criteria:
                self.assertIn(criterion, text, f"{path}: {criterion}")
            if name in SPECIALIST_DELIVERABLES:
                self.assertIn("## 1. 进入条件", text)
                self.assertIn("## 2. 先化简，再选模型", text)
                self.assertIn("主模型", text)
            self.assertGreaterEqual(len(text.splitlines()), 20, str(path))

    def test_route_comparison_template_uses_minimal_main_model_and_optional_comparators(self):
        text = (ROOT / "templates/problem/model_route_compare.md").read_text(encoding="utf-8")
        self.assertIn("current 最小充分主模型", text)
        self.assertIn("Comparator 为 `0..N`", text)
        self.assertIn("main_model", text)
        self.assertIn("comparison question", text)
        self.assertNotIn("高级创新/融合", text)
        self.assertNotIn("推荐等级", text)

        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        catalog = manifest["artifact_catalog"]
        self.assertIn("最小充分主模型", catalog["route_comparison"])
        self.assertIn("0..N", catalog["route_comparison"])
        self.assertIn("最小充分主模型", catalog["selected_models"])

    def test_advanced_method_gate_is_separate_from_classifier_labels(self):
        gate = (ROOT / "packs/task/advanced_method_gate.md").read_text(encoding="utf-8")
        classifier = (ROOT / "packs/task/classifier.md").read_text(encoding="utf-8")
        self.assertIn("七项硬门槛", gate)
        self.assertIn("不是题型标签", classifier)
        self.assertIn("advanced_method_gate.md", classifier)

    def test_code_pack_delegates_selected_entries_and_preserves_conditional_folder(self):
        text = (ROOT / "packs/artifact/code.md").read_text(encoding="utf-8")
        for token in (
            "问题X求解/", "per_question.solver_scripts", "问题X求解结果.xlsx",
            "同一项目后端的独立深化入口", "问题X结果深化分析.xlsx", "qX_plot.m",
            "Gate=`required`", "冻结", "不生成独立 YAML",
            "Gate=`not_required`", "不生成 03B 代码或工作簿", "同目录", "精确匹配表头", "只读兼容",
            "execution.solver_backend", "plotting.backend", "qX_plot.py",
            "读取 `core/output_contract.yaml#per_question`", "读取 `modules/04_figure_evidence.md`",
        ):
            self.assertIn(token, text)
        self.assertNotIn("覆盖更新同一文件", text)
        output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        self.assertEqual(output["per_question"]["solver_scripts"], {
            "python": {"primary": "问题{中文序号}求解.py", "result_analysis": "问题{中文序号}结果深化分析.py"},
            "matlab": {"primary": "q{阿拉伯序号}_solver.m", "result_analysis": "q{阿拉伯序号}_analysis.m"},
        })

    def test_chart_selection_is_evidence_driven_and_caption_owned(self):
        text = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        authority = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        for token in (
            "参数敏感性", "多算法比较", "多目标权衡",
            "雷达图", "3D surface", "q{x}_plot.m",
            "模型论文框架.md", "Evidence Structure", "Composite Encoding",
        ):
            self.assertIn(token, text)
        self.assertIn("工作簿", text)
        self.assertIn("modules/04_figure_evidence.md", text)
        self.assertIn("当前动作适用的完整原文", text)
        self.assertIn("Figure Portfolio Scientific Quality Gate", text)
        self.assertIn("Missing Scientific Evidence Check", text)
        self.assertIn("DOCX/LaTeX caption 承担正式图号", authority)
        self.assertIn("正式论文图不设置整体", authority)
        self.assertIn("核心证据覆盖检查", text)
        self.assertIn("可直接作为正文核心图", authority)
        self.assertIn("已有图、表和正文充分说明时不补图", authority)
        self.assertIn("降低视觉搜索成本", authority)
        self.assertIn("没有实际区间不画带", text)
        self.assertNotIn("基础图退化检查", text)
        self.assertNotIn("MATLAB 标题", text)

    def test_figure_pack_uses_adaptive_analysis_and_standard_script_name(self):
        pack = (ROOT / "packs/artifact/figure.md").read_text(encoding="utf-8")
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        matlab_readme = (ROOT / "templates/matlab/README.md").read_text(encoding="utf-8")
        for text in (pack, module, matlab_readme):
            self.assertRegex(text, r"q(?:X|\{x\})_plot\.m")
            self.assertIn("模型论文框架.md", text)
            self.assertIn("caption", text)
        for token in ("title", "sgtitle", "不设置整体"):
            self.assertIn(token, module)
        for token in ("先取得当前适用完整原文", "Publication Rendering Grammar", "图题、配色与风格"):
            self.assertIn(token, pack)
        for text in (pack, module):
            self.assertRegex(text, r"q(?:X|\{x\})_plot\.py")
            self.assertIn("问题X求解结果.xlsx", text)
            self.assertIn("问题X结果深化分析.xlsx", text)
            self.assertIn("结构", text)
        for token in (
            "阈值", "高级图表准入检查", "可以直接承担核心论证",
            "真实互补信息和可读性增益同时存在", "不以 plain 图数量或占比触发返工",
            "不为填写合同凑第二候选", "不要求 hero panel", "不额外生成证据 YAML",
            "无通过标准", "从摘要手工录入数据", "无法支持正文判断", "不设自动视觉评分",
        ):
            self.assertIn(token, module)
        self.assertIn("不设默认配色或默认 palette profile", module)
        self.assertIn("没有蓝红优先或强制中高饱和要求", module)
        self.assertIn("categorical", module)
        self.assertIn("sequential", module)
        self.assertIn("diverging", module)
        self.assertIn("Scientific Figure Synthesis", module)
        self.assertIn("Composite Encoding Preference", module)
        self.assertIn("Figure Portfolio Scientific Quality Gate", module)
        self.assertIn("不设置整体", module)
        self.assertIn("Figure Portfolio Scientific Quality Gate", pack)
        self.assertIn("q1_plot.m", matlab_readme)
        self.assertNotIn("q1_polt.m", matlab_readme)

    def test_model_paper_framework_is_project_memory_not_second_manual(self):
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        for token in (
            "当前有效项目事实、选择、状态与证据位置",
            "## 当前有效口径", "## 论文整体框架", "### 命题与证明规划",
            "当前计划命题数：0", "全文正文正式命题上限：4", "### 核心公式 Trace",
            "### Citation Evidence", "## 各问模型与结果", "#### 当前模型口径",
            "#### 结果摘要", "DOCX/LaTeX 图注", "图型/作用", "## 图表证据链", "正文引用位置",
            "## 同步检查",
        ):
            self.assertIn(token, text)
        self.assertIn("Git", text)
        self.assertIn("stale", text)
        self.assertEqual(text.count("### 全项目数值实现"), 1)
        self.assertEqual(text.count("| 图号 | DOCX/LaTeX 图注 | 图型/作用 | 源工作簿 | 工作表/精确唯一表头 | 绘图程序 | 导出文件 | 正文支撑判断 | 正文引用位置 |"), 1)
        self.assertEqual(text.count("| Figure ID | 本问用途 | 论文位置 |"), 1)
        self.assertIn("- 项目求解后端：", text)
        self.assertIn("- 项目后端选择理由：", text)
        self.assertNotIn("- 已选求解后端 / 选择理由 / 依赖核验：", text)
        self.assertNotIn("MATLAB 图标题", text)
        self.assertNotIn("命题准入检查：", text)
        self.assertNotIn("正文证明默认：", text)

    def test_writing_consumers_delegate_proposition_governance(self):
        reasoning = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        proposition = reasoning["proposition_governance"]
        self.assertEqual(proposition["default_budget"], [0, 4])
        self.assertTrue(proposition["automatic_rejection_over_budget"])
        self.assertEqual(proposition["over_budget_action"], "revise_body_plan_required")
        self.assertEqual(proposition["maximum_body_propositions"], 4)
        self.assertEqual(proposition["count_scope"], "full_paper_body")

        paths = [
            ROOT / "modules/05_writing/docx.md",
            ROOT / "modules/05_writing/latex.md",
            ROOT / "modules/05_writing/ai_cleanup.md",
            ROOT / "modules/06_review_delivery.md",
            ROOT / "packs/artifact/proposition_proof.md",
        ]
        for path in paths:
            text = path.read_text(encoding="utf-8")
            self.assertIn("core/writing_reasoning_contract.yaml", text, str(path))
        adapter = (ROOT / "modules/05_writing/latex.md").read_text(encoding="utf-8")
        self.assertIn("命题治理", adapter)
        self.assertIn("Adapter 不强制独立“核心模型汇总”标题", adapter)
        self.assertEqual(reasoning["adaptive_core_model_summary"]["modes"], ["required", "inline", "not_applicable"])

    def test_core_proof_placement_is_importance_driven_not_length_driven(self):
        reasoning = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        proposition = reasoning["proposition_governance"]
        placement = proposition["proof_placement_rule"]
        self.assertIn("核心证明必须留在正文", placement)
        self.assertIn("不是由长度决定", placement)
        self.assertIn("非核心技术引理", placement)

        pack = (ROOT / "packs/artifact/proposition_proof.md").read_text(encoding="utf-8")
        self.assertIn("证明位置由数学作用决定而不是由长度决定", pack)
        self.assertIn("核心证明较长时", pack)
        self.assertNotIn("超过半页的技术证明通常移附录", pack)
        self.assertNotIn("完整技术证明移附录", pack)

        model_design = (ROOT / "modules/02_model_design.md").read_text(encoding="utf-8")
        self.assertIn("支撑正文主结论的关键证明接在使用位置", model_design)
        self.assertNotIn("把技术引理移附录", model_design)

        protocol = (ROOT / "modules/05_writing/paper_writing_protocol.md").read_text(encoding="utf-8")
        self.assertIn("全文正文数量、准入、证明等级与位置服从", protocol)
        self.assertIn("核心证明不能仅因篇幅较长", protocol)

        cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")
        self.assertIn("公式来源、推导、命题证明、伪代码及求解细节", cleanup)
        self.assertIn("以下内容均逐字保留，包括显示格式与既定位置", cleanup)

        latex = (ROOT / "modules/05_writing/latex.md").read_text(encoding="utf-8")
        self.assertIn("普通正文流中紧接 `hskproof`", latex)
        self.assertIn("不因框高或篇幅把核心证明迁入附录", latex)

        docx = (ROOT / "modules/05_writing/docx.md").read_text(encoding="utf-8")
        self.assertIn("核心证明较长时", docx)
        self.assertNotIn("长技术证明移附录", docx)

        checklist = (ROOT / "templates/writing/docx_check.md").read_text(encoding="utf-8")
        self.assertIn("核心证明是否未因篇幅、难度或分页需要被移附录", checklist)
        self.assertNotIn("长证明移附录时正文仍保留条件", checklist)

        manifest = yaml.safe_load((ROOT / "templates/latex/cumcm/hsk/template_manifest.yaml").read_text(encoding="utf-8"))
        appendix = next(section for section in manifest["paper_skeleton"]["ordered_slots"] if section["id"] == "appendix")
        self.assertIn("核心证明", appendix["note"])
        self.assertIn("不能单独构成", appendix["note"])

        review = review_text(ROOT)
        self.assertIn("篇幅、难度、数量预算和版式不构成外移依据", review)

    def test_docx_checklist_is_framework_aware_without_redefining_hard_rules(self):
        writing = ROOT / "templates/writing"
        self.assertTrue((writing / "docx_check.md").is_file())
        self.assertFalse((writing / "docx_draft_check.md").exists())
        self.assertFalse((writing / "docx_layout_check.md").exists())
        module = (ROOT / "modules/05_writing/docx.md").read_text(encoding="utf-8")
        checklist = (writing / "docx_check.md").read_text(encoding="utf-8")
        self.assertIn("templates/writing/docx_check.md", module)
        self.assertIn("模型论文框架.md", module)
        self.assertIn("未设置整体 `title`/`suptitle`/`sgtitle`", checklist)
        self.assertIn("## 3. Algorithm Trace、命题与证明", checklist)
        self.assertIn("全文正文正式命题总数是否不超过 4 个", checklist)
        self.assertIn("required / inline / not_applicable", checklist)
        self.assertIn("Citation Evidence", checklist)
        self.assertIn("表题是否位于表格正上方", checklist)
        self.assertIn("图题位于图片正下方", checklist)
        self.assertIn("模型评价是否按 Protocol §15 简要说明实际优点与不足", checklist)
        self.assertNotIn("优缺点条目数量是否由实际模型决定", checklist)

    def test_cumcm_hsk_template_has_budgeted_boxed_proposition_environment(self):
        template = ROOT / "templates/latex/cumcm/hsk"
        main = (template / "hsk_main.tex").read_text(encoding="utf-8")
        preamble = (template / "config/preamble.tex").read_text(encoding="utf-8")
        self.assertIn("\\input{config/preamble}", main)
        self.assertIn("\\usepackage[most]{tcolorbox}", preamble)
        self.assertIn("\\newtheorem{proposition}{命题}[section]", preamble)
        self.assertIn("\\renewcommand{\\theproposition}{\\arabic{section}.\\arabic{proposition}}", preamble)
        self.assertIn("\\newenvironment{hskproposition}[1]", preamble)
        self.assertIn("\\newenvironment{hskproof}", preamble)
        self.assertIn("证明：", preamble)
        self.assertIn("全文正文正式命题总数不超过 4 个", preamble)
        self.assertIn("短证明默认自然分段", preamble)
        self.assertNotIn("breakable,", preamble)
        self.assertIn("colback=white", preamble)
        self.assertIn("colframe=black!72", preamble)

    def test_long_core_proof_has_real_ci_render_and_reference_check(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        for token in (
            "Render long core proof pagination and numbering fixture",
            "hsk-long-core-proof",
            "prop:long-core-proof",
            "eq:long-proof-final",
            "python scripts/render_paper.py",
            "final_page > proposition_page",
        ):
            self.assertIn(token, workflow)

    def test_output_contract_keeps_concise_proposition_authority_pointer(self):
        contract = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        proposition = contract["proposition_contract"]
        self.assertEqual(proposition["authority"], "core/writing_reasoning_contract.yaml#proposition_governance")
        self.assertEqual(proposition["latex_outer_environment"], "hskproposition")
        self.assertEqual(proposition["display_numbering"], "arabic_section_dot_arabic_proposition")
        self.assertEqual(proposition["default_budget"], [0, 4])
        self.assertEqual(proposition["over_budget_action"], "revise_body_plan_required")
        self.assertTrue(proposition["automatic_rejection_over_budget"])
        self.assertEqual(proposition["count_scope"], "full_paper_body")

    def test_caption_template_has_no_copyable_fixed_sentence_and_requires_body_reference(self):
        text = (ROOT / "templates/writing/caption_explanation.md").read_text(encoding="utf-8")
        self.assertNotIn("由图X可知，……。这一结果说明", text)
        self.assertNotIn("由表X可知，……。该结果与", text)
        for token in (
            "决定性特征或数值", "关键数值", "原因解释回到模型或已完成检验",
            "显式编号引用", "图~\\ref{...}", "表~\\ref{...}",
        ):
            self.assertIn(token, text)


if __name__ == "__main__":
    unittest.main()
