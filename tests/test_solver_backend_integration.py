"""Backend routing and packaging with current, executed numerical receipts."""
from copy import deepcopy
import io
from pathlib import Path
import sys
import tempfile
import unittest

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import project_snapshot as snapshot
import sync_project as sync
from resolve_runtime import resolve_runtime
from runtime_assurance import hydrate_project_context
from analysis_prerequisites import primary_issues
from submission_requirements import reproducibility_requirements
from validate_model_paper_framework import _implementation_anchor_issues
from tests.current_receipt_fixture import (
    deliver_stage, file_hash, instantiate_stage, load_state, promote_stage,
    replace_config, run_python_stage, save_state,
)
from tests.current_receipt_smoke import prepare as prepare_native_source, prepare_project
from tests.current_package_fixture import attach_package_paper, compile_fixture, complete_project
from tests.current_paper_fixture import scalar_approval, scalar_framework, scalar_identity
from tests.test_audit_package_completeness import archive, VALIDATOR
from tests.test_v900_state_transitions import state_with_dependency


def qualified_fixture(root, *, helper=False):
    prepare_project(root, "python")
    code, config, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.py",
                                       "问题一求解/问题一求解.py")
    if helper:
        auxiliary = code.parent / "helper.py"
        auxiliary.write_text("def coefficient(value):\n    return value\n", encoding="utf-8", newline="\n")
        config["code_dependencies"].append({"path": auxiliary.relative_to(root).as_posix(),
                                             "sha256": file_hash(auxiliary)})
        source = code.read_text(encoding="utf-8").replace("from stage_run import StageRun",
                    "from stage_run import StageRun\nfrom helper import coefficient as checked_coefficient")
        # The helper participates in the numerical input, keeping the same scalar equation.
        source = source.replace('solution = rhs / coefficient',
                                'coefficient = checked_coefficient(coefficient)\n    solution = rhs / coefficient', 1)
        if "checked_coefficient(coefficient)" not in source:
            raise AssertionError("Current solver no longer exposes the coefficient calculation")
        code.write_text(replace_config(source, config), encoding="utf-8", newline="\n")
    deliver_stage(root, code)
    candidate = run_python_stage(root, code, {"model": root / "model.json"})
    issues, _, state = promote_stage(root, candidate)
    if issues:
        raise AssertionError(issues)
    state["project"]["competition"] = "CUMCM"
    state["subproblems"]["Q1"].update(
        classification={"objective": "explanation", "structures": []},
        result_analysis_status="not_required",
        result_analysis_requirement_reason="Only the supplied scalar equation is claimed",
    )
    save_state(root, state)
    return state


def accept_analysis(root):
    state = load_state(root)
    entry = state["subproblems"]["Q1"]
    entry.update(result_analysis_status="required",
                 result_analysis_requirement_reason="Check the supplied coefficient scenarios",
                 analysis_methods=["参数敏感性"])
    save_state(root, state)
    code, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_analysis.py",
        "问题一求解/问题一结果深化分析.py", updates={
            "primary_workbook_sha256": file_hash(root / entry["solution_workbook"])})
    deliver_stage(root, code)
    candidate = run_python_stage(root, code, {"model": root / "model.json"})
    issues, _, state = promote_stage(root, candidate)
    if issues:
        raise AssertionError(issues)
    return code, state


class SolverBackendIntegrationTests(unittest.TestCase):
    def assert_retired_receipts_unqualified(self, root, original, stage):
        field = "workbook" if stage == "preprocessing" else (
            "solution_workbook" if stage == "primary" else "result_analysis_workbook")
        holder = original["preprocessing"] if stage == "preprocessing" else original["subproblems"]["Q1"]
        workbook = root / holder[field]
        original_bytes = workbook.read_bytes()
        rejected = {"preprocessing_workbook", "accepted_preprocessing_workbook"} if stage == "preprocessing" else (
            {"accepted_solution_workbook", "validated_results"} if stage == "primary" else
            {"accepted_result_analysis_workbook", "validated_results"})
        self.assertTrue(rejected <= set(hydrate_project_context(root)["verified_artifacts"]))
        for version in (None, "1.1.0", "99.0.0"):
            with self.subTest(stage=stage, version=version):
                book = openpyxl.load_workbook(io.BytesIO(original_bytes))
                try:
                    sheet = book["运行配置"]
                    row = next(row for row in sheet if row[0].value == "run_receipt_version")
                    if version is None:
                        sheet.delete_rows(row[0].row)
                    else:
                        row[1].value = version
                    book.save(workbook)
                finally:
                    book.close()
                # A persisted old-format record must fail even when its registered byte hash matches.
                state = deepcopy(original)
                digest = file_hash(workbook)
                if stage == "preprocessing":
                    state["preprocessing"]["workbook_sha256"] = digest
                else:
                    entry = state["subproblems"]["Q1"]
                    for hashes in ("artifact_hashes", "validated_artifact_hashes"):
                        entry[hashes][field] = digest
                save_state(root, state)
                before = {path.relative_to(root).as_posix(): path.read_bytes()
                          for path in root.rglob("*") if path.is_file()}
                if stage == "primary":
                    self.assertTrue(primary_issues(root, state, entry))
                verified = set(hydrate_project_context(root)["verified_artifacts"])
                self.assertFalse(rejected & verified, verified)
                self.assertEqual(before, {path.relative_to(root).as_posix(): path.read_bytes()
                                          for path in root.rglob("*") if path.is_file()})

    def test_current_state_cannot_qualify_retired_primary_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.assert_retired_receipts_unqualified(root, qualified_fixture(root), "primary")

    def test_current_state_cannot_qualify_retired_analysis_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            qualified_fixture(root)
            _, state = accept_analysis(root)
            self.assert_retired_receipts_unqualified(root, state, "analysis")

    def test_current_state_cannot_qualify_retired_preprocessing_receipts(self):
        from tests.test_solver_backend_preprocessing import prepare_model_preprocessing

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code, _, bindings = prepare_model_preprocessing(root)
            candidate = run_python_stage(root, code, bindings)
            issues, _, state = promote_stage(root, candidate)
            self.assertEqual(issues, [])
            self.assert_retired_receipts_unqualified(root, state, "preprocessing")

    def test_omitted_and_auto_backend_share_current_neutral_output_roles(self):
        kwargs = {"objective": "optimization", "available_artifacts": ["locked_model_spec"]}
        omitted = resolve_runtime("code_and_solution", **kwargs)
        explicit = resolve_runtime("code_and_solution", solver_backend="auto", **kwargs)
        self.assertEqual(omitted["solver_backend"], explicit["solver_backend"])
        self.assertEqual(omitted["terminal_outputs"], explicit["terminal_outputs"])
        for plan in (omitted, explicit):
            self.assertIn("primary_code", plan["terminal_outputs"])
            roles = [role for field in ("module_terminal_outputs", "terminal_outputs",
                                       "available_after_modules", "available_after_plan")
                     for role in plan[field]]
            roles.extend(role for gate in plan["pre_delivery_gates"]
                         for field in ("inputs", "outputs") for role in gate[field])
            self.assertFalse({"python_code", "stage_python_code"}.intersection(roles))
            self.assertIn("solver_backend_selection", plan["missing_prerequisites"])
            self.assertIsNone(plan["solver_backend"]["resolved"])
            self.assertFalse(plan["solver_backend"]["selection_complete"])
            for resource in ("templates/code/current/q1_solver.py", "templates/code/current/q1_solver.m"):
                self.assertNotIn(resource, plan["load_order"])

    def test_retired_python_artifact_roles_are_rejected_before_project_reconciliation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            qualified_fixture(root)
            self.assertIn("accepted_solution_workbook", hydrate_project_context(root)["verified_artifacts"])
            before = {path.relative_to(root).as_posix(): path.read_bytes()
                      for path in root.rglob("*") if path.is_file()}
            for retired, current in (("python_code", "primary_code"), ("stage_python_code", "stage_code")):
                for project in (None, root):
                    with self.subTest(role=retired, project=project):
                        with self.assertRaises(ValueError) as caught:
                            resolve_runtime("code_and_solution", project_root=project,
                                            question="Q1" if project else None,
                                            available_artifacts=iter(["locked_model_spec", retired]))
                        self.assertIn(retired, str(caught.exception))
                        self.assertIn(current, str(caught.exception))
            self.assertEqual(before, {path.relative_to(root).as_posix(): path.read_bytes()
                                      for path in root.rglob("*") if path.is_file()})

    def test_selected_matlab_loads_only_the_current_stage_template(self):
        plan = resolve_runtime("code_and_solution", objective="optimization", solver_backend="matlab",
                               available_artifacts=["locked_model_spec"])
        self.assertIn("templates/code/current/q1_solver.m", plan["templates"])
        self.assertNotIn("templates/code/current/q1_analysis.m", plan["templates"])
        self.assertNotIn("python_code", plan["terminal_outputs"])
        self.assertFalse(plan["task_code_execution_allowed"])
        self.assertTrue(any(item["path"] == "templates/code/current/q1_solver.m" for item in plan["reading_plan"]["read_now"]))

    def test_matlab_solve_does_not_infer_a_figure_intent(self):
        plan = resolve_runtime(request="MATLAB求解", objective="optimization", solver_backend="matlab")
        self.assertNotIn("figures", plan["intents"])
        with self.assertRaisesRegex(ValueError, "no workflow intent"):
            resolve_runtime(request="MATLAB")

    def test_selected_state_wins_over_conflicting_new_preference_without_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            qualified_fixture(root)
            before = (root / "state/project_state.yaml").read_bytes()
            plan = resolve_runtime("figures", project_root=root, question="Q1", solver_backend="matlab")
            self.assertEqual(plan["solver_backend"]["resolved"], "python")
            self.assertEqual(plan["assurance"]["status"], "review_required")
            self.assertTrue(any("requested backend" in issue for issue in plan["assurance"]["context"]["conflicts"]))
            self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())

    def test_current_state_is_respected_when_cli_omits_backend(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            qualified_fixture(root)
            plan = resolve_runtime("figures", project_root=root, question="Q1")
            self.assertEqual(plan["solver_backend"]["resolved"], "python")
            self.assertFalse(any("templates/code/matlab" in path for path in plan["load_order"]))

    def test_noncurrent_state_cannot_qualify_an_accepted_primary(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            original = qualified_fixture(root)
            self.assertIn("validated_results", hydrate_project_context(root, "Q1")["verified_artifacts"])
            for version in (None, "1.1.0", "99.0.0"):
                with self.subTest(version=version):
                    state = deepcopy(original)
                    if version is None:
                        state["project"].pop("evidence_format")
                    else:
                        state["project"]["evidence_format"] = version
                    save_state(root, state)
                    before = {path.relative_to(root).as_posix(): path.read_bytes()
                              for path in root.rglob("*") if path.is_file()}
                    self.assertTrue(primary_issues(root, state, state["subproblems"]["Q1"]))
                    verified = hydrate_project_context(root, "Q1")["verified_artifacts"]
                    self.assertNotIn("accepted_solution_workbook", verified)
                    self.assertNotIn("validated_results", verified)
                    self.assertEqual(before, {path.relative_to(root).as_posix(): path.read_bytes()
                                              for path in root.rglob("*") if path.is_file()})

    def test_noncurrent_state_cannot_qualify_an_accepted_preprocessing_workbook(self):
        from tests.test_solver_backend_preprocessing import prepare_model_preprocessing

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code, _, bindings = prepare_model_preprocessing(root)
            candidate = run_python_stage(root, code, bindings)
            issues, _, original = promote_stage(root, candidate)
            self.assertEqual(issues, [])
            self.assertIn("accepted_preprocessing_workbook", hydrate_project_context(root)["verified_artifacts"])
            for version in (None, "1.1.0", "99.0.0"):
                with self.subTest(version=version):
                    state = deepcopy(original)
                    if version is None:
                        state["project"].pop("evidence_format")
                    else:
                        state["project"]["evidence_format"] = version
                    save_state(root, state)
                    before = {path.relative_to(root).as_posix(): path.read_bytes()
                              for path in root.rglob("*") if path.is_file()}
                    verified = hydrate_project_context(root)["verified_artifacts"]
                    self.assertNotIn("accepted_preprocessing_workbook", verified)
                    self.assertNotIn("preprocessing_workbook", verified)
                    self.assertEqual(before, {path.relative_to(root).as_posix(): path.read_bytes()
                                              for path in root.rglob("*") if path.is_file()})

    def test_helper_drift_blocks_runtime_before_sync_and_uses_primary_event(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = qualified_fixture(root, helper=True)
            self.assertIn("validated_results", hydrate_project_context(root, "Q1")["verified_artifacts"])
            entry = state["subproblems"]["Q1"]
            delivered = deepcopy(entry["solver_execution"])
            (root / "问题一求解/helper.py").write_text("def coefficient(value):\n    return value + 1\n", encoding="utf-8")
            self.assertNotIn("validated_results", hydrate_project_context(root, "Q1")["verified_artifacts"])
            observed, paths, issues = snapshot._solver_observations(
                root, "问题一", entry, project_backend="python", current_state=True)
            self.assertTrue(issues)
            current = {"key": "Q1", "chinese_name": "问题一", "artifact_hashes": dict(entry["artifact_hashes"]),
                       "primary_code_sha256": file_hash(paths["primary"]), "solver_execution_observed": observed,
                       "project_backend": "python"}
            self.assertIn("primary_code_changed", sync._snapshot_transition_events(entry, current))
            sync._apply_snapshot_to_state(root, state, current)
            self.assertEqual(delivered, state["subproblems"]["Q1"]["solver_execution"])
            self.assertIn("primary_code", state["subproblems"]["Q1"]["stale_layers"])

    def test_analysis_bundle_drift_does_not_invalidate_primary_qualification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            qualified_fixture(root)
            code, _ = accept_analysis(root)
            self.assertIn("validated_results", hydrate_project_context(root, "Q1")["verified_artifacts"])
            code.write_text(code.read_text(encoding="utf-8") + "\n# edited after execution\n", encoding="utf-8")
            verified = hydrate_project_context(root, "Q1")["verified_artifacts"]
            self.assertIn("accepted_solution_workbook", verified)
            self.assertNotIn("validated_results", verified)

    def test_package_requires_executed_solver_and_all_helpers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, questions=1)
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            numerical = {"问题一求解/问题一求解.py", "问题一求解/stage_run.py", "问题一求解/role_inputs.py"}
            self.assertTrue(numerical <= required)
            self.assertEqual(VALIDATOR.validate_package(root, archive(root))["status"], "passed")
            for missing in numerical:
                self.assertEqual(VALIDATOR.validate_package(root, archive(root, omit=[missing]))["status"], "failed")

    def test_trace_current_matlab_anchor_checks_role_and_function(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            prepare_native_source(root, "matlab")
            entry = load_state(root)["subproblems"]["Q1"]
            self.assertEqual(entry["primary_execution_status"], "awaiting_user_execution")
            anchor = entry["code"] + "#q1_solver"
            self.assertEqual(_implementation_anchor_issues(anchor, entry, root, project_backend="matlab"), [])
            self.assertTrue(_implementation_anchor_issues(entry["code"] + "#missing_function", entry, root,
                                                           project_backend="matlab"))
            self.assertTrue(_implementation_anchor_issues("问题一求解/q1_plot.m", entry, root,
                                                           project_backend="matlab"))
            code = root / entry["code"]
            code.write_text(code.read_text(encoding="utf-8") + "\n%{\nfunction ghost()\n%}\n", encoding="utf-8")
            deliver_stage(root, code)
            entry = load_state(root)["subproblems"]["Q1"]
            self.assertEqual(_implementation_anchor_issues(anchor, entry, root, project_backend="matlab"), [])
            self.assertTrue(_implementation_anchor_issues(entry["code"] + "#ghost", entry, root,
                                                           project_backend="matlab"))

    def test_selection_reason_change_does_not_invalidate_current_result(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = qualified_fixture(root)
            entry = state["subproblems"]["Q1"]
            state["execution"]["solver_backend_selection_reason"] = "Updated explanation, identical source"
            observed, paths, issues = snapshot._solver_observations(
                root, "问题一", entry, project_backend="python", current_state=True)
            self.assertEqual(issues, [])
            current = {"artifact_hashes": dict(entry["artifact_hashes"]),
                       "primary_code_sha256": file_hash(paths["primary"]), "solver_execution_observed": observed,
                       "project_backend": "python"}
            self.assertEqual(sync._snapshot_transition_events(entry, current), [])

    def test_same_backend_result_dependencies_propagate_source_drift(self):
        for backend in ("python", "matlab"):
            for event in ("primary_code_changed", "analysis_code_changed"):
                with self.subTest(backend=backend, event=event):
                    state = state_with_dependency("result")
                    state["execution"] = {"solver_backend": backend,
                                          "solver_backend_selection_reason": "Synthetic whole-problem review"}
                    report = sync.STATE_TRANSITIONS.apply_transition(
                        state, event=event, source_question="Q1", contract=sync.STATE_TRANSITION_CONTRACT)
                    q2 = state["subproblems"]["Q2"]
                    self.assertEqual("Q2" in report["affected_questions"], event == "primary_code_changed")
                    self.assertEqual(q2["human_model_approval_status"], "approved")
                    self.assertEqual(q2["primary_execution_status"], "pending" if event == "primary_code_changed" else "accepted")

    def test_current_python_cannot_lose_metadata_to_evade_bundle_consumers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = qualified_fixture(root, helper=True)
            identity = scalar_identity()
            state["subproblems"]["Q1"].update(scalar_approval(identity))
            member, = state["subproblems"]["Q1"]["solver_execution"]["primary"]["input_members"]
            member["distributable"] = True
            (root / "模型论文框架.md").write_text(scalar_framework(identity), encoding="utf-8")
            save_state(root, state)
            state = attach_package_paper(root, questions=1)
            compile_fixture(root, state)
            entry = state["subproblems"]["Q1"]
            code = root / entry["code"]
            helper = code.parent / "helper.py"
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            self.assertIn(helper.relative_to(root).as_posix(), required)

            entry.pop("solver_execution")
            save_state(root, state)
            required, issues = reproducibility_requirements(root, state)
            self.assertIn(helper.relative_to(root).as_posix(), required)
            self.assertTrue(issues, issues)
            observed, paths, issues = snapshot._solver_observations(
                root, "问题一", entry, project_backend="python", current_state=True)
            self.assertTrue(issues)
            current = {"artifact_hashes": dict(entry["artifact_hashes"]),
                       "primary_code_sha256": file_hash(code), "solver_execution_observed": observed,
                       "project_backend": "python"}
            self.assertIn("primary_code_changed", sync._snapshot_transition_events(entry, current))
            self.assertTrue(_implementation_anchor_issues("unresolvable legacy prose", entry, root,
                                                           project_backend="python"))


if __name__ == "__main__":
    unittest.main()
