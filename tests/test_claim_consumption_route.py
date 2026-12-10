"""Current paper inspection stays read-only and formal resources follow selection."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from resolve_runtime import resolve_runtime


class ClaimConsumptionRouteTests(unittest.TestCase):
    def test_explicit_route_is_read_only_and_exposes_one_tool(self):
        plan = resolve_runtime("claim_consumption_audit")
        self.assertEqual(plan["modules"], [])
        self.assertEqual(plan["terminal_outputs"], ["claim_consumption_report"])
        self.assertEqual([gate["name"] for gate in plan["pre_delivery_gates"]], ["claim_consumption"])
        self.assertFalse(plan["task_code_execution_allowed"])
        self.assertFalse(plan["sync_required_before_delivery"])
        self.assertEqual(plan["reading_plan"]["tool_interfaces"][0]["name"], "claim_consumption")
        self.assertIn("core/claim_consumption_contract.yaml", plan["load_order"])
        self.assertNotIn("--write", plan["pre_delivery_gates"][0]["command"])

    def test_inferred_route_does_not_select_b1_or_writing(self):
        plan = resolve_runtime(request="论文主张消费核验")
        self.assertEqual(plan["intents"], ["claim_consumption_audit"])
        self.assertEqual(plan["assurance"]["intent_resolution"]["selected_intents"], ["claim_consumption_audit"])

    def test_ordinary_routes_and_b1_do_not_gain_b2_resource_or_gate(self):
        for intent in (
            "claim_evidence_audit", "new_problem_design", "code_and_solution",
            "returned_workbook_validation", "result_analysis", "figures", "latex", "review",
        ):
            with self.subTest(intent=intent):
                plan = resolve_runtime(intent, objective="optimization")
                self.assertNotIn("claim_consumption", [gate["name"] for gate in plan["pre_delivery_gates"]])
                self.assertNotIn("core/claim_consumption_contract.yaml", plan["load_order"])
                self.assertNotIn("scripts/claim_consumption.py", plan["load_order"])

    def test_manifest_command_and_output_are_inspection_only(self):
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        gate = manifest["utility_gates"]["claim_consumption"]
        self.assertEqual(gate["path"], "scripts/claim_consumption.py")
        self.assertEqual(gate["outputs"], ["claim_consumption_report"])
        self.assertNotIn("--tex-main", gate["command"])
        self.assertNotIn("--write", gate["command"])

    def test_selected_audit_plans_do_not_inject_a_default_latex_entrypoint(self):
        example = yaml.safe_load((ROOT / "state/project_state.example.yaml").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "state").mkdir()
            for carrier, entrypoint in (("latex", "final_latex/paper.tex"),
                                        ("docx", "draft_docx/paper.docx")):
                with self.subTest(carrier=carrier):
                    state = deepcopy(example)
                    state["paper_framework"]["claim_consumption_policy"] = {
                        "protocol_version": "2.0.0",
                        "paper_source": {"format": carrier, "entrypoint": entrypoint},
                        "required_consumptions": [{"claim_id": "answer",
                                                   "fragment_kinds": ["question_result_text"]}],
                    }
                    (root / "state/project_state.yaml").write_text(
                        yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
                    plan = resolve_runtime("claim_consumption_audit", project_root=root)
                    command = plan["pre_delivery_gates"][0]["command"]
                    self.assertNotIn("--tex-main", command)
                    self.assertNotIn("final_latex/main.tex", command)
                    self.assertFalse(plan["task_code_execution_allowed"])

    def test_formal_resources_require_current_record_and_selected_scope(self):
        example = yaml.safe_load((ROOT / "state/project_state.example.yaml").read_text(encoding="utf-8"))
        current = {
            "protocol_version": "2.0.0",
            "paper_source": {"format": "latex", "entrypoint": "final_latex/main.tex"},
            "required_consumptions": [{"claim_id": "answer", "fragment_kinds": ["question_result_text"]}],
            "figure_bindings": [],
        }
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            (project / "state").mkdir()
            state_path = project / "state/project_state.yaml"
            for policy in (
                None,
                current,
                {**current, "protocol_version": "1.0.0", "mode": "observe"},
                {**current, "protocol_version": "1.1.0", "mode": "propagate"},
                {**current, "protocol_version": "1.2.0", "mode": "enforce_latex_text"},
                {**current, "protocol_version": "1.3.0", "mode": "enforce_latex_text_and_figure_chain"},
                {**current, "protocol_version": "1.4.0", "mode": "enforce_latex_text_and_figure_chain"},
                {**current, "protocol_version": "1.5.0", "mode": "enforce_selected_paper_claim_chain"},
                {**current, "protocol_version": "9.0.0"},
                {**current, "mode": None},
            ):
                state = deepcopy(example)
                if policy is not None:
                    state["paper_framework"]["claim_consumption_policy"] = policy
                state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
                plan = resolve_runtime("latex", project_root=project)
                gates = [gate["name"] for gate in plan["pre_delivery_gates"]]
                self.assertIn("project_sync", gates)
                self.assertNotIn("claim_consumption", gates)
                enabled = policy == current
                self.assertEqual("claim_consumption_integration" in plan, enabled)
                self.assertEqual("core/claim_consumption_contract.yaml" in plan["load_order"], enabled)
                self.assertEqual("scripts/claim_consumption.py" in plan["load_order"], enabled)
                if enabled:
                    self.assertEqual(plan["claim_consumption_integration"]["human_semantic_coverage"],
                                     "not_assessed")
                    self.assertNotIn("mode", plan["claim_consumption_integration"])
                    self.assertIn("modules/04_figure_evidence.md", plan["load_order"])
                    self.assertIn("scripts/latex_delivery.py", plan["load_order"])
                    self.assertEqual(
                        plan["claim_consumption_integration"]["scope"],
                        "declared_static_selected_latex_text_and_figure_chain",
                    )
                    figures = resolve_runtime("figures", project_root=project)
                    self.assertNotIn("claim_consumption_integration", figures)


if __name__ == "__main__":
    unittest.main()
