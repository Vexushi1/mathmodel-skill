"""Project-level solver policy at the current delivery and receipt boundary.

The executed scalar program is the repository's isolated maintenance fixture,
not a competition model or a claim about native MATLAB execution.
"""
from __future__ import annotations

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
import shlex
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analysis_prerequisites as PREREQUISITES
from execution_scale import normalize_scale_plan, scale_plan_sha256
from primary_quality_specification import normalize_specification, specification_sha256
from resolve_runtime import resolve_runtime
from runtime_assurance import hydrate_project_context
from semantic_identity import inspect_question_semantics, question_sections
import validate_code_delivery as DELIVERY
import validate_user_execution as RECEIPT
from tests.test_copied_support_source_closure import instantiate, replace_once, rewrite_config
from tests.test_solver_backend_end_to_end import prepare as prepare_matlab
from tests.test_v900_semantic_identity_binding import framework, identity as generic_identity, structured_question
from tests.current_receipt_fixture import promote_stage
from tests.test_audit_analysis_boundaries import receipt_tree


def identity():
    payload = generic_identity()
    payload.update(
        research_object="标量线性方程维护样例",
        data_scope=[{"id": "D1", "source": "input.json", "role": "模型参数"}],
        variables=[{"id": "V1", "symbol": "x", "role": "decision", "domain": "real"}],
        parameters=[{"id": "P1", "symbol": "a", "unit": "1"}, {"id": "P2", "symbol": "b", "unit": "1"}],
        assumptions=[{"id": "A1", "statement": "a 非零，a 和 b 为有限实数"}],
        objective={"sense": "minimize", "expression": "(a*x-b)^2"},
        constraints=[{"id": "C1", "expression": "a*x=b"}],
        algorithm_semantics={"model_family": "linear_equation", "solver_role": "direct_division"},
    )
    return payload


class ProjectDeliveryReceiptTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.code, self.config = instantiate(self.root, minimal=True)
        self.state_path = self.root / "state/project_state.yaml"
        state = self.state()
        state["execution"] = {
            "solver_backend": "python",
            "solver_backend_selection_reason": "全题数值需求及环境已审视",
        }
        state["subproblems"]["Q1"]["solver_execution"] = {"primary": {}}
        self.save(state)
        self.workbook = self.root / self.config["expected_workbook"]

    def state(self):
        return yaml.safe_load(self.state_path.read_text(encoding="utf-8"))

    def save(self, state):
        self.state_path.write_text(
            yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")

    def deliver(self):
        issues, parsed = DELIVERY.validate_script(self.root, self.code, "primary")
        self.assertEqual(issues, [])
        self.assertEqual(parsed, self.config)
        DELIVERY.update_state(self.root, parsed, self.code)
        return self.state()

    def execute(self):
        environment = {key: value for key, value in os.environ.items()
                       if key not in {"PYTHONPATH", "HSK_WORKBOOK_SCHEMA"}}
        environment["PYTHONUTF8"] = "1"
        before = self.state_path.read_bytes()
        result = subprocess.run(
            [sys.executable, str(self.code), "--input", f"model={self.root / 'input.json'}"], cwd=self.root, env=environment,
            capture_output=True, encoding="utf-8", timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.state_path.read_bytes(), before)
        self.candidate = self.root / json.loads(result.stdout)["candidate"]
        self.assertTrue(self.candidate.is_file())

    def test_delivery_uses_project_policy_and_records_only_bundle_identity(self):
        state = self.deliver()
        entry = state["subproblems"]["Q1"]
        binding = entry["solver_execution"]["primary"]
        self.assertEqual(entry["primary_execution_status"], "awaiting_user_execution")
        self.assertIn("bundle_sha256", binding)
        self.assertNotIn("validated_bundle_sha256", binding)
        self.assertNotIn("backend", binding)
        self.assertNotIn("selection_reason", binding)

    def test_unregistered_standard_file_requires_explicit_delivery(self):
        self.assertEqual(DELIVERY.discover_scripts(self.root), [])
        self.assertEqual(DELIVERY.validate_script(self.root, self.code, "primary")[0], [])
        self.deliver()
        self.assertEqual(DELIVERY.discover_scripts(self.root), [self.code])

    def approved_question_scope(self, payload=None, *, depends_on=()):
        state = self.state()
        payload = identity() if payload is None else payload
        payload["preprocessing_decision"] = "not_needed"
        if depends_on:
            payload["dependencies"] = list(depends_on)
        state["semantic_governance_version"] = "1.0.0"
        state["subproblems"]["Q1"].update(
            structured_question(payload), depends_on=payload["dependencies"],
            problem_contract_status="frozen", semantic_closure_status="passed",
            complexity_sanity_status="passed", semantic_change_categories=["initial_design"],
        )
        state["subproblems"]["Q2"] = {
            "status": "pending", "human_model_approval_status": "pending",
            "depends_on": [{"question": "Q1", "kind": "result"}],
        }
        self.save(state)
        (self.root / "模型论文框架.md").write_text(framework(payload), encoding="utf-8")

    def run_scoped_gates(self, plan, names):
        gates = plan["pre_delivery_gates"]
        self.assertEqual([gate["name"] for gate in gates], names)
        self.assertEqual(plan["runtime_plan"]["pre_delivery_gate_names"], names)
        self.assertEqual(
            [gate["command"] for gate in gates],
            [tool["command"] for tool in plan["reading_plan"]["tool_interfaces"]],
        )
        for gate in gates:
            command, script, *args = shlex.split(gate["command"])
            self.assertEqual(command, "python")
            self.assertEqual(script, gate["path"])
            result = subprocess.run(
                [sys.executable, str(ROOT / script),
                 *(str(self.root) if arg == "<project_root>" else arg for arg in args)],
                cwd=self.root, env={**os.environ, "PYTHONUTF8": "1"},
                capture_output=True, encoding="utf-8", timeout=45,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_resolved_single_question_gates_deliver_and_accept_without_other_question(self):
        self.approved_question_scope()
        self.assertEqual(DELIVERY.discover_scripts(self.root), [])
        plan = resolve_runtime("code_and_solution", project_root=self.root, question="Q1")
        self.assertEqual(plan["assurance"]["status"], "pass", plan["assurance"]["context"])
        self.assertEqual(plan["pause_state"], "awaiting_user_execution")
        commands = {gate["name"]: shlex.split(gate["command"]) for gate in plan["pre_delivery_gates"]}
        self.assertEqual(commands["model_approval"][-2:], ["--question", "Q1"])
        self.assertEqual(commands["code_delivery"][-4:], [
            "--script", self.code.relative_to(self.root).as_posix(), "--stage", "primary",
        ])
        self.run_scoped_gates(plan, ["semantic_governance", "model_approval", "code_delivery"])
        self.assertEqual(self.state()["subproblems"]["Q1"]["primary_execution_status"], "awaiting_user_execution")

        self.execute()
        unrelated = self.root / "问题二求解/问题二求解结果.xlsx"
        unrelated.parent.mkdir()
        unrelated.write_bytes(self.candidate.read_bytes())
        receipt = resolve_runtime("returned_workbook_validation", project_root=self.root, question="Q1",
                                  returned_workbook=self.candidate)
        self.assertEqual(receipt["assurance"]["status"], "pass", receipt["assurance"]["context"])
        self.assertEqual(shlex.split(receipt["pre_delivery_gates"][1]["command"])[-2:], [
            "--workbook", self.candidate.relative_to(self.root).as_posix(),
        ])
        self.run_scoped_gates(receipt, ["semantic_governance", "user_execution_receipt"])
        result = self.state()["subproblems"]
        self.assertEqual(result["Q1"]["primary_execution_status"], "accepted")
        self.assertEqual(result["Q2"]["human_model_approval_status"], "pending")
        self.assertNotIn("solution_workbook", result["Q2"])

    def test_scoped_receipt_with_multiple_candidates_never_discovers_whole_project(self):
        self.approved_question_scope()
        for path in (self.workbook, self.workbook.with_name("问题一结果深化分析.xlsx")):
            path.touch()
        plan = resolve_runtime("returned_workbook_validation", project_root=self.root, question="Q1")
        self.assertEqual(plan["assurance"]["status"], "review_required")
        self.assertTrue(any("select one returned workbook" in issue
                            for issue in plan["assurance"]["context"]["conflicts"]))
        self.assertEqual(shlex.split(plan["pre_delivery_gates"][1]["command"])[-2:],
                         ["--workbook", "<returned_workbook>"])

    def test_question_receipt_without_current_state_still_requires_explicit_target(self):
        self.state_path.unlink()
        plan = resolve_runtime("returned_workbook_validation", project_root=self.root, question="Q1")
        self.assertEqual(plan["assurance"]["status"], "review_required")
        command = plan["pre_delivery_gates"][1]["command"]
        self.assertEqual(shlex.split(command)[-2:], ["--workbook", "<returned_workbook>"])

    def approve_additional_question(self, question, *, depends_on=None):
        state = self.state()
        entry = state["subproblems"].setdefault(question, {})
        if depends_on is not None:
            entry["depends_on"] = depends_on
        typed = [{"question": edge["question"], "kind": edge["kind"]}
                 for edge in entry.get("depends_on", []) if isinstance(edge, dict)]
        payload = dict(identity(), question=question, preprocessing_decision="not_needed", dependencies=typed)
        section = (framework(payload)
                   .replace("### Q1：", f"### {question}：")
                   .replace("IDENTITY_BEGIN Q1", f"IDENTITY_BEGIN {question}")
                   .replace("IDENTITY_END Q1", f"IDENTITY_END {question}"))
        inspection = inspect_question_semantics(question_sections(section)[question], question)
        entry.update(
            structured_question(),
            status="designed",
            problem_contract_status="frozen",
            semantic_closure_status="passed",
            complexity_sanity_status="passed",
            semantic_change_categories=["initial_design"],
            semantic_text_hash=inspection["semantic_text_hash"],
        )
        for field in ("semantic_identity_hash", "validated_semantic_identity_hash",
                      "approved_semantic_identity_hash"):
            entry[field] = inspection["semantic_identity_hash"]
        self.save(state)
        with (self.root / "模型论文框架.md").open("a", encoding="utf-8") as file:
            file.write("\n" + section.split("\n", 2)[2])

    def dependency_plan(self, question, *, intent="code_and_solution"):
        before = self.state_path.read_bytes()
        plan = resolve_runtime(intent, project_root=self.root, question=question)
        self.assertEqual(self.state_path.read_bytes(), before)
        return plan, plan["assurance"]["context"].get("dependency_diagnostics")

    def accept_primary_fixture(self):
        self.deliver()
        self.execute()
        state = self.state()
        issues, _, accepted = promote_stage(self.root, self.candidate)
        self.assertEqual(issues, [])
        self.assertEqual(accepted["subproblems"]["Q1"]["primary_execution_status"], "accepted")

    def test_missing_upstream_result_is_diagnostic_and_verified_artifact_clears_it(self):
        self.approved_question_scope()
        self.approve_additional_question("Q2")
        unresolved, diagnostic = self.dependency_plan("Q2")
        self.assertEqual(diagnostic["stage"], "primary")
        self.assertEqual(diagnostic["unresolved_result_cycles"], [])
        self.assertEqual(
            [(row["question"], row["upstream"], row["status"])
             for row in diagnostic["result_dependencies"]],
            [("Q2", "Q1", "not_accepted")],
        )
        self.assertTrue(diagnostic["result_dependencies"][0]["reason"])
        self.assertIn("code_delivery", unresolved["runtime_plan"]["pre_delivery_gate_names"])

        self.accept_primary_fixture()
        resume, diagnostic = self.dependency_plan("Q2")
        self.assertEqual(diagnostic["result_dependencies"][0]["status"], "verified")
        for field in ("pre_delivery_gates", "missing_prerequisites", "pause_state"):
            self.assertEqual(unresolved[field], resume[field], field)

        self.workbook.write_bytes(self.workbook.read_bytes() + b"changed after acceptance")
        _, diagnostic = self.dependency_plan("Q2")
        self.assertNotEqual(diagnostic["result_dependencies"][0]["status"], "verified")

    def test_unresolved_result_cycle_is_scoped_and_blocks_new_code_delivery(self):
        self.approved_question_scope(depends_on=[{"question": "Q2", "kind": "result"}])
        self.approve_additional_question("Q2")
        self.approve_additional_question("Q3")

        for question in ("Q1", "Q2"):
            with self.subTest(question=question):
                _, diagnostic = self.dependency_plan(question)
                self.assertEqual(diagnostic["unresolved_result_cycles"], ["Q1 -> Q2 -> Q1"])
                self.assertCountEqual(
                    [(row["question"], row["upstream"]) for row in diagnostic["result_dependencies"]],
                    [("Q1", "Q2"), ("Q2", "Q1")],
                )
        # There is no implicit project-wide choice for a numerical code route.
        with self.assertRaisesRegex(ValueError, "--question Qn"):
            self.dependency_plan(None)
        independent, diagnostic = self.dependency_plan("Q3")
        self.assertIsNone(diagnostic)
        self.assertIn("code_delivery", independent["runtime_plan"]["pre_delivery_gate_names"])
        self.assertEqual(independent["assurance"]["status"], "pass")

        # A genuine unresolved Q1 <-> Q2 result cycle cannot be bootstrapped
        # by executing Q1 first. M3 must block static and transactional code
        # delivery; previously this test constructed a false accepted result
        # from an impossible declared dependency.
        problems, parsed = DELIVERY.validate_script(self.root, self.code, "primary")
        self.assertTrue(any("cycle" in issue for issue in problems), problems)
        before = self.state_path.read_bytes()
        with self.assertRaisesRegex(ValueError, "cycle"):
            DELIVERY.update_state(self.root, parsed, self.code)
        self.assertEqual(self.state_path.read_bytes(), before)
        still_blocked, diagnostic = self.dependency_plan("Q2")
        self.assertEqual(diagnostic["unresolved_result_cycles"], ["Q1 -> Q2 -> Q1"])
        self.assertIn("code_delivery", still_blocked["runtime_plan"]["pre_delivery_gate_names"])

    def test_model_edges_do_not_close_a_result_cycle(self):
        self.approved_question_scope(depends_on=[{"question": "Q2", "kind": "result"}])
        self.approve_additional_question("Q2", depends_on=[
            {"question": "Q1", "kind": "model", "note": "joint model equations"},
            {"question": "Q4", "kind": "result"},
        ])
        plan, diagnostic = self.dependency_plan("Q1")
        self.assertEqual(diagnostic["unresolved_result_cycles"], [])
        self.assertNotIn("legacy_dependencies", diagnostic)
        self.assertEqual(
            [(row["question"], row["upstream"], row["status"])
             for row in diagnostic["result_dependencies"]],
            [("Q1", "Q2", "not_accepted"), ("Q2", "Q4", "unregistered")],
        )
        self.assertIn("code_delivery", plan["runtime_plan"]["pre_delivery_gate_names"])
        consumer, direct = self.dependency_plan("Q2")
        self.assertIn("locked_model_spec", consumer["assurance"]["artifact_assurance"]["effective_artifacts"])
        self.assertIn("code_delivery", consumer["runtime_plan"]["pre_delivery_gate_names"])
        self.assertEqual([(row["upstream"], row["status"]) for row in direct["result_dependencies"]],
                         [("Q4", "unregistered")])
        _, diagnostic = self.dependency_plan("Q1", intent="returned_workbook_validation")
        self.assertIsNone(diagnostic)

    def test_untyped_dependency_rejects_runtime_before_any_project_update(self):
        self.approved_question_scope()
        state = self.state()
        state["subproblems"]["Q1"]["depends_on"] = ["Q2"]
        self.save(state)
        before = self.state_path.read_bytes()
        with self.assertRaisesRegex(ValueError, r"Q1\.depends_on"):
            self.dependency_plan("Q1")
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_unregistered_execution_inputs_do_not_revoke_an_approved_model(self):
        for kind in ("data", "parameter"):
            with self.subTest(kind=kind):
                self.approved_question_scope(depends_on=[{"question": "Q4", "kind": kind}])
                plan, diagnostic = self.dependency_plan("Q1")
                self.assertIsNone(diagnostic)
                self.assertIn("locked_model_spec", plan["assurance"]["artifact_assurance"]["effective_artifacts"])
                self.assertIn("code_delivery", plan["runtime_plan"]["pre_delivery_gate_names"])

    def test_unregistered_upstream_model_cannot_qualify_a_dependent_model_lock(self):
        self.approved_question_scope()
        self.approve_additional_question("Q2", depends_on=[{"question": "Q4", "kind": "model"}])
        plan, diagnostic = self.dependency_plan("Q2")
        self.assertIsNone(diagnostic)
        self.assertEqual(plan["pause_state"], "awaiting_model_approval")
        assurance = plan["assurance"]["artifact_assurance"]
        self.assertNotIn("locked_model_spec", assurance["effective_artifacts"])
        lock = next(row for row in assurance["evidence"] if row["artifact"] == "locked_model_spec")
        self.assertIn("Q4/model", lock["reason"])

    def test_missing_or_conflicting_policy_cannot_deliver(self):
        state = self.state()
        state.pop("execution")
        self.save(state)
        before = self.state_path.read_bytes()
        self.assertTrue(DELIVERY.validate_script(self.root, self.code)[0])
        with self.assertRaises(ValueError):
            DELIVERY.update_state(self.root, self.config, self.code)
        self.assertEqual(self.state_path.read_bytes(), before)

        state["execution"] = {
            "solver_backend": "matlab",
            "solver_backend_selection_reason": "完整项目复核",
        }
        self.save(state)
        before = self.state_path.read_bytes()
        self.assertTrue(any("项目后端" in item for item in DELIVERY.validate_script(self.root, self.code)[0]))
        with self.assertRaisesRegex(ValueError, "项目后端"):
            DELIVERY.update_state(self.root, self.config, self.code)
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_write_rechecks_current_preprocessing_decision_after_static_validation(self):
        issues, parsed = DELIVERY.validate_script(self.root, self.code, "primary")
        self.assertEqual(issues, [])
        state = self.state()
        state["preprocessing"].update(decision="project_level", status="pending", quality_status="pending")
        self.save(state)
        before = self.state_path.read_bytes()
        with self.assertRaisesRegex(ValueError, "preprocessing|预处理"):
            DELIVERY.update_state(self.root, parsed, self.code)
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_matlab_source_obeys_the_same_project_policy_without_native_execution(self):
        root = self.root / "matlab_project"
        prepare_matlab(root)
        state_path = root / "state/project_state.yaml"
        state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
        state["execution"] = {
            "solver_backend": "matlab",
            "solver_backend_selection_reason": "全题数值需求及环境已审视",
        }
        record = state["subproblems"]["Q1"]["solver_execution"]["primary"]
        self.assertNotIn("backend", record)
        self.assertNotIn("selection_reason", record)
        state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
        source = root / state["subproblems"]["Q1"]["code"]
        issues, _ = DELIVERY.validate_script(root, source, "primary")
        self.assertEqual(issues, [])

    def test_successful_receipt_validates_bundle_without_adding_stage_selection(self):
        self.deliver()
        self.execute()
        state = self.state()
        issues, _, state = promote_stage(self.root, self.candidate)
        self.assertEqual(issues, [])
        entry = state["subproblems"]["Q1"]
        binding = entry["solver_execution"]["primary"]
        self.assertEqual(entry["primary_execution_status"], "accepted")
        self.assertEqual(binding["validated_bundle_sha256"], binding["bundle_sha256"])
        self.assertNotIn("backend", binding)

    def test_retired_workbook_and_opposite_receipt_cannot_mutate_current_state(self):
        self.deliver()
        self.execute()
        state = self.state()
        retired = deepcopy(state)
        entry = retired["subproblems"]["Q1"]
        entry.pop("code")
        entry.pop("primary_code_sha256")
        entry["solver_execution"]["primary"].clear()
        before = deepcopy(retired)
        self.save(retired)
        issues, _, rejected = promote_stage(self.root, self.candidate)
        self.assertTrue(any("源码" in item or "bundle" in item for item in issues), issues)
        self.assertEqual(rejected, before)
        self.save(state)

        book = openpyxl.load_workbook(self.candidate)
        try:
            sheet = book["运行配置"]
            row = next(row for row in sheet.iter_rows(min_row=2)
                       if row[0].value == "solver_backend")
            row[1].value = "matlab"
            book.save(self.candidate)
        finally:
            book.close()
        before = deepcopy(state)
        issues, _, state = promote_stage(self.root, self.candidate)
        self.assertTrue(any("项目后端" in item for item in issues), issues)
        self.assertEqual(state, before)

    def configure_approved_primary_quality(self, additional_items=(), *, residual_unit="1", residual_threshold=0.05):
        specification = {
            "version": "1.0.0",
            "items": [
                {"id": "PQ-Q1-01", "metric": "方程残差", "relation": "abs<=",
                 "threshold": residual_threshold, "threshold_source": "solver_tolerance",
                 "evidence_sheet": "均衡残差", "unit": residual_unit},
                {"id": "PQ-Q1-02", "metric": "输出齐备", "relation": "bool_true",
                 "threshold": True, "threshold_source": "mathematical_definition",
                 "evidence_sheet": "核心指标", "unit": None},
                *additional_items,
            ],
        }
        payload = identity()
        payload["extensions"] = {"primary_quality_specification": specification}
        self.approved_question_scope(payload)
        digest = specification_sha256(normalize_specification(specification, "Q1"))
        self.config.update(primary_quality_spec_sha256=digest, tolerance=residual_threshold)
        rewrite_config(self.code, self.config)
        source = self.code.read_text(encoding="utf-8")
        source = replace_once(source, 'residual, "均衡残差", "solver_tolerance", "1")',
                              f'residual, "均衡残差", "solver_tolerance", {residual_unit!r})')
        source = replace_once(source, '("a*x=b", residual, config["tolerance"], passed, "1")',
                              f'("a*x=b", residual, config["tolerance"], passed, {residual_unit!r})')
        self.code.write_text(source, encoding="utf-8", newline="\n")
        return payload

    def deliver_and_execute_primary_fixture(self):
        plan = resolve_runtime("code_and_solution", project_root=self.root, question="Q1")
        self.run_scoped_gates(plan, ["semantic_governance", "model_approval", "code_delivery"])
        self.execute()

    def test_approved_primary_quality_survives_reordering_and_prose_edit(self):
        payload = self.configure_approved_primary_quality()
        self.deliver_and_execute_primary_fixture()
        payload["extensions"]["primary_quality_specification"]["items"].reverse()
        (self.root / "模型论文框架.md").write_text(
            framework(payload, prose="说明改写，判据与证据要求相同。"), encoding="utf-8",
        )
        receipt = resolve_runtime("returned_workbook_validation", project_root=self.root, question="Q1",
                                  returned_workbook=self.candidate)
        self.run_scoped_gates(receipt, ["semantic_governance", "user_execution_receipt"])
        result = self.state()["subproblems"]["Q1"]
        self.assertEqual(result["primary_execution_status"], "accepted")
        self.assertIn("accepted_solution_workbook",
                      hydrate_project_context(self.root, "Q1")["verified_artifacts"])

        numeric = next(item for item in payload["extensions"]["primary_quality_specification"]["items"]
                       if item["id"] == "PQ-Q1-01")
        numeric["threshold"] = 0.04
        (self.root / "模型论文框架.md").write_text(framework(payload), encoding="utf-8")
        resumed = hydrate_project_context(self.root, "Q1")
        self.assertNotIn("locked_model_spec", resumed["verified_artifacts"])
        self.assertNotIn("accepted_solution_workbook", resumed["verified_artifacts"])

    def test_returned_primary_quality_cannot_change_or_drop_approved_criteria(self):
        self.configure_approved_primary_quality()
        self.deliver_and_execute_primary_fixture()
        original_workbook = self.candidate.read_bytes()
        initial_state = self.state()
        cases = (
            ("threshold", "PQ-Q1-01"), ("relation", "PQ-Q1-01"), ("unit", "PQ-Q1-01"),
            ("omission", "PQ-Q1-02"), ("duplicate", "PQ-Q1-02"), ("boolean", "PQ-Q1-02"),
            ("unapproved", "PQ-Q1-03"), ("missing_echo", "primary_quality_spec_sha256"),
        )
        try:
            for change, expected in cases:
                with self.subTest(change=change):
                    self.candidate.write_bytes(original_workbook)
                    book = openpyxl.load_workbook(self.candidate)
                    try:
                        quality = book["主结果质量门"]
                        if change == "threshold":
                            # Older numeric checks alone accept 7% against the returned 10%.
                            quality["F2"], quality["G2"] = 0.10, 0.07
                            evidence = book["均衡残差"]
                            evidence["B2"], evidence["C2"] = 0.07, 0.10
                        elif change == "relation":
                            quality["E2"] = "<="
                        elif change == "unit":
                            quality["J2"] = "%"
                        elif change == "omission":
                            quality.delete_rows(3)
                        elif change == "duplicate":
                            quality.append([cell.value for cell in quality[3]])
                        elif change == "boolean":
                            quality["F3"] = False
                        elif change == "unapproved":
                            quality.append(["PQ-Q1-03", *[cell.value for cell in quality[3][1:]]])
                        elif change == "missing_echo":
                            config = book["运行配置"]
                            config.delete_rows(next(
                                row[0].row for row in config.iter_rows(min_row=2)
                                if row[0].value == "primary_quality_spec_sha256"
                            ))
                        book.save(self.candidate)
                    finally:
                        book.close()
                    state = deepcopy(initial_state)
                    issues, _, current = promote_stage(self.root, self.candidate)
                    self.assertTrue(any(expected in issue for issue in issues), issues)
                    self.assertEqual(current, state)
                    self.assertFalse(self.workbook.exists())
        finally:
            self.candidate.write_bytes(original_workbook)

    def test_approved_primary_quality_rejects_old_source_protocol(self):
        self.configure_approved_primary_quality()
        self.config["run_receipt_protocol_version"] = "1.1.0"
        self.config["primary_quality_protocol_version"] = "1.0.0"
        self.config.pop("primary_quality_spec_sha256")
        rewrite_config(self.code, self.config)
        before = self.state_path.read_bytes()
        issues, _ = DELIVERY.validate_script(self.root, self.code, "primary")
        self.assertTrue(any("PQS" in issue or "primary_quality" in issue for issue in issues), issues)
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_approved_primary_quality_framework_is_in_receipt_transaction_read_set(self):
        self.configure_approved_primary_quality()
        self.deliver_and_execute_primary_fixture()
        self.assertEqual(RECEIPT.promote_candidate(self.root, self.candidate, write=False), [])
        before = self.state_path.read_bytes()
        framework_path = self.root / "模型论文框架.md"
        commit = RECEIPT.PROJECT_TX.commit_project_state

        def edit_framework_before_commit(*args, **kwargs):
            framework_path.write_bytes(framework_path.read_bytes() + b"\n")
            return commit(*args, **kwargs)

        with patch.object(RECEIPT.PROJECT_TX, "commit_project_state", side_effect=edit_framework_before_commit):
            with self.assertRaises(RECEIPT.PROJECT_TX.ReadSetConflictError):
                RECEIPT.promote_candidate(self.root, self.candidate, write=True)
        self.assertEqual(self.state_path.read_bytes(), before)

    def primary_without_pqs(self):
        self.approved_question_scope()
        self.deliver_and_execute_primary_fixture()
        state = self.state()
        entry = state["subproblems"]["Q1"]
        framework_path = self.root / "模型论文框架.md"
        inspected = inspect_question_semantics(
            question_sections(framework_path.read_text(encoding="utf-8"))["Q1"], "Q1")
        self.assertEqual(inspected["semantic_identity_hash"], entry["approved_semantic_identity_hash"])
        self.assertEqual(entry["semantic_revision"], 3)
        self.assertEqual(entry["approved_semantic_revision"], 3)
        self.assertNotIn("primary_quality_specification", inspected["identity"].get("extensions", {}))
        self.assertNotIn("primary_quality_spec_sha256", self.config)
        receipt, issues = RECEIPT.configuration_map(self.candidate)
        self.assertEqual(issues, [])
        self.assertNotIn("primary_quality_spec_sha256", receipt)
        conformance = RECEIPT.CONFORMANCE.inspect_gate(
            self.root, state, "Q1", "primary", boundary="receipt", receipt=receipt)
        self.assertEqual(conformance["issues"], [])
        self.assertFalse(conformance["enabled"])
        self.assertEqual(RECEIPT.promote_candidate(self.root, self.candidate, write=False), [])
        self.assertTrue((self.root / RECEIPT.PROJECT_TX.LOCK_RELATIVE_PATH).is_file())
        self.assertFalse((self.root / RECEIPT.PROJECT_TX.JOURNAL_RELATIVE_PATH).exists())
        return framework_path

    def test_sib_without_pqs_is_rechecked_at_first_receipt_commit(self):
        framework_path = self.primary_without_pqs()
        before_state, before_tree = self.state_path.read_bytes(), receipt_tree(self.root)
        changed_framework = framework_path.read_bytes() + b"\n"
        self.assertFalse(self.workbook.exists())
        commit = RECEIPT.PROJECT_TX.commit_project_state

        def edit_framework_before_commit(*args, **kwargs):
            framework_path.write_bytes(changed_framework)
            return commit(*args, **kwargs)

        with patch.object(RECEIPT.PROJECT_TX, "commit_project_state",
                          side_effect=edit_framework_before_commit) as commit_hook:
            with self.assertRaises(RECEIPT.PROJECT_TX.ReadSetConflictError) as rejected:
                RECEIPT.promote_candidate(self.root, self.candidate, write=True)
        commit_hook.assert_called_once()
        self.assertIn("模型论文框架.md", str(rejected.exception))
        self.assertEqual(self.state_path.read_bytes(), before_state)
        self.assertFalse(self.workbook.exists())
        self.assertEqual(framework_path.read_bytes(), changed_framework)
        self.assertEqual(
            {path: value for path, value in receipt_tree(self.root).items() if path != "模型论文框架.md"},
            {path: value for path, value in before_tree.items() if path != "模型论文框架.md"})

    def test_sib_without_pqs_is_rechecked_before_repeat_receipt_returns(self):
        framework_path = self.primary_without_pqs()
        self.assertEqual(RECEIPT.promote_candidate(self.root, self.candidate, write=True), [])
        self.assertEqual(self.state()["subproblems"]["Q1"]["status"], "solved")
        self.assertEqual(self.workbook.read_bytes(), self.candidate.read_bytes())
        before_state, before_tree = self.state_path.read_bytes(), receipt_tree(self.root)
        commit = RECEIPT.PROJECT_TX.commit_project_state
        with patch.object(RECEIPT.PROJECT_TX, "commit_project_state", wraps=commit) as unchanged_commit:
            self.assertEqual(RECEIPT.promote_candidate(self.root, self.candidate, write=True), [])
        unchanged_commit.assert_not_called()
        self.assertEqual(receipt_tree(self.root), before_tree)
        changed_framework = framework_path.read_bytes() + b"\n"
        validate = RECEIPT._validate_one

        def edit_framework_after_validation(*args, **kwargs):
            issues = validate(*args, **kwargs)
            self.assertEqual(issues, [])
            framework_path.write_bytes(changed_framework)
            return issues

        with patch.object(RECEIPT, "_validate_one", side_effect=edit_framework_after_validation) as checked, \
                patch.object(RECEIPT.PROJECT_TX, "commit_project_state", wraps=commit) as repeated_commit:
            with self.assertRaises(RECEIPT.PROJECT_TX.ReadSetConflictError) as rejected:
                RECEIPT.promote_candidate(self.root, self.candidate, write=True)
        checked.assert_called_once()
        repeated_commit.assert_not_called()
        self.assertIn("模型论文框架.md", str(rejected.exception))
        self.assertEqual(self.state_path.read_bytes(), before_state)
        self.assertEqual(self.workbook.read_bytes(), self.candidate.read_bytes())
        self.assertEqual(framework_path.read_bytes(), changed_framework)
        self.assertEqual(
            {path: value for path, value in receipt_tree(self.root).items() if path != "模型论文框架.md"},
            {path: value for path, value in before_tree.items() if path != "模型论文框架.md"})

    def configure_primary_scale(self, plan, table, columns, records):
        count_expr = (
            "max(row[0] for row in scale_rows)" if plan["axis"] == "iterations"
            else "len({row[0] for row in scale_rows})"
        )
        self.config.update(
            execution_scale_plan=plan,
            execution_scale_plan_sha256=scale_plan_sha256(normalize_scale_plan(plan, "primary")),
        )
        rewrite_config(self.code, self.config)
        source = self.code.read_text(encoding="utf-8")
        reason = "criterion_met" if plan["axis"] == "iterations" else "direct_solve_completed"
        source = replace_once(
            source, '    receipt = run.receipt(count=1, reason="direct_solve_completed", solver_version=platform.python_version())',
            f"    scale_rows = {records!r}\n"
            f"    actual_count = {count_expr}\n"
            f"    receipt = run.receipt(count=actual_count, reason={reason!r}, solver_version=platform.python_version())",
        )
        source = replace_once(source, "    assert passed\n",
                              f"    sheets[{table!r}] = [{columns!r}, *scale_rows]\n    assert passed\n")
        self.code.write_text(source, encoding="utf-8", newline="\n")

    def assert_current_primary_acceptance(self):
        receipt = resolve_runtime("returned_workbook_validation", project_root=self.root, question="Q1",
                                  returned_workbook=self.candidate)
        self.run_scoped_gates(receipt, ["semantic_governance", "user_execution_receipt"])
        self.assertEqual(self.state()["subproblems"]["Q1"]["primary_execution_status"], "accepted")
        self.assertIn("accepted_solution_workbook",
                      hydrate_project_context(self.root, "Q1")["verified_artifacts"])

    def test_exact_execution_scale_rejects_eighty_runs_even_with_one_hundred_rows(self):
        self.approved_question_scope()
        records = [(index, "结果", 3.0) for index in range(1, 81)]
        records += [(index, "残差", 0.0) for index in range(1, 21)]
        self.configure_primary_scale(
            {"axis": "repetitions", "mode": "exact", "count": 100},
            "重复试验结果", ("重复编号", "指标", "数值"), records,
        )
        self.deliver_and_execute_primary_fixture()
        issues = RECEIPT.promote_candidate(self.root, self.candidate, write=False)
        self.assertTrue(any("100" in issue and "80" in issue for issue in issues), issues)
        book = openpyxl.load_workbook(self.candidate)
        try:
            for key, value in book["运行配置"].iter_rows(min_row=2, max_col=2):
                if key.value == "actual_scale_count":
                    value.value = 100
                    break
            else:
                self.fail("fixture did not return actual_scale_count")
            book.save(self.candidate)
        finally:
            book.close()
        state = self.state()
        issues, _, current = promote_stage(self.root, self.candidate)
        self.assertEqual(current, state)
        self.assertTrue(any("actual_scale_count" in issue and "80" in issue for issue in issues), issues)
        self.assertNotEqual(state["subproblems"]["Q1"]["primary_execution_status"], "accepted")

    def test_minimum_execution_scale_accepts_one_hundred_twenty_runs(self):
        self.approved_question_scope()
        self.configure_primary_scale(
            {"axis": "repetitions", "mode": "minimum", "count": 100},
            "重复试验结果", ("重复编号", "指标", "数值"),
            [(index, "结果", 3.0) for index in range(1, 121)],
        )
        self.deliver_and_execute_primary_fixture()
        self.assert_current_primary_acceptance()

    def test_execution_scale_checks_scenario_ids_even_when_counts_match(self):
        self.approved_question_scope()
        self.configure_primary_scale(
            {"axis": "scenarios", "mode": "exact", "count": 2,
             "required_scenario_ids": ["base", "stress"]},
            "逐场景结果", ("场景", "指标", "数值"),
            [("base", "结果", 3.0), ("stress", "结果", 3.0), ("base", "残差", 0.0)],
        )
        self.deliver_and_execute_primary_fixture()
        self.assert_current_primary_acceptance()
        book = openpyxl.load_workbook(self.candidate)
        try:
            book["逐场景结果"]["A3"] = "wrong"
            book.save(self.candidate)
        finally:
            book.close()
        state = self.state()
        issues, _, current = promote_stage(self.root, self.candidate)
        self.assertEqual(current, state)
        self.assertTrue(any("stress" in issue for issue in issues), issues)
        self.assertIn("accepted_solution_workbook",
                      hydrate_project_context(self.root, "Q1")["verified_artifacts"])

    def test_adaptive_execution_scale_rechecks_observed_checkpoint_at_iteration_eighty(self):
        self.configure_approved_primary_quality(additional_items=({
            "id": "PQ-Q1-03", "metric": "停止误差", "relation": "<=", "threshold": 0.05,
            "threshold_source": "solver_tolerance", "evidence_sheet": "执行停止证据", "unit": "1",
        },))
        self.configure_primary_scale(
            {"axis": "iterations", "mode": "adaptive_stop", "minimum_count": 20,
             "maximum_count": 100, "pqs_id": "PQ-Q1-03"},
            "执行停止证据", ("迭代或样本数", "指标", "数值", "单位"),
            [(20, "停止误差", 0.16, "1"), (50, "停止误差", 0.08, "1"), (80, "停止误差", 0.04, "1")],
        )
        source = replace_once(
            self.code.read_text(encoding="utf-8"),
            '                     "核心指标", "mathematical_definition", None)],',
            '                     "核心指标", "mathematical_definition", None),\n'
            '                    ("PQ-Q1-03", "停止误差", True, "终止检查点", "<=", 0.05, scale_rows[-1][2],\n'
            '                     "执行停止证据", "solver_tolerance", "1")],',
        )
        self.code.write_text(source, encoding="utf-8", newline="\n")
        self.deliver_and_execute_primary_fixture()
        self.assert_current_primary_acceptance()

        # Keep the returned quality summary favorable while altering the actual terminal evidence.
        book = openpyxl.load_workbook(self.candidate)
        try:
            book["执行停止证据"]["C4"] = 0.07
            book.save(self.candidate)
        finally:
            book.close()
        state = self.state()
        issues, _, current = promote_stage(self.root, self.candidate)
        self.assertEqual(current, state)
        self.assertTrue(any("does not satisfy" in issue for issue in issues), issues)
        self.assertIn("accepted_solution_workbook",
                      hydrate_project_context(self.root, "Q1")["verified_artifacts"])

    def test_old_state_is_read_only_for_analysis_prerequisites(self):
        state = self.state()
        state.pop("execution")
        entry = state["subproblems"]["Q1"]
        self.assertTrue(any("historical" in item or "project backend" in item
                            for item in PREREQUISITES.analysis_issues(
                                self.root, state, entry, require_project_policy=True)))


if __name__ == "__main__":
    unittest.main()
