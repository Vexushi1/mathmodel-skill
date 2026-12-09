from __future__ import annotations

import hashlib
import re
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl
import yaml
from tests import test_user_execution_contract as execution_fixtures

ROOT = Path(__file__).resolve().parents[1]
FALSE_FLAGS = (
    "allow_reduced_data", "allow_coarser_grid", "allow_shorter_horizon",
    "allow_fewer_repetitions", "allow_relaxed_tolerance", "allow_silent_solver_fallback",
)


def load_receipt():
    spec = importlib.util.spec_from_file_location(
        "validate_user_execution_v701", ROOT / "scripts" / "validate_user_execution.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class TestV701StageBoundaryClosure(unittest.TestCase):
    def test_unscoped_code_delivery_preserves_accepted_primary_and_delivers_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture = execution_fixtures.UserExecutionContractTests()
            primary = fixture.make_project(root)
            fixture.accept_primary(root, primary)
            fixture.activate_analysis(root)
            analysis = fixture.make_analysis_code(root)
            primary_hash = hashlib.sha256(primary.read_bytes()).hexdigest()
            state_path = root / "state/project_state.yaml"
            state = fixture.read_state(root)
            state["project"]["current_phase"] = "result_analysis"
            state["subproblems"]["Q1"]["result_analysis_code"] = analysis.relative_to(root).as_posix()
            fixture.write_state(root, state)

            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/validate_code_delivery.py"), str(root), "--write", "--strict"],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            entry = state["subproblems"]["Q1"]
            self.assertEqual(entry["primary_execution_status"], "accepted")
            self.assertEqual(entry["primary_code_sha256"], primary_hash)
            self.assertEqual(entry["analysis_execution_status"], "awaiting_user_execution")
            self.assertEqual(
                entry["analysis_code_sha256"], hashlib.sha256(analysis.read_bytes()).hexdigest()
            )

    def candidate(self, root):
        fixture = execution_fixtures.UserExecutionContractTests()
        code = fixture.make_project(root)
        issues, config = execution_fixtures.CODE.validate_script(root, code, "primary")
        self.assertEqual(issues, [])
        execution_fixtures.CODE.update_state(root, config, code)
        return fixture, fixture.make_primary_workbook(root, code), fixture.read_state(root)

    @staticmethod
    def change_receipt(path, key, value):
        book = openpyxl.load_workbook(path)
        for cells in book["运行配置"].iter_rows(min_row=2):
            if cells[0].value == key:
                cells[1].value = value
        book.save(path)
        book.close()

    def test_wrong_stage_in_standard_filename_is_rejected_before_state_write(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, workbook, state = self.candidate(root)
            self.change_receipt(workbook, "stage", "analysis")
            before = (root / "state/project_state.yaml").read_bytes()
            issues = fixture.accept_workbook(root, workbook)
            self.assertTrue(any("文件名对应primary阶段不一致" in item for item in issues), issues)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)

    def test_wrong_problem_name_is_rejected_before_state_write(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, workbook, state = self.candidate(root)
            self.change_receipt(workbook, "problem_name", "问题二")
            before = (root / "state/project_state.yaml").read_bytes()
            issues = fixture.accept_workbook(root, workbook)
            self.assertTrue(any("problem_name与工作簿目录/文件名不一致" in item for item in issues), issues)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
            self.assertNotIn("solution_workbook", state["subproblems"]["Q1"])

    def test_nonstandard_workbook_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            _, candidate, state = self.candidate(root)
            workbook = root / "misc/问题一求解结果.xlsx"
            workbook.parent.mkdir()
            workbook.write_bytes(candidate.read_bytes())
            issues = load_receipt().validate_one(root, workbook, state, True)
            self.assertTrue(any("工作簿必须位于" in item for item in issues), issues)

    def test_old_result_directory_is_rejected_without_state_or_file_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            _, candidate, state = self.candidate(root)
            workbook = root / "结果数据表/问题一/问题一求解结果.xlsx"
            workbook.parent.mkdir(parents=True)
            workbook.write_bytes(candidate.read_bytes())
            before = yaml.safe_dump(state, allow_unicode=True, sort_keys=False)
            files = {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}
            for write in (False, True):
                with self.subTest(write=write):
                    issues = load_receipt().validate_one(root, workbook, state, write)
                    self.assertTrue(any("退役" in item for item in issues), issues)
                    self.assertEqual(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), before)
                    self.assertEqual({p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                                      for p in root.rglob("*")}, files)

    def test_resolver_docstring_is_versionless_to_avoid_release_drift(self):
        text = (ROOT / "scripts/resolve_workflow.py").read_text(encoding="utf-8")
        self.assertIn("ordered HSK execution plan", text)
        self.assertIsNone(re.search(r"HSK v\d+\.\d+\.\d+ execution plan", text))


if __name__ == "__main__":
    unittest.main()
