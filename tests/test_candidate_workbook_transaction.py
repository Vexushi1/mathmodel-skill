"""Workbook and State form one recoverable publication."""
from pathlib import Path
import hashlib
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import project_transaction as tx
from submission_requirements import private_package_path
from validate_user_execution import _candidate_destination, discover


class CandidateTransactionTests(unittest.TestCase):
    def run_interruption(self, *, source_change=False, third_party=False, existing=True):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / "_candidates/run1/问题一求解结果.xlsx"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"PK\x00\xff\x80new")
            target = _candidate_destination(root, source)
            relative = target.relative_to(root).as_posix()
            if existing:
                target.parent.mkdir()
                target.write_bytes(b"previous")
            state_path = root / tx.STATE_RELATIVE_PATH
            state_path.parent.mkdir()
            state_path.write_text("project:\n  state_generation: 0\n  evidence_format: 2.0.0\n", encoding="utf-8")
            self.assertNotIn(source, discover(root))
            original_state = state_path.read_bytes()
            previous_digest = tx.sha256_file(target) if existing else None
            read_set = {tx.STATE_RELATIVE_PATH: tx.sha256_file(state_path),
                        source.relative_to(root).as_posix(): tx.sha256_file(source), relative: previous_digest}
            next_state = {"project": {"evidence_format": "2.0.0"}, "accepted_digest": tx.sha256_file(source)}

            def interrupted(point):
                if point == f"after_replace:{relative}":
                    raise RuntimeError("interruption")

            with self.assertRaisesRegex(RuntimeError, "interruption"):
                tx.commit_project_state(root, next_state, expected_generation=0, expected_file_hashes=read_set,
                                        writes_before_state=[(relative, source.read_bytes())], failure_hook=interrupted)
            self.assertTrue((root / tx.JOURNAL_RELATIVE_PATH).exists())
            if source_change:
                source.write_bytes(b"changed input")
            if third_party:
                target.write_bytes(b"independent writer")
                with self.assertRaises(tx.TransactionRecoveryError):
                    tx.recover_project_transaction(root)
                self.assertEqual(target.read_bytes(), b"independent writer")
                self.assertEqual(state_path.read_bytes(), original_state)
                return
            recovery = tx.recover_project_transaction(root)
            if source_change:
                self.assertEqual(recovery["status"], "rolled_back")
                self.assertEqual(state_path.read_bytes(), original_state)
                self.assertEqual(tx.sha256_file(target) if target.exists() else None, previous_digest)
            else:
                self.assertEqual(recovery["status"], "rolled_forward")
                state = yaml.safe_load(state_path.read_bytes())
                self.assertEqual(state["accepted_digest"], hashlib.sha256(target.read_bytes()).hexdigest())
                self.assertEqual(state["project"]["state_generation"], 1)
            self.assertFalse((root / tx.JOURNAL_RELATIVE_PATH).exists())
            self.assertFalse(tx.recover_project_transaction(root)["recovered"])

    def test_recovery_completes_the_same_verified_bytes(self):
        self.run_interruption()

    def test_input_drift_restores_both_previous_artifacts(self):
        for existing in (True, False):
            with self.subTest(existing=existing):
                self.run_interruption(source_change=True, existing=existing)

    def test_recovery_preserves_concurrent_edits(self):
        for source_change in (True, False):
            with self.subTest(source_change=source_change):
                self.run_interruption(source_change=source_change, third_party=True)

    def test_private_names_and_invalid_destinations(self):
        root = Path(self.id()).resolve()
        for name in ("_candidates/a/book.xlsx", ".hsk-inputs.local.json",
                     "inputs/.sample.xlsx.txn-" + "a" * 32 + "-0.bak"):
            self.assertTrue(private_package_path(name))
        for name in ("_candidates/bad.id/问题一求解结果.xlsx", "_candidates/abc/data.xlsx",
                     "_candidates/a/another/问题一求解结果.xlsx"):
            with self.assertRaises(ValueError):
                _candidate_destination(root, root / name)
