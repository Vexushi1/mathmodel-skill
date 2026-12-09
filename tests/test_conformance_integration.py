"""Current opt-in conformance routes and source bindings."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import model_code_conformance as audit
from resolve_runtime import resolve_runtime
from test_model_code_conformance import fixture, declare, save, bytes_in


class OptInTests(unittest.TestCase):
    def test_new_route_is_readonly_and_does_not_generate_numerical_artifacts(self):
        plan = resolve_runtime("conformance_audit")
        self.assertEqual(plan["modules"], [])
        self.assertEqual([gate["name"] for gate in plan["pre_delivery_gates"]], ["model_code_conformance"])
        self.assertEqual(plan["terminal_outputs"], ["conformance_report"])
        self.assertFalse(plan["task_code_execution_allowed"])
        self.assertNotIn("--write", plan["pre_delivery_gates"][0]["command"])

    def test_standard_routes_do_not_load_conformance(self):
        for intent in ("new_problem_design", "code_and_solution", "latex", "figures", "editable_mechanism_diagram", "returned_workbook_validation"):
            plan = resolve_runtime(intent, objective="optimization")
            self.assertNotIn("core/model_code_conformance_contract.yaml", plan["load_order"])
            self.assertNotIn("model_code_conformance", [gate["name"] for gate in plan["pre_delivery_gates"]])

    def test_policy_bytes_mutation_is_rejected_not_just_project_mutation(self):
        with tempfile.TemporaryDirectory() as project, tempfile.TemporaryDirectory() as skill:
            root, copied = Path(project), Path(skill)
            state, _, _ = fixture(root)
            declare(root, state)
            for relative in audit.POLICY_SOURCES:
                destination = copied / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((ROOT / relative).read_bytes())
            original = audit._mapping_issues
            def concurrent(*args, **kwargs):
                result = original(*args, **kwargs)
                path = copied / audit.CONTRACT
                path.write_bytes(path.read_bytes() + b"\n# changed during inspection\n")
                return result
            with patch.object(audit, "ROOT", copied), patch.object(audit, "_mapping_issues", side_effect=concurrent):
                report = audit.inspect_project(root, "Q1", "primary")
            self.assertEqual(report["status"], "blocked", report)

    def test_matlab_nested_functions_are_not_silently_treated_as_flat(self):
        with tempfile.TemporaryDirectory() as project:
            root = Path(project)
            state, _, _ = fixture(root, "matlab", extra="function z = outer(x)\nfunction y = inner(x)\ny = x;\nend\nz = inner(x);\nend\n")
            report = audit.inspect_project(root, "Q1", "primary", inventory=True)
            self.assertEqual(report["status"], "not_assessed", report)
            self.assertTrue(any("nested" in item for item in report["review_required"]))
            anchor = next(row for row in report["source_symbols"] if row["symbol"] == "<module>")
            mappings = [{"id": f"MC{i}", "model_ref": selector, "relation": "direct", "rationale": "synthetic unknown structure",
                         "anchors": [{k:anchor[k] for k in ("path", "symbol", "sha256")}]} for i,selector in enumerate(report["model_selectors"],1)]
            state["subproblems"]["Q1"]["implementation_conformance"] = {"primary": {
                "protocol_version":"1.0.0","question":"Q1","stage":"primary",**report["binding"],"mappings":mappings,"reverse_review":[]}}
            save(root,state)
            self.assertEqual(audit.inspect_project(root,"Q1","primary")["status"], "needs_review")

    def test_current_sib_change_cannot_be_hidden_by_rebinding_only_source(self):
        with tempfile.TemporaryDirectory() as project:
            root = Path(project)
            state, _, _ = fixture(root)
            declare(root, state)
            path=root/"模型论文框架.md"
            path.write_text(path.read_text(encoding="utf-8").replace("q = h * (u - ambient)", "q = u - ambient"),encoding="utf-8")
            self.assertEqual(audit.inspect_project(root,"Q1","primary")["status"],"blocked")

    def test_config_uses_captured_source_bytes_not_a_second_unbound_file_read(self):
        for backend in ("python", "matlab"):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as project:
                root=Path(project); state,_,_=fixture(root,backend); declare(root,state)
                with patch.object(audit.stage_code, "parse_stage_config", side_effect=AssertionError("unexpected second source-config read")):
                    report=audit.inspect_project(root,"Q1","primary")
                self.assertEqual(report["status"],"structure_verified",report)

    def test_nonexecutable_is_an_explicit_mathematical_review_boundary(self):
        with tempfile.TemporaryDirectory() as project:
            root=Path(project); state,_,_=fixture(root); record=declare(root,state)
            record["mappings"][0].update(relation="non_executable",anchors=[],rationale="source assumption, not executable")
            save(root,state); before=bytes_in(root)
            report=audit.inspect_project(root,"Q1","primary")
            self.assertEqual(report["status"],"needs_review",report)
            self.assertEqual(before,bytes_in(root))


if __name__ == "__main__":
    unittest.main()
