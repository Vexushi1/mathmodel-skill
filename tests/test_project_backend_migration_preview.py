"""Evidence-bound migration proposals using actual current Python stage receipts."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import project_solver_backend as preview
import project_transaction as transaction
import stage_code
import validate_user_execution as receipts
from solver_backend_mixed_smoke import python_primary as current_python_primary, python_analysis as current_python_analysis
from tests.current_receipt_fixture import (deliver_stage, file_hash, instantiate_stage, promote_stage,
                                           replace_config, run_python_stage, save_state)
from stage_inputs import observe_inputs


def files(root):
    return {p.relative_to(root).as_posix(): file_hash(p) for p in root.rglob("*") if p.is_file()}


def load(root):
    return yaml.safe_load((root / transaction.STATE_RELATIVE_PATH).read_text(encoding="utf-8"))


def python_primary(root, question, upstream):
    """Execute and accept the actual current scalar stage."""
    current_python_primary(root, question, upstream)


def update_receipt(root, relative, updates):
    book = openpyxl.load_workbook(root / relative)
    try:
        sheet = book["运行配置"]
        found = {row[0].value: row[1] for row in sheet.iter_rows(min_row=2)}
        for key, value in updates.items():
            if key in found:
                found[key].value = value
            else:
                sheet.append((key, value))
        book.save(root / relative)
    finally:
        book.close()


def matlab_stage(root, question="Q1", stage="analysis"):
    """Record an unexecuted current MATLAB source for mixed-history diagnosis."""
    state = load(root)
    number = stage_code.question_number(question)
    problem = stage_code.question_name(question)
    filename = f"q{number}_{'solver' if stage == 'primary' else 'analysis'}.m"
    entry = state["subproblems"].setdefault(question, {"status": "designed", "result_analysis_status": "pending"})
    updates = {"problem_name": problem,
               "expected_workbook": f"{problem}求解/{problem}{'求解结果' if stage == 'primary' else '结果深化分析'}.xlsx"}
    if stage == "analysis":
        updates.update(primary_workbook=entry["solution_workbook"],
                       primary_workbook_sha256=entry["validated_artifact_hashes"]["solution_workbook"])
        entry.update(result_analysis_requirement_reason="Static independent sensitivity requirement",
                     analysis_methods=["参数敏感性"])
    template = ROOT / "templates/code/current" / ("q1_solver.m" if stage == "primary" else "q1_analysis.m")
    relative = f"{problem}求解/{filename}"
    code, config, _ = instantiate_stage(root, template, relative, updates=updates)
    code.write_text(code.read_text(encoding="utf-8").replace("q1_solver(bindings)", f"q{number}_solver(bindings)", 1)
                    .replace("q1_analysis(bindings)", f"q{number}_analysis(bindings)", 1), encoding="utf-8", newline="\n")
    codekey, hashkey, _ = preview._STAGE_KEYS[stage]
    observation = observe_inputs(root, config, state)
    assert not observation["issues"], observation["issues"]
    entry.update({codekey: relative, hashkey: file_hash(code), f"{stage}_execution_status": "awaiting_user_execution",
                  "data_hash": observation["semantic_data_sha256"]})
    entry.setdefault("solver_execution", {})[stage] = {
        "backend": "matlab", "selection_reason": "Static MATLAB source under review",
        "bundle_sha256": stage_code.stage_code_fingerprint(root, code)["bundle_sha256"]}
    save_state(root, state)
    return relative


def python_analysis(root):
    """Execute and accept current sensitivity evidence."""
    current_python_analysis(root)


class MigrationPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.base_tmp.name)
        shutil.copyfile(ROOT / "tests/fixtures/solver_backends/input.json", cls.base / "input.json")
        python_primary(cls.base, "问题一", False)

    @classmethod
    def tearDownClass(cls):
        cls.base_tmp.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / "project"
        shutil.copytree(self.base, self.root)

    def change(self, mutate):
        state = load(self.root)
        mutate(state)
        save_state(self.root, state)

    def run_preview(self, target="python", reason="全题统一工程后端"):
        before = files(self.root)
        report = preview.preview_migration(self.root, target_backend=target, reason=reason)
        self.assertEqual(files(self.root), before, "preview changed project bytes or created files")
        self.assertFalse(report["migration_authorized"])
        self.assertFalse(report["write_supported"])
        self.assertFalse(report["execution_authorized"])
        self.assertFalse(report["schema_validated"])
        if report["issues"]:
            self.assertEqual(report["status"], "blocked")
            self.assertIsNone(report["preview_sha256"])
            self.assertEqual(report["state_delta"], [])
        else:
            self.assertEqual(report["status"], "ready_for_review")
            self.assertTrue(report["coverage_complete"])
            self.assertEqual(len(report["preview_sha256"]), 64)
        return report

    def ready(self, **kwargs):
        report = self.run_preview(**kwargs)
        self.assertEqual(report["issues"], [])
        return report

    def blocked(self, text, **kwargs):
        report = self.run_preview(**kwargs)
        self.assertIn(text, "\n".join(report["issues"]))
        return report

    def test_same_language_rechecks_real_primary_without_reaccepting(self):
        report = self.ready()
        primary = report["stages"][0]
        self.assertEqual(primary["evidence_status"], "accepted_rechecked")
        self.assertEqual(primary["action"], "retain_candidate")
        self.assertEqual(report["effects"]["retired_stages"], [])
        self.assertIn("问题一求解/问题一求解结果.xlsx", report["expected_file_hashes"])
        self.assertIsNone(report["expected_file_hashes"]["问题一求解/q1_solver.m"])

    def test_target_change_withdraws_current_binding_but_preserves_original_files(self):
        report = self.ready(target="matlab")
        removed = {tuple(row["path"]) for row in report["state_delta"] if row["operation"] == "remove"}
        for key in ("code", "primary_code_sha256", "solution_workbook", "validated_data_hash"):
            self.assertIn(("subproblems", "Q1", key), removed)
        self.assertIn(("subproblems", "Q1", "solver_execution", "primary", "validated_bundle_sha256"), removed)
        self.assertNotIn(("subproblems", "Q1", "selected_model"), removed)

    def test_deterministic_digest_binds_target_reason_and_raw_state(self):
        first = self.ready()
        self.assertEqual(first, self.ready())
        self.assertNotEqual(first["preview_sha256"], self.ready(target="matlab")["preview_sha256"])
        self.assertNotEqual(first["preview_sha256"], self.ready(reason="different reviewed requirement")["preview_sha256"])
        with (self.root / transaction.STATE_RELATIVE_PATH).open("a", encoding="utf-8") as handle:
            handle.write("\n# same generation, different raw bytes\n")
        self.assertNotEqual(first["preview_sha256"], self.ready()["preview_sha256"])

    def test_independent_mixed_question_is_not_lost_or_majority_voted(self):
        matlab_stage(self.root, "Q3", "primary")
        report = self.blocked("coexist")
        self.assertIsNone(report["candidate_backend"])
        self.assertTrue(any("Q3.primary" in item for item in report["issues"]))

    def test_analysis_only_retirement_keeps_valid_primary(self):
        python_analysis(self.root)
        self.change(lambda s: s["subproblems"]["Q1"].update(
            artifacts_stale=True, stale_layers=["analysis_code"]))
        report = self.ready()
        self.assertEqual(report["effects"]["retired_stages"], [{"question": "Q1", "stage": "analysis"}])
        changed = {tuple(row["path"]) for row in report["state_delta"]}
        self.assertNotIn(("subproblems", "Q1", "code"), changed)
        self.assertNotIn(("subproblems", "Q1", "primary_execution_status"), changed)

    def test_primary_retirement_captures_analysis_before_gate_reason_is_cleared(self):
        python_analysis(self.root)
        candidate, effects = self.retire_graph(load(self.root))
        self.assertEqual({item["stage"] for item in effects["retired_stages"]}, {"primary", "analysis"})
        self.assertEqual(candidate["subproblems"]["Q1"]["analysis_execution_status"], "pending")

    def test_both_same_language_accepted_stages_are_rechecked(self):
        python_analysis(self.root)
        report = self.ready()
        self.assertEqual([item["evidence_status"] for item in report["stages"]], ["accepted_rechecked"] * 2)
        self.assertEqual(report["effects"]["retired_stages"], [])

    def test_not_required_old_analysis_is_unbound_not_activated(self):
        python_analysis(self.root)
        self.change(lambda s: s["subproblems"]["Q1"].update(result_analysis_status="not_required", result_analysis_requirement_reason="No alternative-world claim"))
        report = self.ready()
        self.assertFalse(report["stages"][1]["active"])
        self.assertEqual(report["stages"][1]["action"], "historical_inactive")
        self.assertEqual(report["effects"]["retired_stages"], [])
        self.assertFalse(any(row["path"][-1] == "result_analysis_status" for row in report["state_delta"]))

    def test_unregistered_opposite_code_does_not_choose_or_gain_acceptance(self):
        (self.root / "问题一求解/q1_solver.m").write_text("historical unregistered source", encoding="utf-8")
        report = self.ready()
        self.assertIn("问题一求解/q1_solver.m", report["observed_unbound_files"])
        self.assertEqual(report["effects"]["retired_stages"], [])

    def test_unregistered_analysis_workbook_does_not_activate_gate(self):
        (self.root / "问题一求解/问题一结果深化分析.xlsx").write_bytes(b"historical opaque bytes")
        report = self.ready()
        self.assertEqual(report["stages"][1]["action"], "not_activated")
        self.assertIn("问题一求解/问题一结果深化分析.xlsx", report["observed_unbound_files"])

    def test_empty_stage_selectors_are_diagnostic_not_accepted(self):
        self.change(lambda s: s["subproblems"].update(Q2={"solver_execution": {"primary": {}}}))
        report = self.ready()
        q2 = [row for row in report["stages"] if row["question"] == "Q2"]
        self.assertEqual(q2[0]["action"], "planned")

    def test_accepted_without_binding_is_blocked(self):
        self.change(lambda s: s["subproblems"].update(Q2={"primary_execution_status": "accepted"}))
        self.blocked("accepted stage has no source bindings")

    def test_missing_registered_source_is_blocked(self):
        state = load(self.root)
        (self.root / state["subproblems"]["Q1"]["code"]).unlink()
        self.blocked("declared source is missing")

    def test_same_generation_mid_read_mutation_blocks_proposal(self):
        original = stage_code.parse_stage_config
        def change(*args, **kwargs):
            with (self.root / transaction.STATE_RELATIVE_PATH).open("a", encoding="utf-8") as handle:
                handle.write("\n# concurrent manual edit\n")
            return original(*args, **kwargs)
        with patch.object(stage_code, "parse_stage_config", side_effect=change):
            report = preview.preview_migration(self.root, target_backend="python", reason="test")
        self.assertEqual(report["status"], "blocked")
        self.assertIsNone(report["preview_sha256"])
        self.assertEqual(report["state_delta"], [])
        self.assertTrue(any("ReadSetConflictError" in issue for issue in report["issues"]))

    def test_source_change_after_validation_is_detected(self):
        original = receipts.validate_one
        def change(*args, **kwargs):
            result = original(*args, **kwargs)
            with (self.root / "input.json").open("a", encoding="utf-8") as handle:
                handle.write(" ")
            return result
        with patch.object(receipts, "validate_one", side_effect=change):
            report = preview.preview_migration(self.root, target_backend="python", reason="test")
        self.assertEqual(report["status"], "blocked")
        self.assertIsNone(report["preview_sha256"])

    def test_journal_is_not_implicitly_recovered(self):
        journal = self.root / transaction.JOURNAL_RELATIVE_PATH
        journal.write_text("{}", encoding="utf-8")
        before = files(self.root)
        with self.assertRaises(preview.ProjectStateReadError):
            preview.preview_migration(self.root, target_backend="python", reason="test")
        self.assertEqual(files(self.root), before)

    def test_input_byte_drift_hits_actual_input_check(self):
        with (self.root / "input.json").open("a", encoding="utf-8") as handle:
            handle.write(" ")
        self.blocked("当前输入的角色、读取范围或内容与已验收记录不符")

    def test_entry_byte_drift_hits_original_source_binding(self):
        with (self.root / "问题一求解/问题一求解.py").open("a", encoding="utf-8") as handle:
            handle.write("\n# changed after delivery\n")
        self.blocked("primary已交付源码当前SHA-256与登记身份不一致")

    def test_receipt_backend_conflict_cannot_be_fixed_by_changing_target(self):
        update_receipt(self.root, "问题一求解/问题一求解结果.xlsx", {"solver_backend": "matlab"})
        self.blocked("RUN_RECEIPT.solver_backend", target="matlab")

    def test_receipt_bundle_conflict_is_not_accepted(self):
        update_receipt(self.root, "问题一求解/问题一求解结果.xlsx", {"code_bundle_sha256": "e" * 64})
        self.blocked("receipt bundle differs")

    def test_missing_validated_workbook_digest_is_not_preserved(self):
        self.change(lambda s: s["subproblems"]["Q1"]["validated_artifact_hashes"].pop("solution_workbook"))
        self.blocked("lacks its validated raw digest")

    def test_missing_validated_bundle_hits_existing_identity_gate(self):
        self.change(lambda s: s["subproblems"]["Q1"]["solver_execution"]["primary"].pop("validated_bundle_sha256"))
        self.blocked("bundle")

    def test_stale_acceptance_is_retired_not_promoted(self):
        self.change(lambda s: s["subproblems"]["Q1"].update(artifacts_stale=True, stale_layers=["solution_workbook"]))
        report = self.ready()
        self.assertEqual(report["stages"][0]["action"], "rebuild_stale")
        self.assertNotEqual(report["stages"][0]["evidence_status"], "accepted_rechecked")

    def test_figure_only_stale_does_not_withdraw_primary(self):
        self.change(lambda s: s["subproblems"]["Q1"].update(artifacts_stale=True, stale_layers=["figure_bundle"]))
        self.assertEqual(self.ready()["stages"][0]["action"], "retain_candidate")

    def test_workbook_tamper_cannot_hide_behind_matching_state_hash(self):
        wb = self.root / "问题一求解/问题一求解结果.xlsx"
        book = openpyxl.load_workbook(wb)
        sheet = book["主结果质量门"]
        headers = [cell.value for cell in sheet[1]]
        sheet.cell(2, headers.index("是否通过") + 1, False)
        book.save(wb); book.close()
        def resave(s):
            for name in ("artifact_hashes", "validated_artifact_hashes"):
                s["subproblems"]["Q1"][name]["solution_workbook"] = file_hash(wb)
        self.change(resave)
        self.blocked("主结果质量门")

    def test_plain_invalid_xlsx_is_blocking_not_successful_absence(self):
        (self.root / "问题一求解/问题一求解结果.xlsx").write_bytes(b"not a workbook")
        self.blocked("BadZipFile")

    def test_canonical_declaration_adapter_is_private_and_not_schema_admission(self):
        report = self.ready()
        self.assertEqual(report["kind"], "canonical_declarations")
        self.assertEqual(report["stages"][0]["evidence_status"], "accepted_rechecked")
        self.assertNotIn("backend", load(self.root)["subproblems"]["Q1"]["solver_execution"]["primary"])

    def test_canonical_and_stage_selectors_conflict_without_side_effect(self):
        self.change(lambda s: s["subproblems"]["Q1"]["solver_execution"]["primary"].update(
            backend="python", selection_reason="Retired per-stage selection"))
        self.blocked("coexist")

    def test_invalid_hash_and_mapping_shapes_block_before_traversal(self):
        for bad in ([], {"solution_workbook": "wrong"}):
            with self.subTest(bad=bad):
                self.change(lambda s: s["subproblems"]["Q1"].update(validated_artifact_hashes=bad))
                self.blocked("validated_artifact_hashes")

    def test_unsupported_question_is_reported_not_silently_skipped(self):
        self.change(lambda s: s["subproblems"].update(Q11={"status": "designed"}))
        self.blocked("unsupported question identity")

    def test_absent_dependency_source_is_blocking(self):
        self.change(lambda s: s["subproblems"]["Q1"].update(depends_on=[{"question": "Q99", "kind": "data"}]))
        self.blocked("subproblems.Q1.depends_on[0].question contains an absent source")

    def test_cross_question_actual_workbook_requires_numeric_dependency(self):
        python_primary(self.root, "问题二", True)
        self.blocked("lacks an explicit numerical")
        self.change(lambda s: s["subproblems"]["Q2"].update(depends_on=[{"question": "Q1", "kind": "model"}]))
        self.blocked("lacks an explicit numerical")
        self.change(lambda s: s["subproblems"]["Q2"].update(depends_on=[{"question": "Q1", "kind": "result"}]))
        self.ready()

    def retire_graph(self, state):
        contract = yaml.safe_load((ROOT / "core/state_transition_contract.yaml").read_text(encoding="utf-8"))
        rows = [{"question": question, "stage": stage,
                 "action": "rebuild_backend" if (question, stage) == ("Q1", "primary") else "retain_candidate"}
                for question, entry in state["subproblems"].items()
                for stage in ("primary", "analysis")
                if preview._has_stage_binding(entry, stage)]
        original = deepcopy(state)
        candidate, effects = preview._retirement_candidate(state, rows, "matlab", "Reviewed source replacement", contract)
        self.assertEqual(state, original)
        return candidate, effects

    def graph_state(self, *questions):
        state = load(self.root)
        for question in questions:
            state["subproblems"][question] = {
                "status": "designed", "code": f"{question}/pending.py",
                "primary_execution_status": "pending", "result_analysis_status": "pending"}
        return state

    def test_typed_numeric_dependents_and_independent_question_are_distinguished(self):
        state = self.graph_state("Q2", "Q3")
        state["subproblems"]["Q2"]["depends_on"] = [{"question": "Q1", "kind": "data"}]
        candidate, effects = self.retire_graph(state)
        self.assertEqual({item["question"] for item in effects["retired_stages"]}, {"Q1", "Q2"})
        self.assertEqual(candidate["subproblems"]["Q3"], state["subproblems"]["Q3"])

    def test_model_only_dependency_is_not_numerical_retirement(self):
        state = self.graph_state("Q2")
        state["subproblems"]["Q2"]["depends_on"] = [{"question": "Q1", "kind": "model"}]
        _, effects = self.retire_graph(state)
        self.assertEqual(effects["retired_stages"], [{"question": "Q1", "stage": "primary"}])

    def test_chained_parameter_data_dependencies_reach_fixed_point(self):
        state = self.graph_state("Q2", "Q3")
        state["subproblems"]["Q2"]["depends_on"] = [{"question": "Q1", "kind": "result"}]
        state["subproblems"]["Q3"]["depends_on"] = [{"question": "Q2", "kind": "parameter"}]
        _, effects = self.retire_graph(state)
        self.assertEqual({row["question"] for row in effects["retired_stages"]}, {"Q1", "Q2", "Q3"})

    def test_cycle_and_diamond_terminate_deterministically(self):
        state = self.graph_state("Q2", "Q3", "Q4")
        graph = {"Q1": ["Q4"], "Q2": ["Q1"], "Q3": ["Q1"], "Q4": ["Q2", "Q3"]}
        for question, sources in graph.items():
            state["subproblems"][question]["depends_on"] = [{"question": source, "kind": "parameter"} for source in sources]
        first = self.retire_graph(state)
        self.assertEqual(first, self.retire_graph(state))
        self.assertEqual(len(first[1]["retired_stages"]), 4)
        import state_transitions
        self.assertTrue(state_transitions.dependency_cycles(state["subproblems"]))

    def test_untyped_or_malformed_dependency_blocks_preview_at_its_original_field(self):
        base = self.graph_state("Q2")
        for dependency in (["Q1"], [{"question": "Q1"}], [{"question": "Q1", "kind": "unknown"}],
                           [None], None, {}):
            with self.subTest(dependency=dependency):
                state = deepcopy(base)
                state["subproblems"]["Q2"].update(
                    depends_on=dependency, human_model_approval_status="approved")
                original = deepcopy(state)
                with self.assertRaisesRegex(ValueError, r"subproblems.Q2.depends_on"):
                    self.retire_graph(state)
                self.assertEqual(state, original)
                save_state(self.root, state)
                field = "subproblems.Q2.depends_on" + ("[0]" if isinstance(dependency, list) else "")
                report = self.blocked(field)
                self.assertFalse(report["coverage_complete"])
                self.assertEqual(load(self.root)["subproblems"]["Q2"]["human_model_approval_status"], "approved")

    def test_retired_question_fields_block_before_evidence_recheck(self):
        base = load(self.root)
        for field in ("problem_types", "model_hash", "validation_status"):
            with self.subTest(field=field):
                state = deepcopy(base)
                state["subproblems"]["Q1"][field] = None
                save_state(self.root, state)
                report = self.blocked(f"subproblems.Q1.{field}")
                self.assertFalse(report["coverage_complete"])

    def test_cli_current_format_errors_are_structured_and_do_not_write(self):
        self.change(lambda state: state["subproblems"]["Q1"].update(problem_types=None))
        before = files(self.root)
        for operation, arguments in (
            ("inspect", ["--migration-target", "matlab", "--reason", "Reviewed implementation change"]),
            ("select", ["--backend", "matlab", "--reason", "Reviewed implementation change", "--expected-generation", "0"]),
        ):
            with self.subTest(operation=operation):
                process = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/project_solver_backend.py"), operation,
                     "--project-root", str(self.root), *arguments],
                    capture_output=True, text=True, encoding="utf-8", check=False,
                )
                self.assertEqual(process.returncode, 2, process.stdout + process.stderr)
                report = yaml.safe_load(process.stdout)
                self.assertEqual(report["status"], "blocked")
                self.assertTrue(any("subproblems.Q1.problem_types" in issue for issue in report["issues"]), report)
                self.assertNotIn("Traceback", process.stderr)
                self.assertEqual(files(self.root), before)

    def test_paper_fragment_closure_preserves_unrelated_mechanism(self):
        self.change(lambda s: s.update(paper_framework={"version": "v0.8-project-memory", "paper_fragments": [
            {"id": "results", "scope": "Q1", "status": "current"},
            {"id": "abstract", "depends_on": ["results"], "status": "current"},
            {"id": "mechanism", "depends_on": [], "status": "current"}]}))
        report = self.ready(target="matlab")
        self.assertEqual(report["effects"]["stale_paper_fragments"], ["abstract", "results"])

    def test_duplicate_fragment_ids_fail_instead_of_silent_overwrite(self):
        self.change(lambda s: s.update(paper_framework={"paper_fragments": [{"id": "a"}, {"id": "a"}]}))
        self.blocked("ids must be unique")

    def test_pure_candidate_does_not_mutate_input_and_does_not_add_a_generation(self):
        state = load(self.root); old = deepcopy(state)
        report = self.ready(target="matlab")
        contract = yaml.safe_load((ROOT / "core/state_transition_contract.yaml").read_text(encoding="utf-8"))
        candidate, _ = preview._retirement_candidate(state, report["stages"], "matlab", "reason", contract)
        self.assertEqual(state, old)
        self.assertEqual(candidate["project"]["state_generation"], old["project"]["state_generation"])
        self.assertEqual(candidate["execution"]["solver_backend"], "matlab")
        self.assertEqual(candidate["subproblems"]["Q1"]["primary_execution_status"], "pending")

    def test_preview_does_not_call_any_transaction_writer(self):
        with patch.object(transaction, "commit_project_state", side_effect=AssertionError("writer called")), \
             patch.object(transaction, "prepare_history_archive", side_effect=AssertionError("archive called")):
            self.ready(target="matlab")

    def test_relative_escape_is_rejected(self):
        self.change(lambda s: s["subproblems"]["Q1"].update(code="../evil.py"))
        self.blocked("StageCodeError")

    @unittest.skipIf(os.name == "nt", "Windows symlink creation may require elevated privileges")
    def test_symlink_source_is_rejected(self):
        source = self.root / "问题一求解/问题一求解.py"
        backup = self.root / "entry_backup.py"
        source.rename(backup); source.symlink_to(backup)
        self.blocked("符号链接")

    def test_hardlink_source_is_rejected(self):
        source = self.root / "问题一求解/问题一求解.py"
        try:
            os.link(source, self.root / "entry_backup.py")
        except OSError as exc:
            self.skipTest(f"hard links unavailable: {exc}")
        self.blocked("independent regular file")

    def test_cli_preview_is_explicit_and_read_only(self):
        before = files(self.root)
        process = subprocess.run([sys.executable, str(ROOT / "scripts/project_solver_backend.py"), "inspect",
            "--project-root", str(self.root), "--migration-target", "matlab", "--reason", "统一"],
            capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(process.returncode, 0, process.stderr)
        report = yaml.safe_load(process.stdout)
        self.assertEqual(report["status"], "ready_for_review")
        self.assertEqual(files(self.root), before)

    def test_cli_rejects_ambiguous_or_incomplete_preview_arguments(self):
        base = [sys.executable, str(ROOT / "scripts/project_solver_backend.py"), "inspect", "--project-root", str(self.root)]
        for flags in (["--migration-target", "matlab"], ["--reason", "test"],
                      ["--migration-target", "matlab", "--reason", "test", "--requested-backend", "python"]):
            with self.subTest(flags=flags):
                process = subprocess.run([*base, *flags], capture_output=True, check=False)
                self.assertEqual(process.returncode, 2)

    def test_invalid_explicit_target_or_reason_is_rejected(self):
        for target, reason in (("auto", "a"), (None, "a"), ("python", " \t"), ("python", None)):
            with self.assertRaises(ValueError):
                preview.preview_migration(self.root, target_backend=target, reason=reason)

    def test_delivered_execution_without_bindings_is_not_a_planned_empty_stage(self):
        for status in ("code_delivered", "awaiting_user_execution", "workbook_received", "rejected"):
            with self.subTest(status=status):
                self.change(lambda state: state["subproblems"].update(Q2={"primary_execution_status": status}))
                self.blocked("execution stage has no source bindings")

    def test_missing_planned_path_with_delivered_status_is_a_conflict(self):
        self.change(lambda state: state["subproblems"].update(Q2={
            "code": "问题二求解/问题二求解.py", "primary_execution_status": "code_delivered"}))
        self.blocked("declared source is missing")

    def test_hex_case_does_not_make_validated_data_a_different_identity(self):
        self.change(lambda state: state["subproblems"]["Q1"].update(
            validated_data_hash=state["subproblems"]["Q1"]["validated_data_hash"].upper()))
        self.assertEqual(self.ready()["stages"][0]["evidence_status"], "accepted_rechecked")

    def rebind_reader_fixture(self, *, config_update=None, prefix="", helpers=(), receipt_update=None):
        """Rerun valid helper changes; leave invalid source changes as counterexamples."""
        state = load(self.root)
        entry = state["subproblems"]["Q1"]
        path = self.root / entry["code"]
        _, config = stage_code.parse_stage_config(path)
        config.update(config_update or {})
        config["code_dependencies"] += [{"path": item, "sha256": file_hash(self.root / item)} for item in helpers]
        source = prefix + replace_config(path.read_text(encoding="utf-8"), config)
        path.write_text(source, encoding="utf-8", newline="\n")
        if helpers:
            deliver_stage(self.root, path)
            candidate = run_python_stage(self.root, path, {"model": self.root / "input.json"})
            issues, _, _ = promote_stage(self.root, candidate)
            self.assertEqual(issues, [])
        elif receipt_update:
            update_receipt(self.root, entry["solution_workbook"], receipt_update)

    def test_declared_helper_is_part_of_the_bound_read_set(self):
        helper = "问题一求解/helper.py"
        (self.root / helper).write_text("VALUE = 2\n", encoding="utf-8")
        self.rebind_reader_fixture(prefix="import helper\n", helpers=[helper])
        report = self.ready()
        self.assertEqual(report["expected_file_hashes"][helper], file_hash(self.root / helper))

    def test_changed_helper_is_rejected_by_original_fingerprint(self):
        helper = "问题一求解/helper.py"
        (self.root / helper).write_text("VALUE = 2\n", encoding="utf-8")
        self.rebind_reader_fixture(prefix="import helper\n", helpers=[helper])
        (self.root / helper).write_text("VALUE = 3\n", encoding="utf-8")
        self.blocked("源码依赖SHA-256不一致")

    def test_missing_helper_is_not_treated_as_external_package(self):
        helper = "问题一求解/helper.py"
        (self.root / helper).write_text("VALUE = 2\n", encoding="utf-8")
        self.rebind_reader_fixture(prefix="import helper\n", helpers=[helper])
        (self.root / helper).unlink()
        self.blocked("源码文件不存在")

    def test_undeclared_project_helper_reaches_original_closure_gate(self):
        (self.root / "问题一求解/helper.py").write_text("VALUE = 2\n", encoding="utf-8")
        self.rebind_reader_fixture(prefix="import helper\n")
        code = self.root / load(self.root)["subproblems"]["Q1"]["code"]
        import validate_code_delivery
        issues, _ = validate_code_delivery.validate_script(self.root, code, "primary")
        self.assertTrue(any("未声明" in item for item in issues), issues)
        self.blocked("已交付源码当前SHA-256与登记身份不一致")

    def test_modern_metadata_cannot_hide_behind_a_legacy_config_marker(self):
        self.rebind_reader_fixture(config_update={"run_receipt_protocol_version": "1.0.0"})
        self.blocked("run_receipt_protocol_version")

    def test_old_receipt_fixture_is_blocked_even_same_language(self):
        self.rebind_reader_fixture(config_update={"run_receipt_protocol_version": "1.0.0"},
                                   receipt_update={"run_receipt_version": "1.0.0"})
        self.change(lambda s: s["subproblems"]["Q1"].pop("solver_execution"))
        self.blocked("run_receipt_protocol_version")

    def test_config_backend_conflict_cannot_be_normalized_into_target(self):
        self.rebind_reader_fixture(config_update={"solver_backend": "matlab"})
        self.blocked("RUN_CONFIG.solver_backend conflicts", target="matlab")

    def test_independent_numerical_recheck_is_not_replaced_by_true_booleans(self):
        wb = self.root / "问题一求解/问题一求解结果.xlsx"
        book = openpyxl.load_workbook(wb)
        sheet = book["均衡残差"]
        headers = [cell.value for cell in sheet[1]]
        sheet.cell(2, headers.index("残差") + 1, 0.1)
        book.save(wb); book.close()
        def bind(s):
            for name in ("artifact_hashes", "validated_artifact_hashes"):
                s["subproblems"]["Q1"][name]["solution_workbook"] = file_hash(wb)
        self.change(bind)
        report = self.blocked("残差")
        self.assertTrue(any("复核" in issue or "容差" in issue or "不通过" in issue for issue in report["issues"]))

    def test_registered_framework_is_in_the_read_set_and_missing_is_blocking(self):
        self.change(lambda s: s.update(paper_framework={"path": "模型论文框架.md"}))
        self.blocked("declared source is missing")
        (self.root / "模型论文框架.md").write_text("# Current project memory\n", encoding="utf-8")
        self.assertEqual(self.ready()["expected_file_hashes"]["模型论文框架.md"], file_hash(self.root / "模型论文框架.md"))

    def test_historical_archive_cannot_become_a_current_solver_path(self):
        self.change(lambda s: s["subproblems"]["Q1"].update(code="state/backend_history/past/问题一求解.py"))
        self.blocked("historical archive cannot be a current source")

    def test_missing_project_state_is_not_an_implicitly_selected_project(self):
        (self.root / transaction.STATE_RELATIVE_PATH).unlink()
        self.blocked("requires an existing project state")

    def test_empty_explicit_project_does_not_gain_execution_eligibility(self):
        save_state(self.root, {"project": {"evidence_format": "2.0.0", "state_generation": 0}, "subproblems": {}})
        report = self.ready(target="matlab")
        self.assertIsNone(report["candidate_backend"])
        self.assertEqual(report["stages"], [])
        self.assertFalse(report["execution_authorized"])

    def test_preview_digest_is_reproducible_from_its_non_authorizing_payload(self):
        report = self.ready()
        payload = deepcopy(report)
        payload["preview_sha256"] = None
        digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                          separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()
        self.assertEqual(report["preview_sha256"], digest)


if __name__ == "__main__":
    unittest.main()
