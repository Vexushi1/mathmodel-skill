"""Current project writes reject ambiguous or retired State before any mutation."""
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import project_transaction as TX
import project_solver_backend as BACKEND
import sync_project as SYNC


def tree_bytes(root):
    return {path.relative_to(root).as_posix():
            ("link", os.readlink(path)) if path.is_symlink() else
            ("file", path.read_bytes()) if path.is_file() else ("directory",)
            for path in root.rglob("*")}


def current_state():
    return {"project": {"evidence_format": "2.0.0", "state_generation": 0}, "subproblems": {}}


class CurrentProjectWriteTests(unittest.TestCase):
    def test_rejected_formats_do_not_lock_recover_archive_or_write_sync_report(self):
        sources = (
            None, "project: {}\n", "project:\n  evidence_format: 1.4.0\n",
            "project:\n  evidence_format: 9.0.0\n",
            "project:\n  evidence_format: 1.4.0\nproject:\n  evidence_format: 2.0.0\n",
            "project:\n  evidence_format: 1.4.0\n  'evidence_format': 2.0.0\n",
            "project:\n  evidence_format: 2.0.0\n'project':\n  evidence_format: 1.4.0\n",
            "project: {evidence_format: 2.0.0}\n",
            "project:\n  nested:\n    evidence_format: 2.0.0\n",
            "defaults: &p\n  evidence_format: 2.0.0\nproject: *p\n",
            "project:\n  <<: {evidence_format: 1.4.0}\n  evidence_format: 2.0.0\n",
            "project:\n  evidence_format: 2.0.0\n---\nproject:\n  evidence_format: 1.4.0\n",
        )
        for source in sources:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / TX.STATE_RELATIVE_PATH
                if source is not None:
                    path.parent.mkdir()
                    path.write_text(source, encoding="utf-8")
                (root / TX.FRAMEWORK_RELATIVE_PATH).write_text("existing framework\n", encoding="utf-8")
                before = tree_bytes(root)
                calls = (
                    lambda: TX.commit_project_state(root, current_state(), expected_generation=0),
                    lambda: TX.load_state_for_update(root),
                    lambda: TX.recover_project_transaction(root),
                    lambda: TX.prepare_history_archive(root, "state/history/test", expected_generation=0,
                        expected_file_hashes={TX.STATE_RELATIVE_PATH: TX.sha256_file(path) if path.is_file() else None}),
                    lambda: SYNC.synchronize(root, write=True),
                    lambda: BACKEND.select_project_backend(root, backend="python", reason="Synthetic selection",
                        expected_generation=0),
                    lambda: BACKEND.migrate_project_backend(root, target_backend="matlab", reason="Synthetic migration",
                        expected_generation=0, expected_state_sha256="a" * 64,
                        confirmed_preview_sha256="b" * 64, confirmed_effects_sha256="c" * 64,
                        confirm_migration=True),
                )
                for call in calls:
                    with self.assertRaises(TX.ProjectFormatError):
                        call()
                    self.assertEqual(tree_bytes(root), before)

    def test_formal_paper_writers_reject_before_reports_cleanup_or_compiler(self):
        import audit_latex_project as audit
        import instantiate_model_paper_framework as framework
        import latex_delivery as delivery
        import render_paper as render

        profile = {"engine": "xelatex", "bibliography": "none", "sequence": ["xelatex"]}
        for source in (None, "project:\n  evidence_format: 1.0.0\n",
                       "project:\n  evidence_format: 1.0.0\n  'evidence_format': 2.0.0\n"):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                final = root / "final_latex"
                final.mkdir()
                main = final / "main.tex"
                main.write_text("\\documentclass{article}\\begin{document}x\\end{document}", encoding="utf-8")
                main.with_suffix(".pdf").write_bytes(b"existing PDF")
                main.with_suffix(".fls").write_bytes(b"existing dependency evidence")
                (root / TX.FRAMEWORK_RELATIVE_PATH).write_text("existing project framework", encoding="utf-8")
                if source is not None:
                    (root / "state").mkdir()
                    (root / TX.STATE_RELATIVE_PATH).write_text(source, encoding="utf-8")
                before = tree_bytes(root)
                for operation in (
                    lambda: audit.write_audit_report(main_file=main, findings=[]),
                    lambda: delivery.write_compile_report(project=final, main=main, profile="test",
                        engine="xelatex", bibliography="none", sequence=["xelatex"]),
                    lambda: render.compile_project(final, main, profile, None, None, None),
                    lambda: framework._write_or_print("new framework", root / TX.FRAMEWORK_RELATIVE_PATH),
                    lambda: audit.write_audit_report(main_file=main, findings=[], mode="template_smoke"),
                ):
                    with self.assertRaises(TX.ProjectFormatError):
                        operation()
                    self.assertEqual(tree_bytes(root), before)
                with patch.object(sys, "argv", ["render_paper.py", str(final), "--profile", "test", "--clean"]), \
                        patch.object(render, "load_profiles", return_value={"test": profile}), \
                        patch.object(render, "run") as compiler:
                    with self.assertRaises(SystemExit):
                        render.main()
                compiler.assert_not_called()
                self.assertEqual(tree_bytes(root), before)

    def test_current_machine_yaml_variants_keep_normal_commit(self):
        for text in (
            "project:\n  evidence_format: 2.0.0\nsubproblems: {}\n",
            "project:\n  evidence_format: '2.0.0'\n  note: '[literal # text]'\nsubproblems: {}\n",
            "\ufeffproject:\r\n  evidence_format: \"2.0.0\"\r\ncapabilities: {}\r\nitems: []\r\n",
        ):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / TX.STATE_RELATIVE_PATH
                path.parent.mkdir()
                path.write_bytes(text.encode("utf-8"))
                state = TX.require_current_project(root)
                self.assertEqual(tree_bytes(root), {"state": ("directory",), TX.STATE_RELATIVE_PATH: ("file", text.encode("utf-8"))})
                TX.commit_project_state(root, state, expected_generation=0)
                self.assertEqual(TX.require_current_project(root)["project"]["state_generation"], 1)

    def test_candidate_cannot_remove_current_format_before_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / TX.STATE_RELATIVE_PATH
            path.parent.mkdir()
            path.write_text(yaml.safe_dump(current_state()), encoding="utf-8")
            before = tree_bytes(root)
            for project in ({}, {"evidence_format": "1.0.0"}, {"evidence_format": "9.0.0"}):
                with self.subTest(project=project), self.assertRaises(TX.ProjectFormatError):
                    TX.commit_project_state(root, {"project": project}, expected_generation=0)
                self.assertEqual(tree_bytes(root), before)

    def test_pending_state_copies_are_checked_before_recovery_or_lock(self):
        for copy in ("live", "staged", "backup"):
            with self.subTest(copy=copy), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / TX.STATE_RELATIVE_PATH
                path.parent.mkdir()
                state = current_state()
                path.write_text(yaml.safe_dump(state), encoding="utf-8")
                (root / "companion.txt").write_text("old", encoding="utf-8")

                def interrupt(point):
                    if point == "after_journal_prepared":
                        raise RuntimeError("prepared")

                with self.assertRaisesRegex(RuntimeError, "prepared"):
                    TX.commit_project_state(root, deepcopy(state), expected_generation=0,
                        writes_before_state=[("companion.txt", "new")], failure_hook=interrupt)
                journal_path = root / TX.JOURNAL_RELATIVE_PATH
                journal = yaml.safe_load(journal_path.read_bytes())
                entry = next(row for row in journal["entries"] if row["path"] == TX.STATE_RELATIVE_PATH)
                target = path if copy == "live" else root / entry[copy]
                target.write_text("project:\n  evidence_format: 1.4.0\n  evidence_format: 2.0.0\n", encoding="utf-8")
                if copy != "live":
                    entry["new_sha256" if copy == "staged" else "old_sha256"] = TX.sha256_file(target)
                    journal_path.write_text(yaml.safe_dump(journal), encoding="utf-8")
                (root / TX.LOCK_RELATIVE_PATH).unlink()
                before = tree_bytes(root)
                for operation in (TX.load_state_for_update, TX.recover_project_transaction):
                    with self.assertRaises(TX.ProjectFormatError):
                        operation(root)
                    self.assertEqual(tree_bytes(root), before)


if __name__ == "__main__":
    unittest.main()
