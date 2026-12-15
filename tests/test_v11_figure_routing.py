"""Exercise physical Figure outputs and their evidence through the normal resolver and synchronizer."""
from pathlib import Path
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
from resolve_runtime import resolve_runtime
import sync_project
import test_runtime_consistency_repairs as fixtures


class FigureRoutingTests(unittest.TestCase):
    def test_roadmap_is_editable_unless_declined_or_using_values(self):
        for text in ("请画全题技术路线图", "绘制全题路线图"):
            plan = resolve_runtime(request=text)
            self.assertIn("editable_mechanism_diagram", plan["intents"])
            self.assertEqual(plan["delivery_scope"], "mechanism")
        for text in ("只讲分析，不画图", "只讲分析，不画技术路线图", "只写问题分析，无需全题路线图"):
            plan = resolve_runtime(request=text)
            self.assertEqual(plan["intents"], ["problem_analysis"])
        for text in ("只改图例", "只改图例，不画技术路线图"):
            plan = resolve_runtime(request=text)
            self.assertEqual(plan["intents"], ["figures"])
            self.assertNotIn("templates/figure/mechanism_contract.md",
                             {row["path"] for row in plan["reading_plan"]["read_now"]})
        plan = resolve_runtime(request="技术路线图依照工作簿数值着色。")
        self.assertEqual(plan["delivery_scope"], "figures")
        plan = resolve_runtime(request="绘制全题技术路线图和误差分布图。")
        self.assertEqual(plan["figure_composition"]["layout"], "separate")

    def test_two_outputs_share_reading_but_not_numerical_qualification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fixtures.MechanismScopeTests().make_project(root)
            before = fixtures.file_bytes(root)
            for request in (
                "为问题一绘制机理图和误差分布图。",
                "同一份题面，请设计这张机理草图和预测误差结果图。现有材料能落到哪里就先做到哪里。",
                "绘制残差图，以及一张机理图。",
                "把机理图与敏感性曲线分别导出。",
                "输出机理图和一张残差直方图。",
            ):
                with self.subTest(request=request):
                    plan = resolve_runtime(request=request, project_root=root, question="Q1")
                    group = plan["figure_composition"]
                    self.assertEqual(group["layout"], "separate")
                    self.assertEqual(group["gate_execution"], "not_assessed_by_router")
                    self.assertTrue(any(g["name"] == "project_sync" and g["delivery_scope"] == "figures"
                                        for g in plan["pre_delivery_gates"]))
                    mechanism, result = group["deliveries"]
                    self.assertEqual(mechanism["delivery_scope"], "mechanism")
                    self.assertEqual(mechanism["evidence_status"], "base_inputs_verified")
                    self.assertEqual(mechanism["missing_verified_artifacts"], [])
                    self.assertEqual(result["delivery_scope"], "figures")
                    self.assertIn("accepted_solution_workbook", result["missing_verified_artifacts"])
                    self.assertIn("validated_results", result["missing_verified_artifacts"])
                    read = {row["path"] for row in plan["reading_plan"]["read_now"]}
                    self.assertTrue({"templates/figure/mechanism_contract.md",
                                     "templates/figure/result_figure_contract.md"} <= read)
            self.assertEqual(fixtures.file_bytes(root), before)

    def test_independent_editable_gates_use_both_scopes_in_execution_order(self):
        request = "绘制可编辑机理图和预测误差图。"
        plan = resolve_runtime(request=request)
        self.assertEqual(plan["figure_composition"]["layout"], "separate")
        self.assertFalse(plan["assurance"]["intent_resolution"]["ambiguity"])
        gates = plan["pre_delivery_gates"]
        self.assertEqual([g["name"] for g in gates].count("semantic_governance"), 1)
        sync = [g for g in gates if g["name"] == "project_sync"]
        self.assertEqual([g["delivery_scope"] for g in sync], ["mechanism", "figures"])
        self.assertIn("--mechanism-spec", sync[0]["command"])
        self.assertNotIn("--write", sync[0]["command"])
        self.assertNotIn("--mechanism-spec", sync[1]["command"])

    def test_one_physical_figure_with_numerical_evidence_never_claims_a_separate_mechanism(self):
        for request in (
            "在可编辑机理图中标注预测误差值。",
            "把机理图和误差分布图合成一张图。",
            "将误差图作为机理图的子图。",
            "机理图依照工作簿数值着色。",
        ):
            with self.subTest(request=request):
                plan = resolve_runtime("editable_mechanism_diagram", request=request,
                                       available_artifacts=["locked_model_spec", "accepted_solution_workbook"])
                composition = plan["figure_composition"]
                self.assertEqual((composition["layout"], plan["delivery_scope"]), ("single_numeric", "figures"))
                self.assertEqual(len(composition["deliveries"]), 1)
                row = composition["deliveries"][0]
                self.assertEqual(row["delivery_scope"], "figures")
                self.assertIn("accepted_solution_workbook", row["missing_verified_artifacts"])
                self.assertEqual(row["evidence_status"], "not_verified")
                self.assertFalse(any(g["delivery_scope"] == "mechanism" for g in plan["pre_delivery_gates"]))
                diagnostics = plan["assurance"]["intent_resolution"]
                self.assertEqual(diagnostics["explicit_intents"], ["editable_mechanism_diagram"])
                self.assertEqual(diagnostics["selected_intents"], plan["intents"])

    def test_without_a_physical_pair_existing_scopes_and_review_only_intent_remain(self):
        for intents, request, scope in (
            ("editable_mechanism_diagram", "只画一张可编辑机理图。", "mechanism"),
            ("figures", "绘制一张误差分布图。", "figures"),
            (["editable_mechanism_diagram", "figures"], "", "figures"),
        ):
            plan = resolve_runtime(intents, request=request)
            self.assertNotIn("figure_composition", plan)
            self.assertEqual(plan["delivery_scope"], scope)
        semantic = resolve_runtime("figures", request="修改模型参数，再画机理图和误差图。")
        self.assertNotIn("figure_composition", semantic)
        self.assertEqual(semantic["reading_plan"]["profile"], "full")

    def test_measured_encodings_via_inferred_and_explicit_routes(self):
        requests = (
            ("画一张可编辑机理图，用线宽表示每条边的实际客流量。", "single_numeric"),
            ("一张可编辑机理图按已验收工作簿中的流量着色。", "single_numeric"),
            ("一张机理图按已验收工作簿中的流量着色。", "single_numeric"),
            ("分别画机理图与误差图。机理图也按工作簿的流量着色。", "separate"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fixtures.MechanismScopeTests().make_project(root)
            for request, layout in requests:
                for intent in (None, "editable_mechanism_diagram"):
                    with self.subTest(request=request, intent=intent):
                        plan = resolve_runtime(intent, request=request, question="Q1", project_root=root)
                        composition = plan["figure_composition"]
                        self.assertEqual(composition["layout"], layout)
                        self.assertEqual(len(composition["deliveries"]), 2 if layout == "separate" else 1)
                        for row in composition["deliveries"]:
                            self.assertEqual(row["delivery_scope"], "figures")
                            self.assertIn("accepted_solution_workbook", row["missing_verified_artifacts"])
                        self.assertEqual([g["delivery_scope"] for g in plan["pre_delivery_gates"]
                                          if g["name"] == "project_sync"], ["figures"])

    def test_physical_encodings_require_current_results_but_layout_and_symbols_do_not(self):
        numerical = (
            "在可编辑机理图上标出平均成本为 25.5 元。",
            "绘制机制图，图中平均成本为 25.5 元。",
            "画张可编辑机理图，用圆的面积表示各站点 2024 年的年吞吐量。",
            "做一张可编辑机理图，箭头旁写上各运输线路的实测货运量。",
            "把已求出的最优分配量标到可编辑机理图的连线上。",
            "在可编辑机理图里用节点大小表示综合指标。",
            "Draw an editable mechanism diagram. Use node area to encode annual output.",
            "Draw an editable mechanism diagram, annotate each edge with its computed allocation.",
            "Draw an editable mechanism diagram. Label the unit cost at $25.50.",
        )
        qualitative = (
            "画可编辑机理图，用颜色区分节点类别。",
            "画可编辑机理图，标注符号 x_i 和 y_2。不要用面积表示年吞吐量。",
            "可编辑机理图用 A4 画布和 2 个面板，标注网格线宽为 2 pt。",
            "画可编辑机理图，标注固定坐标轴宽度为 5 cm。",
            "Draw an editable mechanism diagram. Use color to distinguish node types.",
            "Draw an editable mechanism diagram. Label the font size as 12 pt.",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fixtures.MechanismScopeTests().make_project(root)
            for request in numerical:
                with self.subTest(request=request):
                    plan = resolve_runtime(request=request, question="Q1", project_root=root)
                    group = plan["figure_composition"]
                    self.assertEqual(group["layout"], "single_numeric")
                    row, = group["deliveries"]
                    self.assertEqual(row["delivery_scope"], "figures")
                    self.assertEqual(row["evidence_status"], "missing_current_inputs")
                    self.assertIn("accepted_solution_workbook", row["missing_verified_artifacts"])
            for request in qualitative:
                with self.subTest(request=request):
                    plan = resolve_runtime(request=request, question="Q1", project_root=root)
                    self.assertNotIn("figure_composition", plan)
                    self.assertEqual(plan["delivery_scope"], "mechanism")

    def test_other_positive_actions_and_negative_figure_mentions_keep_their_boundary(self):
        for request, intent in (("先验收工作簿，再画机理图与敏感性曲线。", "returned_workbook_validation"),
                                ("请做敏感性分析，再绘制机理图与敏感性曲线。", "result_analysis")):
            with self.subTest(request=request):
                plan = resolve_runtime(request=request)
                self.assertIn(intent, plan["intents"])
                self.assertNotIn("figure_composition", plan)
        negative = resolve_runtime("editable_mechanism_diagram", request="画可编辑机理图，不要画误差图。")
        self.assertNotIn("figure_composition", negative)

    def test_cross_question_outputs_bind_evidence_to_each_named_question(self):
        from reading_plan_cases import build_project

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            build_project(ROOT, root, "current")
            state_path = root / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_bytes())
            state["subproblems"]["Q2"] = {"depends_on": []}
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            before = fixtures.file_bytes(root)
            for request in ("分别画 Q1 的机理图和 Q2 的误差图。", "为问题一画机理图，为问题二画预测误差图。"):
                with self.subTest(request=request):
                    plan = resolve_runtime(request=request, question="Q1", project_root=root)
                    group = plan["figure_composition"]
                    self.assertEqual(group["layout"], "separate")
                    mechanism, numeric = group["deliveries"]
                    self.assertEqual((mechanism["question"], numeric["question"]), ("Q1", "Q2"))
                    self.assertEqual(mechanism["evidence_status"], "base_inputs_verified")
                    scoped_sync = next(g for g in mechanism["pre_delivery_gates"] if g["name"] == "project_sync")
                    self.assertIn('--mechanism-question "Q1"', scoped_sync["command"])
                    self.assertEqual(numeric["evidence_status"], "missing_current_inputs")
                    self.assertIn("accepted_solution_workbook", numeric["missing_verified_artifacts"])
                    self.assertIn("validated_results", numeric["missing_verified_artifacts"])
            self.assertEqual(fixtures.file_bytes(root), before)

    def test_verification_of_one_exact_spec_cannot_qualify_its_numeric_neighbor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            pure = fixtures.MechanismScopeTests().make_project(root)
            numeric = yaml.safe_load(yaml.safe_dump(pure).replace("q1_occlusion", "q1_numeric"))
            numeric["figure_id"] = "MF-Q1-02"
            numeric["semantic_anchors"]["result_evidence"] = ["问题一求解结果.xlsx#核心指标"]
            numeric["artifact"]["spec_sha256"] = fixtures.GENERATOR.canonical_spec_sha256(numeric)
            numeric_path = numeric["artifact"]["spec_source"]
            (root / numeric_path).write_text(yaml.safe_dump(numeric, allow_unicode=True), encoding="utf-8")
            before = fixtures.file_bytes(root)
            pure_path = pure["artifact"]["spec_source"]
            scoped = sync_project.synchronize(root, delivery_scope="mechanism", mechanism_spec=pure_path, write=True)
            self.assertEqual(scoped["status"], "passed", scoped["issues"])
            self.assertEqual(scoped["mechanism_spec"], pure_path)
            self.assertFalse(scoped["write"])
            self.assertNotIn(numeric_path, scoped["observed_sources"])
            for selected in (None, numeric_path):
                report = sync_project.synchronize(root, delivery_scope="mechanism", mechanism_spec=selected)
                self.assertEqual(report["status"], "failed")
                self.assertTrue(any("数值证据" in issue for issue in report["issues"]), report["issues"])
            absent = sync_project.synchronize(root, delivery_scope="mechanism",
                                               mechanism_spec="figures/source/absent.mechanism.yaml")
            self.assertEqual(absent["status"], "failed")
            for scope, path in (("figures", pure_path), ("mechanism", "../outside.mechanism.yaml")):
                with self.assertRaises(ValueError):
                    sync_project.synchronize(root, delivery_scope=scope, mechanism_spec=path, write=True)
            self.assertEqual(fixtures.file_bytes(root), before)


if __name__ == "__main__":
    unittest.main()
