"""Use the delivered stage, candidate CLI and portable input locator together."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import openpyxl
import yaml

from tests.test_current_receipt import run_preprocessing
from submission_requirements import package_role_inputs
from validate_user_execution import discover
import project_transaction as tx

CLI = Path(__file__).resolve().parents[1] / "scripts/validate_user_execution.py"


def check_candidate(root, candidate, *, write=True):
    command = [sys.executable, str(CLI), str(root), "--workbook", str(candidate), "--strict"]
    if write:
        command.append("--write")
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8")


class CurrentCandidateCLITests(unittest.TestCase):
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
