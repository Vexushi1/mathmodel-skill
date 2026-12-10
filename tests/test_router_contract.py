import copy
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def load_resolver():
    spec = importlib.util.spec_from_file_location(
        "router_contract_planner", ROOT / "scripts/workflow_plan.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestRouterContract(unittest.TestCase):
    def setUp(self):
        self.router = yaml.safe_load(
            (ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8")
        )
        self.resolver = load_resolver()

    def test_bootstrap_and_execution_routes_exist(self):
        self.assertEqual(self.router["bootstrap"], "core/bootstrap.yaml")
        self.assertIn("project_sync", self.router["routing"])
        self.assertIn("returned_workbook_validation", self.router["routing"])
        self.assertEqual(
            self.router["execution_contract"]["formal_delivery_gates"],
            ["semantic_governance", "project_sync"],
        )
        self.assertNotIn("code_stage_gates", self.router["execution_contract"])
        self.assertEqual(
            self.router["execution_contract"]["code_delivery_gates"],
            ["semantic_governance", "model_approval", "code_delivery"],
        )
        for name in ("data_preprocessing", "full_solution", "full_workflow",
                     "code_and_solution", "result_analysis", "validation"):
            self.assertNotIn("pre_delivery_gates", self.router["routing"][name], name)
        self.assertFalse(
            self.router["execution_contract"]["task_code_execution_allowed"]
        )

    def test_code_plus_figures_without_lock_stops_at_model_approval(self):
        plan = self.resolver.build_plan(
            ["code_and_solution", "figures"],
            objective="optimization",
            structures=["stochastic"],
            competition="CUMCM",
        )
        self.assertIn("modules/02_model_design.md", plan["modules"])
        self.assertNotIn("modules/03_solve_validate.md", plan["modules"])
        self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
        self.assertNotIn("modules/04_figure_evidence.md", plan["modules"])
        self.assertEqual(plan["delivery_scope"], "design")
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance"],
        )
        self.assertNotIn("primary_code", plan["terminal_outputs"])
        self.assertIn("proposed_model_spec", plan["terminal_outputs"])
        self.assertIn("model_approval_brief", plan["terminal_outputs"])
        self.assertIn("awaiting_model_approval", plan["terminal_outputs"])
        self.assertTrue(plan["pause_for_model_approval"])
        self.assertEqual(plan["pause_state"], "awaiting_model_approval")
        self.assertFalse(plan["task_code_execution_allowed"])

    def test_code_plus_figures_with_locked_model_stops_at_primary_user_gate(self):
        plan = self.resolver.build_plan(
            ["code_and_solution", "figures"],
            objective="optimization",
            structures=["stochastic"],
            competition="CUMCM",
            available_artifacts=["locked_model_spec"],
        )
        self.assertIn("modules/03_solve_validate.md", plan["modules"])
        self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
        self.assertNotIn("modules/04_figure_evidence.md", plan["modules"])
        self.assertEqual(plan["delivery_scope"], "code")
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance", "model_approval", "code_delivery"],
        )
        self.assertIn("primary_code", plan["terminal_outputs"])
        self.assertIn("awaiting_user_execution", plan["terminal_outputs"])
        self.assertFalse(plan["pause_for_model_approval"])
        self.assertTrue(plan["pause_for_user_execution"])
        self.assertEqual(plan["pause_state"], "awaiting_user_execution")

    def test_unknown_competition_and_unclassified_problem_use_generic_fallback(self):
        plan = self.resolver.build_plan(
            "new_problem_design",
            competition="Synthetic Contest",
        )
        self.assertIn("packs/competition/auto.md", plan["packs"])
        self.assertIn("packs/task/classifier.md", plan["packs"])
        self.assertFalse(plan["sync_required_before_delivery"])
        self.assertNotIn(
            "project_sync",
            [item["name"] for item in plan["pre_delivery_gates"]],
        )

    def test_design_scope_does_not_run_final_delivery_gates(self):
        plan = self.resolver.build_plan(
            "new_problem_design",
            competition="Synthetic Contest",
            available_artifacts=["locked_model_spec"],
        )
        self.assertEqual(plan["delivery_scope"], "design")
        self.assertEqual(plan["pre_delivery_gates"], [])
        self.assertFalse(plan["sync_required_before_delivery"])

    def test_nonformal_route_has_no_gate(self):
        plan = self.resolver.build_plan("problem_analysis")
        self.assertEqual(plan["pre_delivery_gates"], [])
        self.assertFalse(plan["sync_required_before_delivery"])
        self.assertNotIn("sync_report", plan["available_after_plan"])

    def test_request_inference_respects_primary_gate_after_lock(self):
        from resolve_runtime import resolve_runtime

        plan = resolve_runtime(
            request="继续求解问题三并生成MATLAB敏感性图",
            objective="optimization",
            structures=["stochastic"],
            available_artifacts=["locked_model_spec"],
        )
        self.assertIn("modules/03_solve_validate.md", plan["modules"])
        self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
        self.assertNotIn("modules/04_figure_evidence.md", plan["modules"])
        self.assertTrue(plan["pause_for_user_execution"])
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance", "model_approval", "code_delivery"],
        )

    def test_result_analysis_without_primary_or_lock_stops_at_model_approval(self):
        plan = self.resolver.build_plan(
            "result_analysis", objective="prediction", structures=["temporal"]
        )
        self.assertFalse(plan["dependency_closure_applied"])
        self.assertIn("modules/02_model_design.md", plan["modules"])
        self.assertNotIn("modules/03_solve_validate.md", plan["modules"])
        self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
        self.assertNotIn("primary_code", plan["module_terminal_outputs"])
        self.assertTrue(plan["pause_for_model_approval"])
        self.assertEqual(plan["pause_state"], "awaiting_model_approval")

    def test_result_analysis_with_lock_but_no_primary_returns_primary_code(self):
        plan = self.resolver.build_plan(
            "result_analysis",
            objective="prediction",
            structures=["temporal"],
            available_artifacts=["locked_model_spec"],
        )
        self.assertTrue(plan["dependency_closure_applied"])
        self.assertIn("modules/03_solve_validate.md", plan["modules"])
        self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
        self.assertIn("primary_code", plan["module_terminal_outputs"])
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance", "model_approval", "code_delivery"],
        )

    def test_result_analysis_reuses_accepted_primary_workbook_without_retroactive_approval(self):
        plan = self.resolver.build_plan(
            "result_analysis",
            objective="prediction",
            structures=["temporal"],
            available_artifacts=[
                "accepted_solution_workbook",
                "result_quality_report",
            ],
        )
        self.assertTrue(plan["dependency_closure_applied"])
        self.assertNotIn("modules/03_solve_validate.md", plan["modules"])
        self.assertIn("modules/03_result_analysis.md", plan["modules"])
        self.assertIn("result_analysis_code", plan["module_terminal_outputs"])
        self.assertTrue(plan["pause_for_user_execution"])
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance", "code_delivery"],
        )

    def test_full_workflow_continues_after_both_workbooks_are_accepted(self):
        plan = self.resolver.build_plan(
            "full_workflow",
            objective="optimization",
            structures=["stochastic"],
            competition="CUMCM",
            available_artifacts=[
                "solution_workbook",
                "accepted_solution_workbook",
                "result_quality_report",
                "result_analysis_workbook",
                "accepted_result_analysis_workbook",
                "validated_results",
            ],
        )
        expected = [
            "modules/04_figure_evidence.md",
            "modules/05_writing/latex.md",
            "modules/05_writing/ai_cleanup.md",
            "modules/05_latex_compile_quality.md",
            "modules/06_review_delivery.md",
        ]
        for module in expected:
            self.assertIn(module, plan["modules"])
        positions = [plan["modules"].index(module) for module in expected]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("modules/03_solve_validate.md", plan["modules"])
        self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
        self.assertEqual(plan["delivery_scope"], "submission")
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance", "project_sync", "submission_package_validation"],
        )
        self.assertFalse(plan["pause_for_user_execution"])
        self.assertTrue(plan["sync_required_before_delivery"])

    def test_direct_full_submission_runs_provenance_gate_last(self):
        plan = self.resolver.build_plan("full_submission", competition="CUMCM")
        self.assertEqual(plan["delivery_scope"], "submission")
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance", "project_sync", "submission_package_validation"],
        )
        self.assertTrue(plan["sync_required_before_delivery"])
        self.assertIn("validated_submission_package", plan["terminal_outputs"])

    def test_g17_multi_formal_intents_deduplicate_only_identical_gate_names(self):
        plan = self.resolver.build_plan(
            ["figures", "full_submission"],
            competition="CUMCM",
        )
        gates = plan["pre_delivery_gates"]
        gate_names = [gate["name"] for gate in gates]
        expected = [
            "semantic_governance",
            "project_sync",
            "submission_package_validation",
        ]

        self.assertEqual(gate_names, expected)
        self.assertEqual(len(gate_names), len(set(gate_names)))
        self.assertEqual(plan["delivery_scope"], "submission")
        self.assertEqual(
            [gate["delivery_scope"] for gate in gates],
            ["submission"] * len(expected),
        )
        by_name = {gate["name"]: gate for gate in gates}
        self.assertNotEqual(
            by_name["project_sync"]["inputs"],
            by_name["submission_package_validation"]["inputs"],
        )
        self.assertNotEqual(
            by_name["project_sync"]["path"],
            by_name["submission_package_validation"]["path"],
        )

    def test_current_classification_keeps_objective_and_structure_packs(self):
        plan = self.resolver.build_plan(
            "full_solution", objective="optimization", structures=["physical_mechanism"],
            capabilities=["has_explicit_constraints"],
        )
        self.assertEqual(plan["classification"], {
            "objective": "optimization", "structures": ["physical_mechanism"],
            "capabilities": ["has_explicit_constraints"],
        })
        self.assertIn("packs/task/mechanism.md", plan["packs"])
        self.assertIn("packs/task/optimization.md", plan["packs"])

    def test_planner_requires_nonempty_explicit_intents(self):
        with self.assertRaises(TypeError):
            self.resolver.build_plan()
        for intents in (None, [], (), "", " "):
            with self.subTest(intents=intents):
                with self.assertRaisesRegex(ValueError, "intents must be explicit and nonempty"):
                    self.resolver.build_plan(intents)

    def test_planner_rejects_retired_and_runtime_only_arguments(self):
        for arguments in (
            {"primary": "mechanism"}, {"primary": None},
            {"secondary": ["optimization"]}, {"secondary": []}, {"secondary": None},
            {"request": None}, {"figure_request": None}, {"solver_backend": None},
        ):
            with self.subTest(arguments=arguments):
                with self.assertRaisesRegex(TypeError, next(iter(arguments))):
                    self.resolver.build_plan("problem_analysis", **arguments)

    def test_artifact_roles_are_current_and_keep_empty_input_distinct(self):
        self.assertIsNone(self.resolver.validate_artifact_roles(None))
        self.assertEqual(self.resolver.validate_artifact_roles([]), ())
        for retired, current in (("python_code", "primary_code"), ("stage_python_code", "stage_code")):
            with self.subTest(retired=retired):
                with self.assertRaisesRegex(ValueError, f"{retired}; use {current}"):
                    self.resolver.build_plan("code_and_solution", available_artifacts=[retired])
        absent = self.resolver.build_plan("problem_analysis", available_artifacts=None)
        empty = self.resolver.build_plan("problem_analysis", available_artifacts=[])
        self.assertFalse(absent["dependency_closure_applied"])
        self.assertTrue(empty["dependency_closure_applied"])
        current = self.resolver.build_plan(
            "code_and_solution", available_artifacts=["locked_model_spec", "primary_code", "stage_code"],
        )
        self.assertIn("primary_code", current["terminal_outputs"])
        self.assertIn("stage_code", current["available_after_modules"])
        self.assertNotIn("solver_backend", current)

    def test_explicit_empty_route_gates_override_code_defaults_in_a_plan(self):
        router = copy.deepcopy(self.router)
        router["routing"]["code_and_solution"]["pre_delivery_gates"] = []
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "router.yaml"
            path.write_text(yaml.safe_dump(router), encoding="utf-8")
            plan = self.resolver.build_plan(
                "code_and_solution", available_artifacts=["locked_model_spec"], router_path=path,
            )
        self.assertEqual(plan["delivery_scope"], "code")
        self.assertIn("modules/03_solve_validate.md", plan["modules"])
        self.assertEqual(plan["pause_state"], "awaiting_user_execution")
        self.assertEqual(plan["pre_delivery_gates"], [])

    def test_code_gate_defaults_are_required_only_when_inherited(self):
        gates = self.resolver.route_pre_delivery_gates
        self.assertEqual(gates({"delivery_scope": "design"}, {}), [])
        self.assertEqual(gates({"delivery_scope": "code", "pre_delivery_gates": []}, {}), [])
        for contract in ({}, {"code_delivery_gates": None}, {"code_delivery_gates": "one"},
                         {"code_delivery_gates": [""]}, {"code_delivery_gates": [None]}):
            with self.subTest(contract=contract):
                with self.assertRaisesRegex(ValueError, "execution_contract.code_delivery_gates"):
                    gates({"delivery_scope": "code"}, {"execution_contract": contract})
        with self.assertRaisesRegex(ValueError, "pre_delivery_gates"):
            gates({"delivery_scope": "code", "pre_delivery_gates": None}, self.router)

    def test_runtime_segment_preserves_gate_override_precedence(self):
        router = {
            "execution_contract": {"code_delivery_gates": ["shared_first", "shared_second"]},
            "routing": {"code_route": {"delivery_scope": "code"}},
            "runtime_segments": {"pending": {"canonical_route": "code_route"}},
        }
        inherited = self.resolver.runtime_segment("pending", router)
        self.assertEqual(inherited["pre_delivery_gates"], ["shared_first", "shared_second"])
        inherited["pre_delivery_gates"].append("local_change")
        self.assertEqual(router["execution_contract"]["code_delivery_gates"], ["shared_first", "shared_second"])
        router["routing"]["code_route"]["pre_delivery_gates"] = ["route_gate"]
        self.assertEqual(self.resolver.runtime_segment("pending", router)["pre_delivery_gates"], ["route_gate"])
        router["runtime_segments"]["pending"]["pre_delivery_gates"] = []
        self.assertEqual(self.resolver.runtime_segment("pending", router)["pre_delivery_gates"], [])

    def test_proposition_pack_is_lazy(self):
        ordinary = self.resolver.build_plan(
            "model_selection", objective="optimization"
        )
        proof = self.resolver.build_plan("proposition_proof")
        self.assertNotIn("packs/artifact/proposition_proof.md", ordinary["packs"])
        self.assertIn("packs/artifact/proposition_proof.md", proof["packs"])
        self.assertEqual(
            [item["name"] for item in ordinary["pre_delivery_gates"]],
            ["semantic_governance"],
        )
        self.assertTrue(ordinary["pause_for_model_approval"])


if __name__ == "__main__":
    unittest.main()
