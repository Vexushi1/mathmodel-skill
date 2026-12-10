"""C2 submission replay over current accepted numerical and paper evidence."""
from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch

import yaml

from tests import test_b2b5_continuous_acceptance as paper_fixture
from tests.test_audit_package_completeness import archive

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_project as SYNC
import validate_submission_package as PACKAGE


class C2SubmissionGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paper_fixture.B2b5ContinuousAcceptanceTests.setUpClass()

    @classmethod
    def tearDownClass(cls):
        paper_fixture.B2b5ContinuousAcceptanceTests.tearDownClass()

    def setUp(self):
        self.paper = paper_fixture.B2b5ContinuousAcceptanceTests()
        self.addCleanup(self.paper.doCleanups)
        self.paper.setUp()
        self.root = self.paper.root

    def prepare_submission(self):
        self.paper.reload()
        self.paper.state["artifacts"]["submission_package"] = "submission/fixture.zip"
        paper_fixture.save(self.root, self.paper.state)
        synced = SYNC.synchronize(self.root, write=True, delivery_scope="design")
        self.assertEqual(synced["status"], "passed", synced)
        self.paper.reload()
        audit, compiled = self.paper.proof()
        self.assertEqual(audit["audit_schema_version"], "2.0.0")
        self.assertEqual(compiled["report_schema_version"], "5.0.0")
        return archive(self.root)

    @staticmethod
    def _activate(root: Path) -> None:
        path = root / "state/project_state.yaml"
        state = yaml.safe_load(path.read_text(encoding="utf-8"))
        state["review_receipt_policy"] = {
            "protocol_version": "1.0.0", "mode": "enforce_scoped",
            "requirements": [{"gate": "final_review_and_delivery", "questions": ["Q1"],
                              "object_ids": ["final_latex/main.tex"],
                              "roles": [{"role": "semantic_reviewer", "check_ids": ["fit"]},
                                        {"role": "adversarial_reviewer", "check_ids": ["fit"]}]}],
        }
        path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")

    @staticmethod
    def _failed_gate() -> dict:
        return {"status": "failed", "issues": ["required final review is stale"],
                "receipt_ids": [], "coverage_boundary": "declared_scope_only",
                "observed_sources": {"project": {}, "skill": {}}}

    @staticmethod
    def _passed_gate() -> dict:
        return {"status": "passed", "issues": [], "receipt_ids": ["R1", "R2"],
                "coverage_boundary": "declared_scope_only", "selected_snapshots": [],
                "observed_sources": {"project": {}, "skill": {}}}

    def test_submission_sync_consumes_opt_in_final_review_and_does_not_write_on_failure(self):
        self._activate(self.root)
        self.prepare_submission()
        state_path = self.root / "state/project_state.yaml"
        state_bytes = state_path.read_bytes()
        with patch("review_receipt_consumption.evaluate_gate", return_value=self._failed_gate()) as gate:
            report = SYNC.synchronize(self.root, write=True, delivery_scope="submission")
        gate.assert_called_once()
        self.assertEqual(report["claim_paper_gate"]["status"], "passed", report)
        self.assertEqual(report["review_receipt_gate"]["status"], "failed")
        self.assertTrue(any("required final review is stale" in issue for issue in report["issues"]))
        self.assertEqual(state_path.read_bytes(), state_bytes)

    def test_current_submission_without_receipt_policy_does_not_require_receipts(self):
        self.prepare_submission()
        with patch("review_receipt_consumption.evaluate_gate") as gate:
            report = SYNC.synchronize(self.root, write=False, delivery_scope="submission")
        gate.assert_not_called()
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual(report["claim_paper_gate"]["status"], "passed", report)
        self.assertNotIn("review_receipt_gate", report)

    def test_undeclared_final_gate_retains_submission_report_write(self):
        self._activate(self.root)
        state_path = self.root / "state/project_state.yaml"
        state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
        requirement = state["review_receipt_policy"]["requirements"][0]
        requirement["gate"] = "model_challenge"
        requirement["object_ids"] = ["Q1:model"]
        challenge = yaml.safe_load((ROOT / "core/model_approval_contract.yaml").read_text(encoding="utf-8"))
        requirement["roles"] = [
            {"role": challenge["model_challenge"][name]["role"],
             "check_ids": challenge["model_challenge"][name]["must_check"]}
            for name in ("reviewer_pass", "devils_advocate_pass")
        ]
        state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
        self.prepare_submission()
        before = state_path.read_bytes()
        not_assessed = {"status": "not_assessed", "issues": [], "receipt_ids": [],
                        "coverage_boundary": "declared_scope_only",
                        "observed_sources": {"project": {}, "skill": {}}}
        with patch("review_receipt_consumption.evaluate_gate", return_value=not_assessed):
            report = SYNC.synchronize(self.root, write=True, delivery_scope="submission")
        self.assertEqual(report["status"], "passed", report)
        self.assertTrue(report["write"])
        self.assertTrue(report["write_performed"])
        self.assertFalse(report["state_write_performed"])
        self.assertEqual(state_path.read_bytes(), before)
        self.assertEqual(report["review_receipt_gate"]["status"], "not_assessed")

    def test_final_pass_replays_submission_without_rewriting_reviewed_files(self):
        self._activate(self.root)
        self.prepare_submission()
        watched = [self.root / name for name in (
            "state/project_state.yaml", "模型论文框架.md", "sync_report.yaml")]
        before = {path: path.read_bytes() for path in watched}
        with patch("review_receipt_consumption.evaluate_gate", return_value=self._passed_gate()):
            report = SYNC.synchronize(self.root, write=True, delivery_scope="submission")
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual(report["claim_paper_gate"]["status"], "passed", report)
        self.assertFalse(report["write"])
        self.assertTrue(report["write_requested"])
        self.assertEqual(report["review_receipt_gate"]["status"], "passed")
        self.assertEqual({path: path.read_bytes() for path in watched}, before)

    def test_final_read_only_replay_rejects_source_changed_after_observation(self):
        self._activate(self.root)
        self.prepare_submission()
        state_path = self.root / "state/project_state.yaml"
        state_before = state_path.read_bytes()
        source = self.root / "constraints.json"
        original = source.read_bytes()

        def change_input_after_observation(*_args):
            source.write_bytes(original + b"\n")

        with (patch("review_receipt_consumption.evaluate_gate", return_value=self._passed_gate()),
              patch.object(SYNC.CONFORMANCE, "assert_observed", side_effect=change_input_after_observation)):
            with self.assertRaises(SYNC.PROJECT_TX.ReadSetConflictError):
                SYNC.synchronize(self.root, write=True, delivery_scope="submission")
        self.assertEqual(state_path.read_bytes(), state_before)

    def test_direct_package_validation_rechecks_opt_in_final_review(self):
        self._activate(self.root)
        package = self.prepare_submission()
        with patch("review_receipt_consumption.evaluate_gate", return_value=self._failed_gate()) as gate:
            report = PACKAGE.validate_package(self.root, package)
        gate.assert_called_once()
        self.assertEqual(report["status"], "failed")
        self.assertTrue(any("required final review is stale" in issue for issue in report["issues"]))


if __name__ == "__main__":
    unittest.main()
