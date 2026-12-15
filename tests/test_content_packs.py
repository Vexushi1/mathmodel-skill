import unittest
from pathlib import Path

from module06_sources import review_text

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASK_DELIVERABLES = {
    "mechanism": ("连续事件的边界定位", "主工作簿通过验收后", "残差"),
    "optimization": ("原模型回算", "主工作簿通过验收后", "约束违反量"),
    "evaluation": ("每个对象", "得分或等级", "并列"),
    "game_decision": ("策略组合", "偏离收益", "残差"),
    "graph_network": ("逐边流量", "可达性", "容量和守恒"),
    "prediction": ("起报与目标时刻", "真实值", "逐折指标"),
    "scheduling": ("开始与完成时刻", "资源占用", "约束违反量"),
    "simulation": ("逐次结果", "事件日志", "收敛诊断"),
    "spatial": ("空间单元键", "矩阵定义", "效应分解"),
    "statistics_ml": ("样本键与划分", "预测和残差", "聚类归属"),
}


class TestContentPacks(unittest.TestCase):
    def test_task_packs_describe_the_evidence_to_deliver(self):
        for name, outputs in TASK_DELIVERABLES.items():
            with self.subTest(pack=name):
                text = (ROOT / "packs/task" / f"{name}.md").read_text(encoding="utf-8")
                for output in outputs:
                    self.assertIn(output, text)

    def test_route_comparison_template_requires_routes_and_a_structural_comparator_by_default(self):
        text = (ROOT / "templates/problem/model_route_compare.md").read_text(encoding="utf-8")
        self.assertIn("选定主模型后，默认另选一个结构对照", text)
        self.assertIn("取零原因和替代检验", text)
        self.assertIn("main_model", text)
        self.assertIn("回答的具体问题", text)
        self.assertIn("每问比较两条路线", text)
        self.assertIn("求解代价、误差来源和推荐理由", text)
        self.assertNotIn("高级创新/融合", text)
        self.assertNotIn("推荐等级", text)

        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        catalog = manifest["artifact_catalog"]
        self.assertIn("主模型与结构对照", catalog["route_comparison"])
        self.assertIn("默认一个对照", catalog["route_comparison"])
        self.assertIn("按题意、解释力和精度选定的主模型", catalog["selected_models"])

    def test_advanced_method_gate_is_separate_from_classifier_labels(self):
        gate = (ROOT / "packs/task/advanced_method_gate.md").read_text(encoding="utf-8")
        classifier = (ROOT / "packs/task/classifier.md").read_text(encoding="utf-8")
        self.assertIn("核对主模型的七项条件", gate)
        self.assertIn("(advanced_method_gate.md)", classifier)
        sample = yaml.safe_load(classifier.split("```yaml", 1)[1].split("```", 1)[0])["问题一"]
        taxonomy = yaml.safe_load((ROOT / "core/task_taxonomy.yaml").read_text(encoding="utf-8"))
        self.assertIn(sample["classification"]["objective"], taxonomy["objectives"])
        self.assertTrue(set(sample["classification"]["structures"]) <= taxonomy["structures"].keys())
        self.assertEqual(set(sample["capabilities"]), set(taxonomy["capabilities"]))
        self.assertNotIn("capabilities", sample["classification"])

    def test_code_pack_delegates_selected_entries_and_preserves_conditional_folder(self):
        text = (ROOT / "packs/artifact/code.md").read_text(encoding="utf-8")
        for token in (
            "问题X求解/", "per_question.solver_scripts", "问题X求解结果.xlsx",
            "同一项目后端的独立深化入口", "问题X结果深化分析.xlsx", "qX_plot.m",
            "Gate=`required`", "冻结", "无需另交 YAML、运行说明或校验报告",
            "Gate=`not_required`", "代码和工作簿只交主阶段所需项", "同目录", "精确匹配表头",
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
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        authority = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        for heading in ("按证据选图", "拟合与预测", "参数响应与可行域", "优化与权衡"):
            self.assertIn(f"\n## {heading}\n", chart)
        for evidence in ("真实扫描点", "已验收前沿", "同一实例和相同预算",
                         "真实基准", "少量对象", "无量纲指标"):
            self.assertIn(evidence, chart)
        self.assertIn("实际计算并说明水平的置信区间、预测区间才画带", chart)
        self.assertIn("单线、点图、条形或表已说清就采用", authority)
        self.assertIn("图题给出图号、图名及必要统计口径", authority)
        self.assertIn("正式图片不加总标题", authority)
        self.assertIn("删除重复表达", authority)

    def test_figure_pack_uses_adaptive_analysis_and_standard_script_name(self):
        pack = (ROOT / "packs/artifact/figure.md").read_text(encoding="utf-8")
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        matlab = (ROOT / "templates/matlab/README.md").read_text(encoding="utf-8")
        for text in (pack, module):
            for expected in ("qX_plot.py", "qX_plot.m", "模型论文框架.md",
                             "问题X求解结果.xlsx", "问题X结果深化分析.xlsx"):
                self.assertIn(expected, text)
        self.assertIn("需要深化证据时再取已验收的", pack)
        self.assertIn("只画主结果可直接读已验主表", module)
        self.assertIn("缺少相应工作簿或记录就暂缓该图", module)
        self.assertIn("坐标和统计口径相容", module)
        self.assertIn("改完重看成图", module)
        self.assertIn("04_figure_evidence.md#将批准图片写入论文", pack)
        self.assertIn("q1_plot.m", matlab)
        self.assertNotIn("q1_polt.m", matlab)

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
        self.assertNotIn("Legacy approved semantic hash", text)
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
            ROOT / "modules/06_review/content_review.md",
            ROOT / "packs/artifact/proposition_proof.md",
        ]
        for path in paths:
            text = path.read_text(encoding="utf-8")
            self.assertIn("core/writing_reasoning_contract.yaml", text, str(path))
        adapter = (ROOT / "modules/05_writing/latex.md").read_text(encoding="utf-8")
        self.assertIn("命题治理", adapter)
        self.assertIn("displayed / inline / omitted`，沿用本问标题", adapter)
        self.assertEqual(reasoning["adaptive_core_model_summary"]["semantic_summary_mode"]["values"],
                         ["required", "inline", "not_applicable"])

    def test_core_proof_placement_is_importance_driven_not_length_driven(self):
        reasoning = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        proposition = reasoning["proposition_governance"]
        placement = proposition["proof_placement_rule"]
        self.assertIn("核心证明必须留在正文", placement)
        self.assertIn("不是由长度决定", placement)
        self.assertIn("非核心技术引理", placement)

        pack = (ROOT / "packs/artifact/proposition_proof.md").read_text(encoding="utf-8")
        self.assertIn("支撑模型成立、关键变换、可行性、边界或核心结论的证明紧接使用位置，在正文完整展开", pack)
        self.assertIn("核心证明较长时", pack)
        self.assertNotIn("超过半页的技术证明通常移附录", pack)
        self.assertNotIn("完整技术证明移附录", pack)

        model_design = (ROOT / "modules/02_model_design.md").read_text(encoding="utf-8")
        self.assertIn("支撑正文主结论的关键证明接在使用位置", model_design)
        self.assertNotIn("把技术引理移附录", model_design)

        protocol = (ROOT / "modules/05_writing/paper_writing_protocol.md").read_text(encoding="utf-8")
        self.assertIn("全文正文的正式命题连同共享章节及各问合计最多 4 个", protocol)
        self.assertIn("支撑主结论的证明随正文，补充引理或重复的技术演算可放附录", protocol)

        cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")
        self.assertIn("公式来源、推导、命题证明、伪代码及求解细节", cleanup)
        self.assertIn("以下内容均逐字保留，包括显示格式与既定位置", cleanup)

        latex = (ROOT / "modules/05_writing/latex.md").read_text(encoding="utf-8")
        self.assertIn("普通正文流中紧接 `hskproof`", latex)
        self.assertIn("完整展开、自然分页", latex)

        docx = (ROOT / "modules/05_writing/docx.md").read_text(encoding="utf-8")
        self.assertIn("核心证明较长时", docx)
        self.assertNotIn("长技术证明移附录", docx)

        checklist = (ROOT / "templates/writing/docx_check.md").read_text(encoding="utf-8")
        self.assertIn("核心证明是否在正文完整展开并自然分页", checklist)
        self.assertNotIn("长证明移附录时正文仍保留条件", checklist)

        manifest = yaml.safe_load((ROOT / "templates/latex/cumcm/hsk/template_manifest.yaml").read_text(encoding="utf-8"))
        appendix = next(section for section in manifest["paper_skeleton"]["ordered_slots"] if section["id"] == "appendix")
        self.assertIn("核心证明", appendix["note"])
        self.assertIn("不能单独构成", appendix["note"])

        review = review_text(ROOT)
        self.assertIn("核心证明保留在正文", review)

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
        self.assertIn("| 算法与证明 |", checklist)
        self.assertIn("全文正文正式命题总数是否不超过 4 个", checklist)
        self.assertIn("required / inline / not_applicable", checklist)
        self.assertIn("Citation Evidence", checklist)
        self.assertIn("表题是否位于表格正上方", checklist)
        self.assertIn("图题位于图片正下方", checklist)
        self.assertIn("paper_writing_protocol.md#完成评价与结论并整理附录)简要说明实际优点与不足", checklist)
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
