"""Sync must not commit observations after their original source bytes change."""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml

from tests.test_sync_project import load_syncer, setup_project
from tests.current_receipt_fixture import (deliver_stage, load_state, promote_stage,
                                           replace_config, run_python_stage)


class SyncSourceReadSetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.result = setup_project(
            self.root, status="solved", phase="solve_validate",
            include_analysis=False, include_analysis_code=False,
        )
        self.state_path = self.root / "state/project_state.yaml"
        self.framework_path = self.root / "模型论文框架.md"
        self.sync = load_syncer()

    def _accept_current_bytes(self):
        state = load_state(self.root)
        entry = state["subproblems"]["Q1"]
        self.assertEqual(entry["primary_execution_status"], "accepted")
        report = self.sync.synchronize(self.root, write=False)
        self.assertEqual(report["questions"]["Q1"]["issues"], [])
        for layer in ("data", "primary_code", "solution_workbook"):
            self.assertEqual(report["questions"]["Q1"]["artifact_hashes"][layer],
                             entry["validated_artifact_hashes"][layer])

    def _assert_concurrent_edit_is_blocked(self, target: Path):
        before_state = self.state_path.read_bytes()
        before_framework = self.framework_path.read_bytes()
        original = self.sync.PROJECT_TX.commit_project_state

        def interleave(*args, **kwargs):
            target.write_bytes(target.read_bytes() + b"\n# concurrent edit\n")
            return original(*args, **kwargs)

        with patch.object(self.sync.PROJECT_TX, "commit_project_state", side_effect=interleave):
            with self.assertRaises(self.sync.PROJECT_TX.ReadSetConflictError):
                self.sync.synchronize(self.root, write=True)
        self.assertEqual(self.state_path.read_bytes(), before_state)
        self.assertEqual(self.framework_path.read_bytes(), before_framework)
        self.assertFalse((self.root / "sync_report.yaml").exists())
        self.assertFalse((self.root / self.sync.PROJECT_TX.JOURNAL_RELATIVE_PATH).exists())

    def test_post_observation_edits_of_code_input_and_workbook_are_blocked(self):
        for relative in (
            "问题一求解/问题一求解.py", "input.json", "问题一求解/问题一求解结果.xlsx",
        ):
            with self.subTest(relative=relative):
                # Each case gets fresh original bytes and accepted identities.
                with tempfile.TemporaryDirectory() as temp:
                    self.root = Path(temp).resolve()
                    self.result = setup_project(
                        self.root, status="solved", phase="solve_validate",
                        include_analysis=False, include_analysis_code=False,
                    )
                    self.state_path = self.root / "state/project_state.yaml"
                    self.framework_path = self.root / "模型论文框架.md"
                    self._accept_current_bytes()
                    self._assert_concurrent_edit_is_blocked(self.root / relative)

    def test_declared_helper_edit_after_observation_is_blocked(self):
        helper = self.result / "helper.py"
        helper.write_text("VALUE = 1\n", encoding="utf-8")
        source = self.result / "问题一求解.py"
        _, config = self.sync.STAGE_CODE.parse_stage_config(source)
        config["code_dependencies"].append({
            "path": helper.relative_to(self.root).as_posix(),
            "sha256": hashlib.sha256(helper.read_bytes()).hexdigest()})
        source.write_text(replace_config(source.read_text(encoding="utf-8"), config), encoding="utf-8", newline="\n")
        deliver_stage(self.root, source)
        candidate = run_python_stage(self.root, source, {"samples": self.root / "input.json"})
        self.assertEqual(promote_stage(self.root, candidate)[0], [])
        self._accept_current_bytes()
        self._assert_concurrent_edit_is_blocked(helper)

    def test_workbook_edit_during_snapshot_is_not_late_captured(self):
        self._accept_current_bytes()
        workbook = self.result / "问题一求解结果.xlsx"
        original = self.sync._snapshot_question

        def interleave(*args, **kwargs):
            snapshot = original(*args, **kwargs)
            workbook.write_bytes(workbook.read_bytes() + b"\n# changed after validation\n")
            return snapshot

        before_state = self.state_path.read_bytes()
        with patch.object(self.sync, "_snapshot_question", side_effect=interleave):
            with self.assertRaises(self.sync.PROJECT_TX.ReadSetConflictError):
                self.sync.synchronize(self.root, write=True)
        self.assertEqual(self.state_path.read_bytes(), before_state)
        self.assertFalse((self.root / "sync_report.yaml").exists())


if __name__ == "__main__":
    unittest.main()
