from __future__ import annotations

import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
import sys

SCRIPTS = str(ROOT / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import project_transaction as TX


class ProjectTransactionTests(unittest.TestCase):
    def make_project(self, root: Path, generation: int | None = 0) -> dict:
        (root / "state").mkdir(parents=True, exist_ok=True)
        project = {"competition": "test", "problem": "A", "current_phase": "model_design",
                   "evidence_format": "2.0.0"}
        if generation is not None:
            project["state_generation"] = generation
        state = {"project": project, "subproblems": {}}
        (root / "state/project_state.yaml").write_text(
            yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        (root / "模型论文框架.md").write_text("old framework\n", encoding="utf-8")
        (root / "sync_report.yaml").write_text("status: old\n", encoding="utf-8")
        return state

    def read_state(self, root: Path) -> dict:
        return yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))

    def test_atomic_single_file_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested/value.txt"
            path.parent.mkdir()
            path.write_text("old", encoding="utf-8")
            TX.atomic_write_text(path, "new")
            self.assertEqual(path.read_text(encoding="utf-8"), "new")
            self.assertEqual(list(path.parent.glob(f".{path.name}.*.tmp")), [])

    def test_partial_staging_failures_cleanup_unjournaled_files(self):
        for failure in ("stage_write", "backup_copy", "backup_sync", "hash"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                state = self.make_project(root)
                before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
                if failure == "stage_write":
                    original = TX._write_bytes_fsync
                    def fail_write(path, content):
                        original(path, content)
                        raise OSError("staging failure")
                    target, replacement = "_write_bytes_fsync", fail_write
                elif failure == "backup_copy":
                    original = TX.shutil.copyfile
                    def fail_copy(source, target):
                        original(source, target)
                        raise OSError("staging failure")
                    target, replacement = "shutil.copyfile", fail_copy
                elif failure == "backup_sync":
                    original = TX.os.fsync
                    def fail_sync(descriptor):
                        if list(root.rglob("*.bak")):
                            raise OSError("staging failure")
                        return original(descriptor)
                    target, replacement = "os.fsync", fail_sync
                else:
                    original = TX.sha256_file
                    def fail_hash(path):
                        if path.suffix == ".stage":
                            raise OSError("staging failure")
                        return original(path)
                    target, replacement = "sha256_file", fail_hash
                # Acquire/create the Windows lock before injecting fsync faults.
                TX.load_state_for_update(root)
                with patch.object(TX, target, replacement) if "." not in target else patch(
                    "project_transaction." + target, replacement
                ):
                    with self.assertRaises(OSError):
                        TX.commit_project_state(root, state, expected_generation=0)
                for path, content in before.items():
                    self.assertEqual(path.read_bytes(), content)
                self.assertFalse((root / TX.JOURNAL_RELATIVE_PATH).exists())
                self.assertEqual(list(root.rglob("*.stage")), [])
                self.assertEqual(list(root.rglob("*.bak")), [])

    def test_duplicate_later_target_cleans_earlier_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root)
            with self.assertRaisesRegex(TX.ProjectTransactionError, "duplicate transaction target"):
                TX.commit_project_state(root, state, expected_generation=0,
                                        writes_before_state=[(TX.STATE_RELATIVE_PATH, "temporary")])
            self.assertEqual(self.read_state(root)["project"]["state_generation"], 0)
            self.assertEqual(list(root.rglob("*.stage")), [])
            self.assertEqual(list(root.rglob("*.bak")), [])

    def test_current_project_missing_generation_is_zero_and_first_write_persists_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root, generation=None)
            self.assertEqual(TX.state_generation(state), 0)
            TX.commit_project_state(root, state, expected_generation=0)
            self.assertEqual(self.read_state(root)["project"]["state_generation"], 1)

    def test_generation_conflict_rejects_stale_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_project(root, generation=0)
            _, first, generation = TX.load_state_for_update(root)
            _, stale, stale_generation = TX.load_state_for_update(root)
            self.assertEqual(generation, 0)
            self.assertEqual(stale_generation, 0)
            first["project"]["current_phase"] = "solve_validate"
            TX.commit_project_state(root, first, expected_generation=generation)
            stale["project"]["current_phase"] = "result_analysis"
            with self.assertRaisesRegex(TX.GenerationConflictError, "stale project writer"):
                TX.commit_project_state(root, stale, expected_generation=stale_generation)
            live = self.read_state(root)
            self.assertEqual(live["project"]["state_generation"], 1)
            self.assertEqual(live["project"]["current_phase"], "solve_validate")


    def test_concurrent_same_generation_writer_is_rejected_after_lock_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_project(root, generation=0)
            _, first, first_generation = TX.load_state_for_update(root)
            _, second, second_generation = TX.load_state_for_update(root)
            first["project"]["current_phase"] = "solve_validate"
            second["project"]["current_phase"] = "result_analysis"

            first_inside_commit = threading.Event()
            release_first = threading.Event()
            outcomes: dict[str, object] = {}

            def pause_first(point: str) -> None:
                if point == "after_generation_check":
                    first_inside_commit.set()
                    if not release_first.wait(timeout=5):
                        raise RuntimeError("timed out waiting to release first writer")

            def run_first() -> None:
                try:
                    outcomes["first"] = TX.commit_project_state(
                        root,
                        first,
                        expected_generation=first_generation,
                        failure_hook=pause_first,
                    )
                except Exception as exc:  # noqa: BLE001
                    outcomes["first"] = exc

            def run_second() -> None:
                try:
                    outcomes["second"] = TX.commit_project_state(
                        root,
                        second,
                        expected_generation=second_generation,
                    )
                except Exception as exc:  # noqa: BLE001
                    outcomes["second"] = exc

            thread_one = threading.Thread(target=run_first, daemon=True)
            thread_two = threading.Thread(target=run_second, daemon=True)
            thread_one.start()
            self.assertTrue(first_inside_commit.wait(timeout=5))
            thread_two.start()
            time.sleep(0.1)
            self.assertTrue(thread_two.is_alive(), "second writer should wait for the project lock")
            release_first.set()
            thread_one.join(timeout=5)
            thread_two.join(timeout=5)
            self.assertFalse(thread_one.is_alive())
            self.assertFalse(thread_two.is_alive())
            self.assertIsInstance(outcomes.get("first"), dict)
            self.assertIsInstance(outcomes.get("second"), TX.GenerationConflictError)
            live = self.read_state(root)
            self.assertEqual(live["project"]["state_generation"], 1)
            self.assertEqual(live["project"]["current_phase"], "solve_validate")

    def test_validation_failure_leaves_all_live_files_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root, generation=0)
            before_state = (root / "state/project_state.yaml").read_text(encoding="utf-8")
            before_framework = (root / "模型论文框架.md").read_text(encoding="utf-8")

            def reject(_staged):
                raise ValueError("simulated staged validation failure")

            state["project"]["current_phase"] = "solve_validate"
            with self.assertRaisesRegex(ValueError, "simulated staged validation failure"):
                TX.commit_project_state(
                    root,
                    state,
                    expected_generation=0,
                    writes_before_state=[("模型论文框架.md", "new framework\n")],
                    validators=[reject],
                )
            self.assertEqual((root / "state/project_state.yaml").read_text(encoding="utf-8"), before_state)
            self.assertEqual((root / "模型论文框架.md").read_text(encoding="utf-8"), before_framework)
            self.assertFalse((root / TX.JOURNAL_RELATIVE_PATH).exists())
            self.assertEqual(list(root.rglob("*.stage")), [])
            self.assertEqual(list(root.rglob("*.bak")), [])

    def _crash_and_recover(self, point: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root, generation=0)
            state["project"]["current_phase"] = "solve_validate"

            def crash(current: str):
                if current == point:
                    raise RuntimeError(f"crash at {point}")

            with self.assertRaisesRegex(RuntimeError, "crash at"):
                TX.commit_project_state(
                    root,
                    state,
                    expected_generation=0,
                    writes_before_state=[("模型论文框架.md", "new framework\n")],
                    writes_after_state=[("sync_report.yaml", "status: new\n")],
                    failure_hook=crash,
                )
            self.assertTrue((root / TX.JOURNAL_RELATIVE_PATH).is_file())
            recovered = TX.recover_project_transaction(root)
            self.assertTrue(recovered["recovered"])
            self.assertEqual(recovered["status"], "rolled_forward")
            self.assertEqual((root / "模型论文框架.md").read_text(encoding="utf-8"), "new framework\n")
            self.assertEqual((root / "sync_report.yaml").read_text(encoding="utf-8"), "status: new\n")
            self.assertEqual(self.read_state(root)["project"]["state_generation"], 1)
            self.assertFalse((root / TX.JOURNAL_RELATIVE_PATH).exists())
            self.assertEqual(list(root.rglob("*.stage")), [])
            self.assertEqual(list(root.rglob("*.bak")), [])

    def test_recovery_after_framework_replace_before_state_replace(self):
        self._crash_and_recover("after_replace:模型论文框架.md")

    def test_recovery_after_state_replace_before_report_replace(self):
        self._crash_and_recover("after_replace:state/project_state.yaml")

    def test_v1_committed_cleanup_refuses_unrelated_backup_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root)
            unrelated = root / "input.txt"
            unrelated.write_bytes(b"user input")

            def stop(point):
                if point == "after_journal_committed":
                    raise RuntimeError("interrupted")

            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                TX.commit_project_state(
                    root, state, expected_generation=0,
                    writes_before_state=[("模型论文框架.md", "new framework\n")], failure_hook=stop,
                )
            journal_path = root / TX.JOURNAL_RELATIVE_PATH
            journal = yaml.safe_load(journal_path.read_text(encoding="utf-8"))
            self.assertEqual(journal["version"], 1)
            journal["entries"][0]["backup"] = "input.txt"
            journal_path.write_text(yaml.safe_dump(journal), encoding="utf-8")
            with self.assertRaisesRegex(TX.TransactionRecoveryError, "backup path is invalid"):
                TX.recover_project_transaction(root)
            self.assertEqual(unrelated.read_bytes(), b"user input")
            self.assertTrue(journal_path.is_file())

    def test_v1_recovery_keeps_unknown_bytes_at_valid_cleanup_names(self):
        cases = (
            ("after_journal_prepared", "backup"),
            ("after_replace:模型论文框架.md", "staged"),
            ("after_journal_committed", "backup"),
            ("after_journal_committed", "staged"),
        )
        for boundary, field in cases:
            with self.subTest(boundary=boundary, field=field), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                state = self.make_project(root)

                def stop(point):
                    if point == boundary:
                        raise RuntimeError("interrupted")

                with self.assertRaisesRegex(RuntimeError, "interrupted"):
                    TX.commit_project_state(
                        root, state, expected_generation=0,
                        writes_before_state=[("模型论文框架.md", "new framework\n")], failure_hook=stop,
                    )
                journal_path = root / TX.JOURNAL_RELATIVE_PATH
                journal_bytes = journal_path.read_bytes()
                journal = yaml.safe_load(journal_bytes)
                entry = journal["entries"][0]
                cleanup_file = root / entry[field]
                original = cleanup_file.read_bytes() if cleanup_file.exists() else None
                cleanup_file.write_bytes(b"third-party content")
                state_before = (root / TX.STATE_RELATIVE_PATH).read_bytes()
                with self.assertRaisesRegex(TX.TransactionRecoveryError, "unknown content"):
                    TX.recover_project_transaction(root)
                self.assertEqual(journal_path.read_bytes(), journal_bytes)
                self.assertEqual(cleanup_file.read_bytes(), b"third-party content")
                self.assertEqual((root / TX.STATE_RELATIVE_PATH).read_bytes(), state_before)

                # A matching leftover staging file or original backup is safe to clean.
                cleanup_file.write_bytes(
                    original if original is not None else (root / entry["path"]).read_bytes()
                )
                self.assertIn(TX.recover_project_transaction(root)["status"],
                              ("rolled_forward", "committed_cleanup"))
                self.assertFalse(journal_path.exists())
                self.assertFalse(cleanup_file.exists())

    def test_recovery_rejects_unknown_third_party_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root, generation=0)

            def crash(point: str):
                if point == "after_replace:模型论文框架.md":
                    raise RuntimeError("crash")

            with self.assertRaises(RuntimeError):
                TX.commit_project_state(
                    root,
                    state,
                    expected_generation=0,
                    writes_before_state=[("模型论文框架.md", "new framework\n")],
                    writes_after_state=[("sync_report.yaml", "status: new\n")],
                    failure_hook=crash,
                )
            live = self.read_state(root)
            live["project"]["state_generation"] = 7
            TX.atomic_write_text(
                root / "state/project_state.yaml",
                yaml.safe_dump(live, allow_unicode=True, sort_keys=False),
            )
            with self.assertRaisesRegex(TX.GenerationConflictError, "cannot recover transaction"):
                TX.recover_project_transaction(root)

    def test_generation_change_after_staging_aborts_without_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root, generation=0)

            def concurrent(point: str):
                if point == "after_stage":
                    live = self.read_state(root)
                    live["project"]["state_generation"] = 1
                    live["project"]["current_phase"] = "external_writer"
                    TX.atomic_write_text(
                        root / "state/project_state.yaml",
                        yaml.safe_dump(live, allow_unicode=True, sort_keys=False),
                    )

            with self.assertRaisesRegex(TX.GenerationConflictError, "before commit"):
                TX.commit_project_state(
                    root,
                    state,
                    expected_generation=0,
                    failure_hook=concurrent,
                )
            self.assertFalse((root / TX.JOURNAL_RELATIVE_PATH).exists())
            self.assertEqual(list(root.rglob("*.stage")), [])
            self.assertEqual(list(root.rglob("*.bak")), [])
            self.assertEqual(self.read_state(root)["project"]["current_phase"], "external_writer")

    def test_successful_commit_cleans_journal_and_backups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = self.make_project(root, generation=3)
            state["project"]["current_phase"] = "result_analysis"
            result = TX.commit_project_state(
                root,
                state,
                expected_generation=3,
                writes_before_state=[("模型论文框架.md", "new framework\n")],
                writes_after_state=[("sync_report.yaml", "status: passed\n")],
            )
            self.assertEqual(result["base_generation"], 3)
            self.assertEqual(result["target_generation"], 4)
            self.assertEqual(self.read_state(root)["project"]["state_generation"], 4)
            self.assertFalse((root / TX.JOURNAL_RELATIVE_PATH).exists())
            self.assertEqual(list(root.rglob("*.stage")), [])
            self.assertEqual(list(root.rglob("*.bak")), [])


if __name__ == "__main__":
    unittest.main()
