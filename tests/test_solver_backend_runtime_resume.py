"""Resume actual current results; historical records remain read-only diagnostics."""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from project_snapshot import _solver_observations
import stage_code
from resolve_runtime import resolve_runtime
from resolve_workflow import resolve_workflow
from tests.current_receipt_fixture import instantiate_stage, deliver_stage, load_state, save_state
from tests.test_project_backend_migrate import make_unselected_project, make_current_accepted_project
from tests.solver_backend_mixed_smoke import python_primary
from semantic_identity import inspect_question_semantics, question_sections
from sync_project import synchronize
from tests import test_solver_backends as solver_fixtures
from tests.test_sync_project import framework_text, write_state
from tests.test_v900_semantic_identity_binding import (
    framework, identity, structured_question, write_project,
)


def string_values(value):
    if isinstance(value, dict):
        return {text for child in value.values() for text in string_values(child)}
    if isinstance(value, list):
        return {text for child in value for text in string_values(child)}
    return {value} if isinstance(value, str) else set()


def legacy_primary_project(root: Path, *, analysis_backend: str | None = None):
    directory = root / "问题一求解"
    directory.mkdir()
    code = directory / "问题一求解.py"
    code.write_text("def main():\n    return 1\n", encoding="utf-8")
    workbook = directory / "问题一求解结果.xlsx"
    workbook.write_bytes(b"synthetic hash-only route evidence; not a numerical workbook")
    hashes = {"primary_code": hashlib.sha256(code.read_bytes()).hexdigest(),
              "solution_workbook": hashlib.sha256(workbook.read_bytes()).hexdigest()}
    entry = structured_question()
    entry.update(
        classification={"objective": "optimization", "structures": []},
        status="solved", code=code.relative_to(root).as_posix(),
        primary_code_sha256=hashes["primary_code"],
        primary_execution_status="accepted", result_quality_status="passed",
        result_analysis_status="pending", analysis_execution_status="pending",
        solution_workbook=workbook.relative_to(root).as_posix(),
        artifact_hashes=hashes, validated_artifact_hashes=dict(hashes),
    )
    if analysis_backend:
        entry["solver_execution"] = {"analysis": {
            "backend": analysis_backend, "selection_reason": "Required analysis library",
        }}
    write_project(root, state_question=entry, framework_text=framework(identity()))
    return entry


def canonical_primary_project(root: Path, backend: str, *, accepted: bool = True):
    if accepted:
        if backend != "python":
            raise ValueError("Accepted native MATLAB cases use the actual native smoke artifacts")
        state = make_current_accepted_project(root)
    else:
        state = make_unselected_project(root)
        state["project"]["current_phase"] = "solve_validate"
        state["execution"].update(solver_backend=backend, solver_backend_selection_reason="Synthetic whole-project routing fixture")
        state["data"]["sources"][0]["name"] = "model"
        entry = state["subproblems"]["Q1"]
        inspected = inspect_question_semantics(question_sections((root / "模型论文框架.md").read_text(encoding="utf-8"))["Q1"], "Q1")
        entry.update(structured_question(inspected["identity"]))
        entry.update(semantic_text_hash=inspected["semantic_text_hash"], validated_semantic_revision=entry["semantic_revision"])
        entry["capabilities"].update(has_explicit_constraints=False, requires_feasibility_check=False, requires_equilibrium_residual=True)
        save_state(root, state)
        extension = ".py" if backend == "python" else ".m"
        filename = "问题一求解.py" if backend == "python" else "q1_solver.m"
        code, _, _ = instantiate_stage(root, ROOT / "templates/code/current" / ("q1_solver" + extension), "问题一求解/" + filename)
        deliver_stage(root, code)
        state = load_state(root)
    state["subproblems"]["Q1"].update(result_analysis_requirement_reason="检查系数变化对标量解的影响", analysis_methods=["参数敏感性"])
    save_state(root, state)
    return state["subproblems"]["Q1"]


class SolverBackendRuntimeResumeTests(unittest.TestCase):
    def test_current_python_resume_without_new_parameters_uses_root_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            canonical_primary_project(root, "python", accepted=False)
            plan = resolve_runtime(request="继续求解", project_root=root, question="Q1")
        self.assertIn("modules/03_solve_validate.md", plan["modules"])
        self.assertIn("primary_code", plan["terminal_outputs"])
        self.assertEqual(plan["solver_backend"]["resolved"], "python")
        self.assertEqual(plan["solver_backend"]["stage"], "primary")
        self.assertEqual(plan["assurance"]["status"], "pass")

    def test_full_workflow_resumes_real_primary_and_keeps_matlab_plan_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            canonical_primary_project(root, "python")
            before = (root / "state/project_state.yaml").read_bytes()
            plan = resolve_runtime("full_workflow", project_root=root, question="Q1")
            self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())
        self.assertIn("modules/03_result_analysis.md", plan["modules"])
        self.assertNotIn("modules/03_solve_validate.md", plan["modules"])
        self.assertEqual(plan["solver_backend"]["stage"], "analysis")
        self.assertEqual(plan["solver_backend"]["resolved"], "python")
        self.assertEqual(plan["assurance"]["status"], "pass")
        self.assertIn("templates/code/current/q1_analysis.py", plan["templates"])
        native_plan = resolve_workflow("result_analysis", solver_backend="matlab",
            available_artifacts=["locked_model_spec", "accepted_solution_workbook"])
        self.assertIn("templates/code/current/q1_analysis.m", native_plan["templates"])
        self.assertNotIn("templates/code/current/q1_solver.m", native_plan["templates"])
        self.assertNotIn("templates/code/current/q1_analysis.py", native_plan["templates"])
        for interface in (plan["pre_delivery_gates"], plan["reading_plan"]["tool_interfaces"]):
            self.assertIn("stage_code", string_values(interface))
        self.assertFalse({"python_code", "stage_python_code"} & string_values(plan))

    def test_selected_question_cannot_finalize_with_incomplete_project_results(self):
        from semantic_identity import inspect_question_semantics, question_sections

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            canonical_primary_project(root, "python")
            state_path = root / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            q1 = state["subproblems"]["Q1"]
            q1.update(result_analysis_status="not_required",
                      result_analysis_requirement_reason="No additional claims require analysis")
            q2 = {"status": "designed", "depends_on": [{"question": "Q1", "kind": "result"}]}
            state["subproblems"]["Q2"] = q2

            def write_state_and_resolve():
                state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
                original = state_path.read_bytes()
                plan = resolve_runtime(("full_workflow", "latex"), project_root=root, question="Q1")
                self.assertEqual(state_path.read_bytes(), original)
                return plan

            def assert_waits_for(plan, artifact):
                self.assertIn("validated_results", plan["assurance"]["artifact_assurance"]["effective_artifacts"])
                self.assertIn(f"full_workflow_resume:Q2:{artifact}", plan["missing_prerequisites"])
                self.assertIsNone(plan["delivery_scope"])
                self.assertEqual(plan["modules"], [])
                self.assertEqual(plan["pre_delivery_gates"], [])
                self.assertEqual(plan["reading_plan"]["tool_interfaces"], [])
                self.assertFalse(plan["terminal_outputs"])

            assert_waits_for(write_state_and_resolve(), "accepted_solution_workbook")

            payload = inspect_question_semantics(question_sections(
                (root / "模型论文框架.md").read_text(encoding="utf-8"))["Q1"], "Q1")["identity"]
            payload["question"] = "Q2"
            payload["dependencies"] = [{"question": "Q1", "kind": "result"}]
            payload["data_scope"].append({"id": "D2", "source": q1["solution_workbook"], "role": "Q1解作为右端项"})
            payload["objective"] = {"kind": "solve", "expression": "a*x=Q1.solution"}
            payload["constraints"] = [{"id": "C1", "expression": "a*x=Q1.solution"}]
            question_framework = ("### Q2：第二问\n#### 当前模型口径\n<!-- HSK_SEMANTIC_IDENTITY_BEGIN Q2 -->\n```yaml\n"
                + yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
                + "```\n<!-- HSK_SEMANTIC_IDENTITY_END Q2 -->\n#### 结果摘要\n维护样例待求解。\n")
            framework_path = root / "模型论文框架.md"
            framework_path.write_text(framework_path.read_text(encoding="utf-8") + "\n" + question_framework, encoding="utf-8")
            semantic = inspect_question_semantics(question_sections(question_framework)["Q2"], "Q2")
            q2.update(model_challenge_status="passed", human_model_approval_status="approved",
                semantic_revision=1, validated_semantic_revision=1, approved_semantic_revision=1,
                semantic_identity_schema_version="1.0.0", semantic_text_hash=semantic["semantic_text_hash"],
                semantic_identity_hash=semantic["semantic_identity_hash"],
                validated_semantic_identity_hash=semantic["semantic_identity_hash"],
                approved_semantic_identity_hash=semantic["semantic_identity_hash"],
                capabilities={"requires_equilibrium_residual": True})
            save_state(root, state)
            python_primary(root, "问题二", True)
            state = load_state(root)
            q1, q2 = state["subproblems"]["Q1"], state["subproblems"]["Q2"]
            q2.update(result_analysis_requirement_reason="Need a parameter sensitivity assessment", analysis_methods=["parameter_sensitivity"])

            assert_waits_for(write_state_and_resolve(), "validated_results")
            q2["result_analysis_status"] = "not_required"
            q2.pop("result_analysis_requirement_reason")
            q2.pop("analysis_methods")
            assert_waits_for(write_state_and_resolve(), "validated_results")

            q2["result_analysis_requirement_reason"] = "The accepted result needs no additional claims"
            final = write_state_and_resolve()
            self.assertEqual(final["delivery_scope"], "submission")
            self.assertIn("modules/05_writing/latex.md", final["modules"])
            self.assertIn("submission_package_validation",
                          [gate["name"] for gate in final["pre_delivery_gates"]])
            # A loaded question-level workflow must name Qn. This rejection
            # must not mutate State or silently choose an unfinished sibling.
            state_before = state_path.read_bytes()
            with self.assertRaisesRegex(ValueError, r"--question Qn"):
                resolve_runtime("full_workflow", project_root=root)
            self.assertEqual(state_path.read_bytes(), state_before)

            # A scoped full_workflow (without an additional latex intent) can
            # finalize only after every registered question is qualified.
            scoped = resolve_runtime("full_workflow", project_root=root, question="Q1")
            self.assertEqual(state_path.read_bytes(), state_before)
            self.assertEqual(scoped["delivery_scope"], "submission")
            self.assertIn("submission_package_validation",
                          [gate["name"] for gate in scoped["pre_delivery_gates"]])

    def test_full_workflow_requires_project_evidence_before_finalizing(self):
        legacy = ("accepted_solution_workbook", "validated_results")
        self.assertEqual(resolve_runtime("full_workflow", available_artifacts=legacy)["delivery_scope"],
                         "submission")
        with tempfile.TemporaryDirectory() as temp:
            plan = resolve_runtime("full_workflow", project_root=Path(temp), available_artifacts=legacy)
        self.assertIsNone(plan["delivery_scope"])
        self.assertIn("full_workflow_resume:project_state", plan["missing_prerequisites"])
        self.assertEqual(plan["pre_delivery_gates"], [])

    def test_explicit_analysis_request_cannot_override_project_backend(self):
        for intent in ("result_analysis", "full_workflow"):
            with self.subTest(intent=intent), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                canonical_primary_project(root, "python")
                before = (root / "state/project_state.yaml").read_bytes()
                plan = resolve_runtime(intent, project_root=root, question="Q1", solver_backend="matlab")
                self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())
                self.assertEqual(plan["solver_backend"]["stage"], "analysis")
                self.assertEqual(plan["solver_backend"]["resolved"], "python")
                self.assertEqual(plan["assurance"]["status"], "review_required")
                self.assertTrue(any("requested backend matlab conflicts" in issue for issue in
                                    plan["assurance"]["context"]["conflicts"]))
                self.assertIn("templates/code/current/q1_analysis.py", plan["templates"])
                self.assertNotIn("templates/code/current/q1_analysis.m", plan["templates"])

    def test_mixed_legacy_analysis_is_diagnostic_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            legacy_primary_project(root, analysis_backend="matlab")
            before = (root / "state/project_state.yaml").read_bytes()
            plan = resolve_runtime("result_analysis", project_root=root, question="Q1", solver_backend="python")
            self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())
        self.assertIsNone(plan["solver_backend"]["resolved"])
        self.assertEqual(plan["assurance"]["status"], "review_required")
        self.assertTrue(any("historical numerical declarations require explicit project migration" in issue
                            for issue in plan["assurance"]["context"]["conflicts"]))

    def test_selection_only_empty_directory_does_not_fail_design_sync(self):
        for backend in ("python", "matlab"):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "问题一求解").mkdir()
                (root / "模型论文框架.md").write_text(framework_text(), encoding="utf-8")
                write_state(root, status="designed", phase="model_design")
                state_path = root / "state/project_state.yaml"
                state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
                entry = state["subproblems"]["Q1"]
                state["execution"] = {"solver_backend": backend,
                                      "solver_backend_selection_reason": "Synthetic whole-problem review"}
                state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
                before = state_path.read_bytes()
                observed, paths, issues = _solver_observations(
                    root, "问题一", entry, project_backend=backend, current_state=True)
                self.assertEqual((observed, paths, issues), ({}, {"primary": None, "analysis": None}, []))
                report = synchronize(root, write=False, delivery_scope="design")
                self.assertEqual(report["issues"], [])
                self.assertEqual(before, state_path.read_bytes())

    def test_registered_missing_entry_still_fails_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "问题一求解").mkdir()
            entry = {"code": "问题一求解/q1_solver.m", "primary_code_sha256": "a" * 64,
                     "solver_execution": {"primary": {"bundle_sha256": "a" * 64}}}
            observed, paths, issues = _solver_observations(
                root, "问题一", entry, project_backend="matlab", current_state=True)
        self.assertIsNone(paths["primary"])
        self.assertTrue(observed["primary"]["binding_issues"])
        self.assertTrue(any("已登记阶段入口不存在" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
