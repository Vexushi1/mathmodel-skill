from copy import deepcopy
import hashlib
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

import yaml
import openpyxl

from tests import test_user_execution_contract as fixtures
from tests.current_receipt_fixture import (check_ordinary_experiments, deliver_stage, instantiate_stage,
                                           load_state, promote_stage, run_python_stage, save_state)

ROOT = Path(__file__).resolve().parents[1]
CODE = fixtures.CODE
RECEIPT = fixtures.RECEIPT
STATE = fixtures.load_module("audit_analysis_state", ROOT / "scripts/validate_project_state.py")
TRANSITIONS = fixtures.load_module("audit_analysis_transitions", ROOT / "scripts/state_transitions.py")
CONTRACT = yaml.safe_load((ROOT / "core/state_transition_contract.yaml").read_text(encoding="utf-8"))


def receipt_tree(root):
    observed = {}
    for path in (root, *sorted(root.rglob("*"))):
        info = path.lstat()
        relative = path.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            observed[relative] = ("directory", info.st_mtime_ns)
        elif stat.S_ISREG(info.st_mode):
            observed[relative] = ("file", info.st_size, info.st_mtime_ns,
                                  hashlib.sha256(path.read_bytes()).hexdigest())
        else:
            raise AssertionError(f"Unexpected receipt fixture member: {relative}")
    return observed


class AnalysisBoundaryTests(unittest.TestCase):
    def test_single_question_prerequisites_preserve_shape_diagnostics(self):
        helper = CODE.ANALYSIS_PREREQUISITES
        state = {"project": {"evidence_format": "2.0.0"},
                 "execution": {"solver_backend": "python", "solver_backend_selection_reason": "Current fixture"},
                 "subproblems": {}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for entry, field in ((None, "subproblem"), ([], "subproblem"),
                                 ({"model_hash": None}, "subproblem.model_hash"),
                                 ({"classification": {"capabilities": {}}}, "subproblem.classification.capabilities")):
                with self.subTest(entry=entry):
                    before = deepcopy(entry)
                    issues = helper.analysis_issues(root, state, entry)
                    self.assertTrue(any(field in issue for issue in issues), issues)
                    self.assertFalse(helper.accepted_analysis_workbook_matches(root, entry, root / "unused.xlsx"))
                    self.assertEqual(entry, before)
            self.assertEqual(list(root.iterdir()), [])

    def project(self, root, *, delivered=True):
        fixture = fixtures.UserExecutionContractTests()
        primary = fixture.make_project(root)
        state = fixture.accept_primary(root, primary)
        entry = state["subproblems"]["Q1"]
        entry.update(result_analysis_requirement_reason="A boundary risk requires parameter sensitivity",
                     analysis_methods=["参数敏感性"])
        fixture.write_state(root, state)
        code = fixture.make_analysis_code(root)
        if delivered:
            issues, config = CODE.validate_script(root, code, "analysis")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, code)
            state = fixture.read_state(root)
        return fixture, state, code

    def test_delivery_and_receipt_reject_invalid_primary_and_gate_without_mutation(self):
        cases = ("pending", "quality_failed", "missing_primary", "tampered_primary", "numeric_stale",
                 "missing_reason", "missing_methods", "not_required")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                fixture, state, code = self.project(root)
                workbook = fixture.make_analysis_workbook(root, code)
                entry = state["subproblems"]["Q1"]
                if case == "pending":
                    entry["primary_execution_status"] = "pending"
                elif case == "quality_failed":
                    entry["result_quality_status"] = "failed"
                elif case == "missing_primary":
                    (root / entry["solution_workbook"]).unlink()
                elif case == "tampered_primary":
                    (root / entry["solution_workbook"]).write_bytes(b"changed")
                elif case == "numeric_stale":
                    entry.update(artifacts_stale=True, stale_layers=["solution_workbook"])
                elif case == "missing_reason":
                    entry.pop("result_analysis_requirement_reason")
                elif case == "missing_methods":
                    entry["analysis_methods"] = []
                else:
                    entry["result_analysis_status"] = "not_required"
                fixture.write_state(root, state)
                before = deepcopy(state)
                issues, config = CODE.validate_script(root, code, "analysis")
                self.assertTrue(issues)
                with self.assertRaises(ValueError):
                    CODE.update_state(root, config, code)
                self.assertEqual(fixture.read_state(root), before)
                for write in (False, True):
                    issues = RECEIPT.promote_candidate(root, workbook, write=write)
                    self.assertTrue(issues)
                    self.assertEqual(state, before)

    def test_existing_analysis_file_alone_does_not_authorize_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, state, code = self.project(root, delivered=False)
            entry = state["subproblems"]["Q1"]
            entry.update(result_analysis_code=code.relative_to(root).as_posix(),
                         analysis_code_sha256=hashlib.sha256(code.read_bytes()).hexdigest())
            workbook = fixture.make_analysis_workbook(root, code)
            before = deepcopy(state)
            fixture.write_state(root, state)
            self.assertTrue(RECEIPT.promote_candidate(root, workbook, write=True))
            self.assertEqual(state, before)

    def test_required_chain_and_figure_only_stale_remain_usable(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, state, code = self.project(root)
            entry = state["subproblems"]["Q1"]
            entry.update(artifacts_stale=True, stale_layers=["figure_bundle"])
            workbook = fixture.make_analysis_workbook(root, code)
            fixture.write_state(root, state)
            self.assertEqual(RECEIPT.promote_candidate(root, workbook, write=False), [])
            self.assertEqual(fixture.accept_workbook(root, workbook, state), [])
            self.assertEqual(entry["analysis_execution_status"], "accepted")
            self.assertEqual(entry["result_analysis_status"], "passed")

    def test_analysis_cli_read_and_write_refuse_not_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, state, code = self.project(root)
            state["subproblems"]["Q1"]["result_analysis_status"] = "not_required"
            fixture.write_state(root, state)
            workbook = fixture.make_analysis_workbook(root, code)
            before = (root / "state/project_state.yaml").read_bytes()
            for writer in (False, True):
                for script, option, path in (
                    ("validate_code_delivery.py", "--script", code),
                    ("validate_user_execution.py", "--workbook", workbook),
                ):
                    command = [sys.executable, str(ROOT / "scripts" / script), str(root),
                               option, str(path), "--strict"] + (["--write"] if writer else [])
                    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)

    def test_accepted_analysis_still_requires_its_necessity_reason(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, state, code = self.project(root)
            candidate = fixture.make_analysis_workbook(root, code)
            self.assertEqual(fixture.accept_workbook(root, candidate, state), [])
            entry = state["subproblems"]["Q1"]
            workbook = root / entry["result_analysis_workbook"]
            entry.pop("result_analysis_requirement_reason")
            fixture.write_state(root, state)
            before = deepcopy(state)
            for write in (False, True):
                self.assertTrue(RECEIPT.validate_one(root, workbook, state, write))
                self.assertEqual(state, before)

    def test_analysis_delivery_cannot_replace_the_primary_data_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, state, code = self.project(root)
            (root / "data.csv").write_text("value\n2\n", encoding="utf-8")
            issues, config = CODE.validate_script(root, code, "analysis")
            self.assertTrue(any("输入" in item or "data" in item for item in issues), issues)
            with self.assertRaises(ValueError):
                CODE.update_state(root, config, code)
            self.assertEqual(fixture.read_state(root), state)

    def test_project_level_preprocessing_must_remain_verified(self):
        from tests.test_solver_backend_preprocessing import SolverBackendPreprocessingTests, MODEL_ROLE
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            pre = SolverBackendPreprocessingTests()
            pre.prepare_root(root)
            pre.accept_preprocessing()
            state = load_state(root)
            state["execution"] = {"solver_backend": "python", "solver_backend_selection_reason": "Current preprocessing consumer"}
            save_state(root, state)
            source, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.py",
                "问题一求解/问题一求解.py", updates={"input_roles": [MODEL_ROLE]})
            deliver_stage(root, source)
            candidate = run_python_stage(root, source, {"model": pre.official})
            issues, _, state = promote_stage(root, candidate)
            self.assertEqual(issues, [])
            helper = CODE.ANALYSIS_PREREQUISITES
            self.assertEqual(helper.primary_issues(root, state, state["subproblems"]["Q1"]), [])
            pre.official.write_bytes(pre.official.read_bytes() + b"changed preprocessing")
            self.assertTrue(helper.primary_issues(root, state, state["subproblems"]["Q1"]))
            state["preprocessing"]["status"] = "pending"
            self.assertTrue(helper.primary_issues(root, state, state["subproblems"]["Q1"]))

    def test_successful_receipts_close_only_their_verified_numeric_layers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, state, code = self.project(root)
            entry = state["subproblems"]["Q1"]
            entry.update(artifacts_stale=True, stale_layers=[
                "data", "primary_code", "solution_workbook", "analysis_code",
                "result_analysis_workbook", "matlab_script", "figure_bundle", "framework",
            ])
            primary = fixture.make_primary_workbook(root, root / entry["code"])
            self.assertEqual(fixture.accept_workbook(root, primary, state), [])
            self.assertEqual(set(entry["stale_layers"]), {
                "analysis_code", "result_analysis_workbook", "matlab_script", "figure_bundle", "framework",
            })
            self.assertEqual(entry["validated_data_hash"], entry["data_hash"])
            self.assertEqual(entry["validated_artifact_hashes"]["data"], entry["data_hash"])
            self.assertEqual(STATE._validate_hashes("Q1", entry, "designed"), [])
            fixture.primary_workbook_sha = hashlib.sha256((root / entry["solution_workbook"]).read_bytes()).hexdigest()
            fixture.activate_analysis(root)
            code = fixture.make_analysis_code(root)
            deliver_stage(root, code)
            state = load_state(root)
            entry = state["subproblems"]["Q1"]
            workbook = fixture.make_analysis_workbook(root, code)
            self.assertEqual(fixture.accept_workbook(root, workbook, state), [])
            self.assertEqual(set(entry["stale_layers"]), {"matlab_script", "figure_bundle", "framework"})
            self.assertTrue(entry["artifacts_stale"])
            self.assertEqual(STATE._validate_hashes("Q1", entry, "designed"), [])

    def test_changed_primary_receipt_invalidates_gate_analysis_and_result_dependents(self):
        import shutil
        from tests.solver_backend_mixed_smoke import python_primary, python_analysis
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            shutil.copyfile(ROOT / "tests/fixtures/solver_backends/input.json", root / "input.json")
            python_primary(root, "问题一", False)
            python_primary(root, "问题二", True)
            python_analysis(root)
            state = load_state(root)
            state["subproblems"]["Q2"]["depends_on"] = [{"question": "Q1", "kind": "result"}]
            save_state(root, state)
            entry = state["subproblems"]["Q1"]
            self.assertEqual(RECEIPT.validate_one(root, root / entry["solution_workbook"], state, True), [])
            self.assertIn("result_analysis_requirement_reason", entry)
            self.assertEqual(state["subproblems"]["Q2"]["primary_execution_status"], "accepted")
            code_hash = entry["primary_code_sha256"]
            candidate = run_python_stage(root, root / entry["code"], {"model": root / "input.json"})
            issues, _, saved = promote_stage(root, candidate)
            self.assertEqual(issues, [])
            entry, dependent = saved["subproblems"]["Q1"], saved["subproblems"]["Q2"]
            self.assertEqual(entry["primary_code_sha256"], code_hash)
            self.assertEqual(entry["primary_execution_status"], "accepted")
            self.assertEqual(entry["result_analysis_status"], "pending")
            self.assertEqual(entry["analysis_execution_status"], "pending")
            self.assertNotIn("result_analysis_requirement_reason", entry)
            self.assertNotIn("solution_workbook", entry["stale_layers"])
            self.assertIn("result_analysis_workbook", entry["stale_layers"])
            self.assertEqual(dependent["primary_execution_status"], "pending")
            self.assertNotIn("result_analysis_requirement_reason", dependent)
            self.assertIn("solution_workbook", dependent["stale_layers"])


class ConditionalAnalysisStateTests(unittest.TestCase):
    def state(self, root, status, *, analysis=False):
        from tests.test_project_backend_migrate import make_current_accepted_project, SECTION
        from semantic_identity import inspect_question_semantics, question_sections
        state = make_current_accepted_project(root)
        if analysis:
            from tests.solver_backend_mixed_smoke import python_analysis
            python_analysis(root)
            state = load_state(root)
        entry = state["subproblems"]["Q1"]
        workbook = root / entry["solution_workbook"]
        book = openpyxl.load_workbook(workbook, read_only=True, data_only=True)
        try:
            values = dict(book["核心指标"].iter_rows(min_row=2, values_only=True))
            self.assertEqual(values["解"], 3)
            self.assertEqual(values["绝对方程残差"], 0)
        finally:
            book.close()
        summary = "已核对当前求解工作簿：标量解 x = 3，原方程残差为 0。"
        if analysis:
            book = openpyxl.load_workbook(root / entry["result_analysis_workbook"], read_only=True, data_only=True)
            try:
                observed = check_ordinary_experiments(
                    book, {"SENS-Q1-SIGN": [4, 3, 2], "SENS-Q1-CHANGE": [1, 0, 1]},
                    {"SENS-Q1-SIGN": True, "SENS-Q1-CHANGE": True})
            finally:
                book.close()
            summary += (f" 敏感性解为 {observed['SENS-Q1-SIGN']}，"
                        f"相对基准的绝对变化为 {observed['SENS-Q1-CHANGE']}，两项主张均保持。")
        framework = root / "模型论文框架.md"
        text = framework.read_text(encoding="utf-8")
        text = text.replace(SECTION, SECTION + "\n\n" + summary, 1)
        framework.write_text(text, encoding="utf-8", newline="\n")
        inspected = inspect_question_semantics(question_sections(text)["Q1"], "Q1")
        self.assertEqual(inspected["semantic_identity_hash"], entry["approved_semantic_identity_hash"])
        entry["semantic_text_hash"] = inspected["semantic_text_hash"]
        section_hash = STATE._framework_section_hash(framework, SECTION)
        for field in ("artifact_hashes", "validated_artifact_hashes"):
            entry[field]["framework"] = section_hash
        state["paper_framework"]["sha256"] = STATE._sha256_text(framework)
        # The checked summary closes this fixture's numerical and framework layers.
        entry.update(status=status,
                     result_summary_status="current", result_summary_anchor=SECTION,
                     artifacts_stale=False, stale_layers=[],
                     evidence=[entry["solution_workbook"], "模型论文框架.md"])
        if analysis:
            entry["evidence"].insert(1, entry["result_analysis_workbook"])
        else:
            entry.update(result_analysis_status="not_required",
                         result_analysis_requirement_reason="Only the exact supplied scalar equation is claimed")
        save_state(root, state)
        if analysis:
            from tests.test_current_candidate_cli import check_candidate
            from validate_model_approval import validate_question
            self.assertEqual(STATE.validate_state_payload(state, project_root=root), [])
            self.assertEqual(validate_question("Q1", entry), [])
            for stage, field, execution, quality in (
                ("primary", "solution_workbook", "primary_execution_status", "result_quality_status"),
                ("analysis", "result_analysis_workbook", "analysis_execution_status", "result_analysis_status"),
            ):
                self.assertEqual(entry[execution], "accepted")
                self.assertEqual(entry[quality], "passed")
                official = root / entry[field]
                candidate, = (root / "_candidates").glob(f"*/{official.name}")
                config, issues = RECEIPT.configuration_map(candidate)
                self.assertEqual(issues, [])
                self.assertEqual(config["run_id"], candidate.parent.name)
                self.assertEqual(candidate.read_bytes(), official.read_bytes())
                digest = hashlib.sha256(official.read_bytes()).hexdigest()
                self.assertEqual(entry["validated_artifact_hashes"][field], digest)
                binding = entry["solver_execution"][stage]
                self.assertEqual(binding["validated_bundle_sha256"], binding["bundle_sha256"])
                self.assertTrue(binding["input_members"])
                result = check_candidate(root, official, write=False)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((root / RECEIPT.PROJECT_TX.LOCK_RELATIVE_PATH).is_file())
            self.assertFalse((root / RECEIPT.PROJECT_TX.JOURNAL_RELATIVE_PATH).exists())
        return state

    def test_primary_repeat_preserves_analysis_and_new_run_reopens_it(self):
        from tests.test_current_candidate_cli import check_candidate
        for new_run in (False, True):
            with self.subTest(new_run=new_run), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = self.state(root, "analyzed", analysis=True)
                entry = state["subproblems"]["Q1"]
                primary = root / entry["solution_workbook"]
                analysis = root / entry["result_analysis_workbook"]
                original, = (root / "_candidates").glob(f"*/{primary.name}")
                original_hash = hashlib.sha256(original.read_bytes()).hexdigest()
                candidate = original
                if new_run:
                    candidate = run_python_stage(root, root / entry["code"], {"model": root / "input.json"})
                    self.assertNotEqual(candidate.parent.name, original.parent.name)
                    self.assertNotEqual(hashlib.sha256(candidate.read_bytes()).hexdigest(), original_hash)
                    self.assertEqual(load_state(root), state)
                state_path = root / RECEIPT.PROJECT_TX.STATE_RELATIVE_PATH
                before_state, before_tree = state_path.read_bytes(), receipt_tree(root)
                analysis_bytes = analysis.read_bytes()
                result = check_candidate(root, candidate)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                saved = load_state(root)
                current = saved["subproblems"]["Q1"]
                if new_run:
                    self.assertEqual(current["status"], "solved")
                    self.assertEqual(current["primary_execution_status"], "accepted")
                    self.assertEqual(current["result_quality_status"], "passed")
                    self.assertEqual(current["analysis_execution_status"], "pending")
                    self.assertEqual(current["result_analysis_status"], "pending")
                    self.assertNotIn("result_analysis_requirement_reason", current)
                    self.assertIn("result_analysis_workbook", current["stale_layers"])
                    self.assertEqual(primary.read_bytes(), candidate.read_bytes())
                    self.assertEqual(current["validated_artifact_hashes"]["solution_workbook"],
                                     hashlib.sha256(candidate.read_bytes()).hexdigest())
                    self.assertEqual(analysis.read_bytes(), analysis_bytes)
                    self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(), original_hash)
                    self.assertEqual(RECEIPT.PROJECT_TX.state_generation(saved),
                                     RECEIPT.PROJECT_TX.state_generation(state) + 1)
                    self.assertNotEqual(check_candidate(root, analysis, write=False).returncode, 0)
                else:
                    self.assertEqual(current["status"], "analyzed")
                    self.assertEqual(saved, state)
                    self.assertEqual(state_path.read_bytes(), before_state)
                    self.assertEqual(receipt_tree(root), before_tree)
                    result = check_candidate(root, analysis, write=False)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                result = check_candidate(root, primary, write=False)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_analysis_repeat_preserves_validation_and_new_run_reopens_it(self):
        from tests.test_current_candidate_cli import check_candidate
        for status, new_run in (("analyzed", False), ("validated", False), ("validated", True)):
            with self.subTest(status=status, new_run=new_run), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = self.state(root, status, analysis=True)
                entry = state["subproblems"]["Q1"]
                primary = root / entry["solution_workbook"]
                analysis = root / entry["result_analysis_workbook"]
                original, = (root / "_candidates").glob(f"*/{analysis.name}")
                original_hash = hashlib.sha256(original.read_bytes()).hexdigest()
                candidate = original
                if new_run:
                    candidate = run_python_stage(root, root / entry["result_analysis_code"],
                                                 {"model": root / "input.json"})
                    self.assertNotEqual(candidate.parent.name, original.parent.name)
                    self.assertNotEqual(hashlib.sha256(candidate.read_bytes()).hexdigest(), original_hash)
                    self.assertEqual(load_state(root), state)
                state_path = root / RECEIPT.PROJECT_TX.STATE_RELATIVE_PATH
                before_state, before_tree = state_path.read_bytes(), receipt_tree(root)
                primary_bytes = primary.read_bytes()
                result = check_candidate(root, candidate)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                saved = load_state(root)
                current = saved["subproblems"]["Q1"]
                if new_run:
                    self.assertEqual(current["status"], "analyzed")
                    self.assertEqual(current["analysis_execution_status"], "accepted")
                    self.assertEqual(current["result_analysis_status"], "passed")
                    self.assertEqual(current["primary_execution_status"], "accepted")
                    self.assertEqual(current["result_quality_status"], "passed")
                    self.assertEqual(analysis.read_bytes(), candidate.read_bytes())
                    self.assertEqual(current["validated_artifact_hashes"]["result_analysis_workbook"],
                                     hashlib.sha256(candidate.read_bytes()).hexdigest())
                    self.assertEqual(current["validated_artifact_hashes"]["solution_workbook"],
                                     entry["validated_artifact_hashes"]["solution_workbook"])
                    self.assertEqual(primary.read_bytes(), primary_bytes)
                    self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(), original_hash)
                    self.assertEqual(RECEIPT.PROJECT_TX.state_generation(saved),
                                     RECEIPT.PROJECT_TX.state_generation(state) + 1)
                else:
                    self.assertEqual(current["status"], status)
                    self.assertEqual(saved, state)
                    self.assertEqual(state_path.read_bytes(), before_state)
                    self.assertEqual(receipt_tree(root), before_tree)
                for workbook in (primary, analysis):
                    result = check_candidate(root, workbook, write=False)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_not_required_allows_later_states_without_analysis_artifacts(self):
        for status in ("validated", "written", "completed"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = self.state(root, status)
                self.assertEqual(STATE.validate_state_payload(state, project_root=root), [])

    def test_not_required_is_not_analyzed_and_needs_accepted_primary_and_reason(self):
        for case in ("analyzed", "pending_primary", "missing_reason"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = self.state(root, "analyzed" if case == "analyzed" else "validated")
                entry = state["subproblems"]["Q1"]
                if case == "pending_primary":
                    entry["primary_execution_status"] = "pending"
                if case == "missing_reason":
                    entry.pop("result_analysis_requirement_reason")
                self.assertTrue(STATE.validate_state_payload(state, project_root=root))

    def test_primary_changes_clear_gate_decision_but_analysis_and_figure_changes_do_not(self):
        for event in ("primary_code_changed", "data_changed", "solution_workbook_changed",
                      "semantic_identity_changed", "analysis_code_changed", "figure_bundle_changed"):
            with self.subTest(event=event):
                entry = {"result_analysis_requirement_reason": "Previously required",
                         "analysis_methods": ["sensitivity"], "result_analysis_status": "pending"}
                report = TRANSITIONS.apply_local_event(entry, event, CONTRACT)
                cleared = event not in {"analysis_code_changed", "figure_bundle_changed"}
                self.assertEqual("result_analysis_requirement_reason" not in entry, cleared)
                self.assertEqual(entry["analysis_methods"], ["sensitivity"])
                if cleared:
                    self.assertIsNone(report["status_updates"]["result_analysis_requirement_reason"])

    def test_dependency_transition_clears_old_gate_and_has_valid_stale_coverage(self):
        from tests.test_v900_state_transitions import state_with_dependency
        state = state_with_dependency("result")
        for entry in state["subproblems"].values():
            entry.update(result_analysis_requirement_reason="Old decision",
                         artifact_hashes={"primary_code": "b" * 64},
                         validated_artifact_hashes={"primary_code": "a" * 64})
        TRANSITIONS.apply_transition(state, event="primary_code_changed", source_question="Q1", contract=CONTRACT)
        for entry in state["subproblems"].values():
            self.assertNotIn("result_analysis_requirement_reason", entry)
        own = state["subproblems"]["Q1"]
        self.assertEqual(STATE._validate_hashes("Q1", own, "designed"), [])
        own["stale_layers"].append("robustness_workbook")
        self.assertTrue(STATE._validate_hashes("Q1", own, "designed"))


if __name__ == "__main__":
    unittest.main()
