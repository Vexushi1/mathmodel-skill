"""Use the delivered stage, candidate CLI and portable input locator together."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import openpyxl
import yaml

from tests.test_current_receipt import run_preprocessing
from tests.current_receipt_fixture import replace_config
from submission_requirements import package_role_inputs
from validate_user_execution import discover
import project_transaction as tx
import validate_user_execution as receipts

CLI = Path(__file__).resolve().parents[1] / "scripts/validate_user_execution.py"


def check_candidate(root, candidate, *, write=True):
    command = [sys.executable, str(CLI), str(root), "--workbook", str(candidate), "--strict"]
    if write:
        command.append("--write")
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8")


class CurrentCandidateCLITests(unittest.TestCase):
    def test_interrupted_candidate_rejects_retired_config_before_recovery(self):
        official_relative = "数据预处理/数据预处理结果.xlsx"
        for interruption in ("after_journal_prepared", f"after_replace:{official_relative}"):
            with self.subTest(interruption=interruption), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                accepted = run_preprocessing(root)
                first = check_candidate(root, accepted)
                self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
                official = root / official_relative
                state_path = root / tx.STATE_RELATIVE_PATH
                old_workbook, old_state = official.read_bytes(), state_path.read_bytes()
                previous = yaml.safe_load(old_state)
                code = root / "数据预处理/数据预处理.py"
                source = code.read_bytes()
                subprocess.run([sys.executable, str(code), "--input", f"samples={root / '称重.csv'}"],
                               cwd=root, check=True, capture_output=True)
                candidate, = (p for p in (root / "_candidates").glob("*/*.xlsx") if p != accepted)
                self.assertNotEqual(candidate.read_bytes(), old_workbook)
                commit = tx.commit_project_state

                def interrupt(point):
                    if point == interruption:
                        raise RuntimeError("candidate commit interrupted")

                def interrupted_commit(*args, **kwargs):
                    return commit(*args, **kwargs, failure_hook=interrupt)

                with patch.object(tx, "commit_project_state", side_effect=interrupted_commit):
                    with self.assertRaisesRegex(RuntimeError, "candidate commit interrupted"):
                        receipts.promote_candidate(root, candidate, write=True)
                journal = root / tx.JOURNAL_RELATIVE_PATH
                self.assertTrue(journal.is_file())
                self.assertEqual(state_path.read_bytes(), old_state)
                expected_workbook = old_workbook if interruption == "after_journal_prepared" else candidate.read_bytes()
                self.assertEqual(official.read_bytes(), expected_workbook)

                def snapshot():
                    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                            for p in root.rglob("*")}

                self.assertIn(b"RUN_CONFIG =", source)
                for retired in ("FULL_FIDELITY_CONFIG", "FULL_RUN_CONFIG"):
                    with self.subTest(retired=retired):
                        code.write_bytes(source.replace(b"RUN_CONFIG =", retired.encode() + b" =", 1))
                        before = snapshot()
                        rejected = check_candidate(root, candidate)
                        self.assertNotEqual(rejected.returncode, 0)
                        self.assertIn(retired, rejected.stdout + rejected.stderr)
                        self.assertIn("RUN_CONFIG", rejected.stdout + rejected.stderr)
                        self.assertEqual(snapshot(), before)
                code.write_bytes(source)
                for marker, entry in (
                    ("robustness_workbook", {"robustness_workbook": None}),
                    ("问题一求解.py", {"code": "问题一求解.py"}),
                    ("结果数据表", {"result_analysis_workbook": str(root / "结果数据表/问题一/问题一结果深化分析.xlsx")}),
                ):
                    with self.subTest(retired_artifact=marker):
                        invalid = yaml.safe_load(old_state)
                        invalid["subproblems"]["Q1"] = entry
                        state_path.write_text(yaml.safe_dump(invalid, allow_unicode=True), encoding="utf-8")
                        before = snapshot()
                        rejected = check_candidate(root, candidate)
                        self.assertNotEqual(rejected.returncode, 0)
                        self.assertIn(marker, rejected.stdout + rejected.stderr)
                        self.assertEqual(snapshot(), before)
                state_path.write_bytes(old_state)
                config = receipts.STAGE_CODE.parse_stage_config(code)[1]
                config["expected_workbook"] = "结果数据表/问题一/数据预处理结果.xlsx"
                code.write_text(replace_config(source.decode("utf-8"), config), encoding="utf-8", newline="\n")
                self.assertNotEqual(code.read_bytes(), source)
                before = snapshot()
                rejected = check_candidate(root, candidate)
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn("expected_workbook", rejected.stdout + rejected.stderr)
                self.assertEqual(snapshot(), before)
                code.write_bytes(source)
                recovered = check_candidate(root, candidate)
                self.assertEqual(recovered.returncode, 0, recovered.stdout + recovered.stderr)
                self.assertFalse(journal.exists())
                state = yaml.safe_load(state_path.read_bytes())
                self.assertEqual(state["preprocessing"]["status"], "accepted")
                self.assertEqual(state["preprocessing"]["quality_status"], "passed")
                self.assertEqual(state["preprocessing"]["workbook"], official_relative)
                self.assertEqual(official.read_bytes(), candidate.read_bytes())
                self.assertEqual(state["preprocessing"]["workbook_sha256"], tx.sha256_file(official))
                self.assertEqual(tx.state_generation(state), tx.state_generation(previous) + 1)

    def test_official_recheck_after_equivalent_resave_preserves_the_run_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            accepted = run_preprocessing(root)
            self.assertEqual(check_candidate(root, accepted).returncode, 0)
            official, = discover(root)
            source = root / "称重.csv"
            original = source.read_bytes()
            official_bytes = official.read_bytes()
            state_file = root / tx.STATE_RELATIVE_PATH
            state_bytes = state_file.read_bytes()
            # A separate run read the first copy but has not yet been accepted.
            subprocess.run([sys.executable, str(root / "数据预处理/数据预处理.py"), "--input", f"samples={source}"],
                           cwd=root, check=True, capture_output=True)
            pending, = (p for p in (root / "_candidates").glob("*/*.xlsx") if p != accepted)
            source.write_bytes(original.replace(b"1250", b"1250.0"))
            recheck = check_candidate(root, official, write=False)
            self.assertEqual(recheck.returncode, 0, recheck.stdout + recheck.stderr)
            self.assertNotEqual(check_candidate(root, pending).returncode, 0)
            source.write_bytes(original.replace(b"1250", b"1251"))
            self.assertNotEqual(check_candidate(root, official, write=False).returncode, 0)
            self.assertEqual(official.read_bytes(), official_bytes)
            self.assertEqual(state_file.read_bytes(), state_bytes)

    def test_absolute_workbook_accepts_a_root_alias_and_checks_the_member_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            root = base / "项目"
            candidate = run_preprocessing(root)
            (base / "另一入口").mkdir()
            alias = base / "另一入口" / ".." / root.name
            supplied = alias / candidate.relative_to(root)
            result = check_candidate(root, supplied)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            official, = discover(root)
            state_file = root / tx.STATE_RELATIVE_PATH
            saved = state_file.read_bytes()
            result = check_candidate(root, alias / official.relative_to(root), write=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            ambiguous = supplied.parent / ".." / supplied.parent.name / supplied.name
            self.assertNotEqual(check_candidate(root, ambiguous).returncode, 0)
            self.assertEqual(state_file.read_bytes(), saved)
            self.assertEqual(official.read_bytes(), candidate.read_bytes())

    def test_publish_reject_and_repeat(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            candidate = run_preprocessing(root)
            state_path = root / tx.STATE_RELATIVE_PATH
            original = state_path.read_bytes()
            self.assertEqual(discover(root), [])
            dry = check_candidate(root, candidate, write=False)
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertEqual(state_path.read_bytes(), original)
            self.assertEqual(discover(root), [])
            for i in range(2):
                report = check_candidate(root, candidate)
                self.assertEqual(report.returncode, 0, report.stdout + report.stderr)
                saved = yaml.safe_load(state_path.read_bytes())
                official = root / saved["preprocessing"]["workbook"]
                self.assertEqual(discover(root), [official])
                self.assertEqual(candidate.read_bytes(), official.read_bytes())
                if i == 0:
                    committed = state_path.read_bytes()
                self.assertEqual(state_path.read_bytes(), committed)
            accepted = official.read_bytes()
            book = openpyxl.load_workbook(candidate)
            try:
                book["预处理质量门"]["B2"] = False
                book.save(candidate)
            finally:
                book.close()
            self.assertNotEqual(check_candidate(root, candidate).returncode, 0)
            self.assertEqual(official.read_bytes(), accepted)
            self.assertEqual(state_path.read_bytes(), committed)
            official.write_bytes(candidate.read_bytes())
            self.assertNotEqual(check_candidate(root, official).returncode, 0)
            self.assertEqual(state_path.read_bytes(), committed)

    def test_offline_replay_with_portable_locator(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            root = base / "项目甲"
            candidate = run_preprocessing(root)
            report = check_candidate(root, candidate)
            self.assertEqual(report.returncode, 0, report.stdout + report.stderr)
            state = yaml.safe_load((root / tx.STATE_RELATIVE_PATH).read_bytes())
            records, included, restricted = package_role_inputs(root, state)
            self.assertEqual(included, {"称重.csv"})
            self.assertFalse(restricted)
            dest = base / "另一个目录"
            path = base / "stages.zip"
            with zipfile.ZipFile(path, "w") as archive:
                for member in sorted([*included, *(p.relative_to(root).as_posix()
                                       for p in (root / "数据预处理").glob("*.py"))]):
                    archive.write(root / member, member)
                archive.writestr("submission_manifest.yaml", yaml.safe_dump({"input_roles": records}))
            with zipfile.ZipFile(path) as archive:
                archive.extractall(dest)
            manifest = yaml.safe_load((dest / "submission_manifest.yaml").read_bytes())
            source, = (item for item in manifest["input_roles"] if item["scope"] == "preprocessing")
            self.assertEqual(source["byte_sha256"], tx.sha256_file(dest / source["path"]))
            subprocess.run([sys.executable, str(dest / "数据预处理/数据预处理.py"),
                            "--input", source["role"] + "=" + source["path"]], cwd=dest, check=True, capture_output=True)
            replay, = (dest / "_candidates").glob("*/*.xlsx")
            book = openpyxl.load_workbook(replay, read_only=True)
            try:
                self.assertEqual(book["模型输入"]["C2"].value, 1.25)
            finally:
                book.close()
