"""Behavioral regressions for default paper drafts and explicit review carriers."""
import importlib.util
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_runtime():
    scripts = str(ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location("resolve_runtime", ROOT / "scripts/resolve_runtime.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class PaperRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_runtime()
        cls.router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))

    def assert_route_matches_explicit(self, request, intent):
        plan = self.runtime.resolve_runtime(request=request, competition="CUMCM")
        expected = self.runtime.resolve_runtime(intent, competition="CUMCM")
        for field in ("intents", "delivery_scope", "modules", "terminal_outputs", "pre_delivery_gates"):
            self.assertEqual(plan[field], expected[field], (request, field))
        self.assertFalse(plan["task_code_execution_allowed"])
        return plan

    def test_generic_paper_drafts_reach_latex_with_existing_outputs_and_gates(self):
        for request in ("请写论文草稿", "请写草稿论文", "用 LaTeX 写论文草稿"):
            with self.subTest(request=request):
                plan = self.assert_route_matches_explicit(request, "latex")
                self.assertIn("core/writing_runtime_contract.yaml", plan["load_order"])
                self.assertIn("latex_source", plan["terminal_outputs"])
                self.assertNotIn("docx_draft", plan["terminal_outputs"])
                stages = [stage["id"] for stage in plan["writing_runtime"]["authoring_sequence"]]
                self.assertLess(stages.index("draft_semantic_review"), stages.index("ai_cleanup"))
                self.assertLess(stages.index("ai_cleanup"), stages.index("latex_assembly_audit_and_compile"))

    def test_explicit_word_docx_survive_accumulated_generic_paper_keywords(self):
        requests = (
            "请写 Word 论文草稿", "请写 Word论文草稿", "输出 DOCX 草稿论文",
            "输出DOCX草稿论文", "用 word 写论文草稿",
            "用 Word 写论文草稿、草稿论文并编译论文、形成终稿论文",
        )
        for request in requests:
            with self.subTest(request=request):
                plan = self.assert_route_matches_explicit(request, "docx")
                self.assertIn("docx_draft", plan["terminal_outputs"])
                self.assertNotIn("latex_source", plan["terminal_outputs"])

    def test_explicit_api_paper_intent_overrides_opposite_carrier_keywords(self):
        for intent, request in (("docx", "用 LaTeX 写论文草稿"), ("latex", "用 Word 写论文草稿")):
            with self.subTest(intent=intent):
                plan = self.runtime.resolve_runtime(intent, request=request, competition="CUMCM")
                expected = self.runtime.resolve_runtime(intent, competition="CUMCM")
                self.assertEqual(plan["intents"], [intent])
                self.assertEqual(plan["delivery_scope"], intent)
                self.assertEqual(plan["pre_delivery_gates"], expected["pre_delivery_gates"])
                self.assertEqual(plan["terminal_outputs"], expected["terminal_outputs"])
                self.assertEqual(plan["assurance"]["intent_resolution"]["confidence_score"], 1.0)

    def test_two_named_carriers_keep_specificity_and_explicit_multi_intent(self):
        request = "用 Word 和 LaTeX 写论文草稿"
        plan = self.runtime.resolve_runtime(request=request, competition="CUMCM")
        diagnostics = plan["assurance"]["intent_resolution"]
        candidates = {row["intent"]: row for row in diagnostics["inferred_candidates"]}
        self.assertEqual(set(candidates), {"docx", "latex"})
        self.assertGreater(candidates["latex"]["score"], candidates["docx"]["score"])
        self.assertEqual(plan["intents"], ["latex"])
        explicit = self.runtime.resolve_runtime(["docx", "latex"], request=request, competition="CUMCM")
        self.assertEqual(explicit["intents"], ["docx", "latex"])

    def test_bare_drafts_and_ascii_substrings_do_not_create_paper_routes(self):
        for request in ("请润色这份草稿", "请改代码注释草稿", "password", "wording", "WordCount", "xDOCXy"):
            with self.subTest(request=request):
                with self.assertRaisesRegex(ValueError, "no workflow intent resolved"):
                    self.runtime.resolve_runtime(request=request)
        self.assert_route_matches_explicit("请写 password 的论文草稿", "latex")
        self.assert_route_matches_explicit("请修复 pdflatex 编译", "latex")

    def test_carrier_disambiguation_does_not_override_unrelated_routes(self):
        selected, _ = self.runtime.resolve_intent_assurance([], "请终审并评分审稿 Word 文档", self.router)
        self.assertEqual(selected, ["review"])
        for intent, request in (("full_workflow", "请完成全流程"), ("review", "请终审论文检查"),
                                ("algorithm_presentation", "请写论文算法伪代码")):
            with self.subTest(intent=intent):
                plan = self.runtime.resolve_runtime(request=request, objective="optimization", competition="CUMCM")
                expected = self.runtime.resolve_runtime(intent, objective="optimization", competition="CUMCM")
                for field in ("intents", "delivery_scope", "pre_delivery_gates", "pause_for_model_approval",
                              "pause_for_user_execution", "task_code_execution_allowed"):
                    self.assertEqual(plan[field], expected[field], field)

    def test_explicit_paper_intent_does_not_union_other_keyword_matches(self):
        request = "Word论文草稿并展示伪代码"
        plan = self.runtime.resolve_runtime("latex", request=request, competition="CUMCM")
        self.assertEqual(plan["intents"], ["latex"])
        explicit = self.runtime.resolve_runtime(["latex", "algorithm_presentation"],
                                                request=request, competition="CUMCM")
        self.assertEqual(explicit["intents"], ["latex", "algorithm_presentation"])


if __name__ == "__main__":
    unittest.main()
