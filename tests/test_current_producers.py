"""Exercise producer first-write boundaries through actual offline stage execution."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import openpyxl

from tests.current_producer_fixture import changed_state_text, context_cases, extra_cases, full_machine_state, prepare_case
from tests.current_receipt_fixture import instantiate_stage, replace_config, run_python_stage
from tests.current_receipt_smoke import prepare_project

ROOT = Path(__file__).resolve().parents[1]


def snapshot(root):
    result = {}
    for path in root.rglob("*"):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[relative] = ("link", os.readlink(path))
        elif path.is_dir():
            result[relative] = ("directory",)
        else:
            result[relative] = ("file", path.read_bytes())
    return result


def execute(code, model):
    env = dict(os.environ)
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    return subprocess.run([sys.executable, str(code), "--input", f"model={model}"],
                          capture_output=True, text=True, env=env)


class CurrentProducerTests(unittest.TestCase):
    def test_shared_state_forms_and_no_state_boundaries_before_reader_or_cache_write(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp).resolve()
            for case in [*context_cases(), *extra_cases(),
                         {"name": "full_machine_state", "allowed": True, "state_text": full_machine_state()}]:
                with self.subTest(case=case["name"]):
                    root = parent / case["name"]
                    if case.get("same_named_root"):
                        root /= "问题一求解"
                    code, model = prepare_case(root, "python", case)
                    before = snapshot(parent)
                    process = execute(code, model)
                    if case["allowed"]:
                        self.assertEqual(process.returncode, 0, process.stderr)
                        candidate, = (root / "_candidates").glob("*/问题一求解结果.xlsx")
                        book = openpyxl.load_workbook(candidate, data_only=True)
                        try:
                            self.assertEqual(dict(book["核心指标"].values)["解"], 3)
                        finally:
                            book.close()
                        self.assertFalse((root / "问题一求解/问题一求解结果.xlsx").exists())
                    else:
                        self.assertNotEqual(process.returncode, 0)
                        self.assertIn("ValueError", process.stderr)
                        self.assertNotIn("FileNotFoundError", process.stderr)
                        after = snapshot(parent)
                        if case.get("after_start"):
                            key = (root / "state/project_state.yaml").relative_to(parent).as_posix()
                            before[key] = ("file", changed_state_text(case).encode("utf-8"))
                        self.assertEqual(after, before)
                        self.assertFalse((root / "_candidates").exists())
                    self.assertFalse(list(root.rglob("__pycache__")))

    def test_real_machine_state_and_raw_same_named_attachment_remain_supported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            prepare_project(root, "python")
            code, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.py", "问题一求解/问题一求解.py")
            candidate = run_python_stage(root, code, {"model": root / "model.json"})
            self.assertTrue(candidate.is_file())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            raw = root / "结果数据表/问题一/问题一求解结果.xlsx"
            raw.parent.mkdir(parents=True)
            book = openpyxl.Workbook()
            book.active.title = "模型输入"
            book.active.append(["coefficient", "right_hand_side"])
            book.active["C1"].number_format = "0.00"
            book.active.append([2, 6])
            book.save(raw)
            book.close()
            role = {"role": "model", "kind": "raw", "format": "xlsx", "sheet": "模型输入", "fields": [
                {"name": "coefficient", "type": "number", "unit": "1"},
                {"name": "right_hand_side", "type": "number", "unit": "1"}]}
            code, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.py", "问题一求解/问题一求解.py",
                                            updates={"input_roles": [role]})
            original = raw.read_bytes()
            first = run_python_stage(root, code, {"model": raw})
            first_bytes = first.read_bytes()
            second = run_python_stage(root, code, {"model": raw})
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_bytes(), first_bytes)
            self.assertEqual(raw.read_bytes(), original)
            self.assertFalse((root / "state").exists())

    def test_bad_state_and_journal_links_are_not_independent_packages(self):
        for target in ("state/project_state.yaml", "state/.project_transaction.yaml"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                code, model = prepare_case(root, "python", {"name": "link", "allowed": True})
                path = root / target
                path.parent.mkdir()
                try:
                    path.symlink_to(root / "absent-target")
                except OSError as exc:
                    self.skipTest(f"Host cannot create symlinks: {exc}")
                before = snapshot(root)
                process = execute(code, model)
                self.assertNotEqual(process.returncode, 0)
                self.assertEqual(snapshot(root), before)

    def test_publish_guard_runs_before_custom_serializer(self):
        for case in [case for case in extra_cases() if case.get("after_start")]:
            with self.subTest(case=case["name"]), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                code, model = prepare_case(root, "python", case)
                source = code.read_text(encoding="utf-8")
                source = source.replace("    return run.write(tables)",
                    "    def serializer(tables):\n        (run.root / 'serializer-called').write_text('called')\n        return b'bytes'\n"
                    "    return run.write(tables, serializer=serializer)")
                code.write_text(source, encoding="utf-8")
                process = execute(code, model)
                self.assertNotEqual(process.returncode, 0)
                self.assertFalse((root / "serializer-called").exists())
                self.assertFalse((root / "_candidates").exists())

    def test_serializer_cannot_publish_after_retiring_the_current_state(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            case = {"name": "serializer_state_change", "allowed": True,
                    "state_text": "project:\n  evidence_format: 2.0.0\n"}
            code, model = prepare_case(root, "python", case)
            changed = (case["state_text"] + "subproblems: {Q1: {semantic_hash: null}}\n").encode("utf-8")
            source = code.read_text(encoding="utf-8").replace(
                "    return run.write(tables)",
                "    def serializer(tables):\n"
                f"        (run.root / 'state/project_state.yaml').write_bytes(bytes.fromhex({changed.hex()!r}))\n"
                "        return b'bytes'\n"
                "    return run.write(tables, serializer=serializer)")
            code.write_text(source, encoding="utf-8")
            before = snapshot(root)
            process = execute(code, model)
            self.assertNotEqual(process.returncode, 0)
            self.assertIn("ValueError", process.stderr)
            before["state/project_state.yaml"] = ("file", changed)
            self.assertEqual(snapshot(root), before)
            self.assertFalse((root / "_candidates").exists())

    def test_current_configuration_rejects_retired_declarations(self):
        retired = {"ordinary_experiment_protocol_version": "1.0.0", "analysis_comparison_protocol_version": "1.0.0",
                   "primary_quality_protocol_version": "1.1.0", "data_paths": ["model.json"],
                   "auxiliary_data_paths": [], "data_identity_mode": "combined", "data_sha256": "a" * 64,
                   "auxiliary_data_sha256": "b" * 64}
        for key, value in retired.items():
            with self.subTest(field=key), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                code, model = prepare_case(root, "python", {"name": "retired", "allowed": True})
                import stage_code
                config = stage_code.parse_stage_config(code)[1]
                config[key] = value
                code.write_text(replace_config(code.read_text(encoding="utf-8"), config), encoding="utf-8")
                before = snapshot(root)
                process = execute(code, model)
                self.assertNotEqual(process.returncode, 0)
                self.assertIn("current Python stage configuration", process.stderr)
                self.assertEqual(snapshot(root), before)


if __name__ == "__main__":
    unittest.main()
