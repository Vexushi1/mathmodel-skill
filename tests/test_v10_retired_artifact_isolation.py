"""Retired numerical files remain visible without regaining current qualification."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sync_project
from submission_requirements import reproducibility_requirements
from validate_model_paper_framework import _implementation_anchor_issues
from tests.test_model_code_conformance import bytes_in
from tests.test_sync_project import framework_text, write_solution, write_state
from tests.test_solver_backend_downstream_identity import package_fixture, project_fixture


def _save(root: Path, state: dict) -> None:
    (root / "state/project_state.yaml").write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8",
    )


def _fixture(root: Path, *, delivered: bool = False) -> dict:
    root = Path(root).resolve()
    if delivered:
        state = project_fixture(root)
        package_fixture(root, state)
        state["subproblems"]["Q1"]["matlab_script"] = "问题一求解/q1_plot.m"
    else:
        write_state(root, phase="model_design")
        (root / "模型论文框架.md").write_text(framework_text(), encoding="utf-8")
        (root / "input.json").write_text("{}", encoding="utf-8")
        state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
        state["execution"] = {
            "solver_backend": "python", "solver_backend_selection_reason": "Whole-project numerical capability review",
        }
        state["preprocessing"] = {"decision": "not_needed"}
        state["data"] = {"sources": [{"name": "model", "path": "input.json", "role": "raw"}]}
    folder = root / "问题一求解"
    folder.mkdir(exist_ok=True)
    (folder / "q1_solver.m").write_text("function q1_solver()\nend\n", encoding="utf-8")
    (folder / "问题一结果深化分析.py").write_text("# retired analysis\n", encoding="utf-8")
    (folder / "q1_analysis.m").write_text("function q1_analysis()\nend\n", encoding="utf-8")
    if not delivered:
        (folder / "q1_plot.m").write_text("% unregistered figure program\n", encoding="utf-8")
    if not delivered:
        write_solution(folder / "问题一求解结果.xlsx")
        (folder / "问题一求解.py").write_text("# retired Python source\n", encoding="utf-8")
    write_solution(folder / "问题一结果深化分析.xlsx")
    _save(root, state)
    return state


class RetiredArtifactIsolationTests(unittest.TestCase):
    def test_two_syncs_observe_unregistered_files_without_rebinding_them(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            _fixture(root)
            orphan = root / "问题二求解"
            orphan.mkdir()
            (orphan / "q2_solver.m").write_text("function q2_solver()\nend\n", encoding="utf-8")
            for _ in range(2):
                report = sync_project.synchronize(root, write=True)
                q1 = report["questions"]["Q1"]
                self.assertIsNone(q1["primary_code"])
                self.assertIsNone(q1["solution_workbook"])
                self.assertIn("问题一求解/问题一求解结果.xlsx", q1["historical_workbooks"])
                self.assertIn("问题一求解/q1_solver.m", q1["solver_execution_observed"]["primary"]["historical_entrypoints"])
                saved = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
                self.assertNotIn("Q2", saved["subproblems"])
                entry = saved["subproblems"]["Q1"]
                for field in ("code", "solution_workbook", "result_analysis_code", "result_analysis_workbook"):
                    self.assertNotIn(field, entry)
                self.assertFalse({"primary_code", "solution_workbook", "analysis_code", "result_analysis_workbook"}
                                 & set(entry["artifact_hashes"]))

    def test_package_requires_registered_current_source_and_excludes_retired_analysis(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state = _fixture(root, delivered=True)
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            self.assertIn("问题一求解/问题一求解.py", required)
            self.assertIn("问题一求解/q1_plot.m", required)  # Formal MATLAB figures are independent.
            self.assertNotIn("问题一求解/q1_solver.m", required)
            self.assertNotIn("问题一求解/q1_analysis.m", required)
            self.assertNotIn("问题一求解/问题一结果深化分析.py", required)
            self.assertNotIn("问题一求解/问题一结果深化分析.xlsx", required)
            entry = state["subproblems"]["Q1"]
            self.assertEqual(_implementation_anchor_issues(
                entry["code"] + "#main", entry, root, project_backend="python",
            ), [])
            self.assertTrue(_implementation_anchor_issues(
                "问题一求解/q1_solver.m", entry, root, project_backend="python",
            ))

            entry.pop("code")
            _, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("code缺少当前状态登记" in issue for issue in issues), issues)

    def test_not_required_rejects_residual_current_analysis_binding(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state = _fixture(root, delivered=True)
            entry = state["subproblems"]["Q1"]
            entry["solver_execution"]["analysis"] = {"bundle_sha256": "a" * 64}
            _, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("not_required阶段仍登记" in issue for issue in issues), issues)

    def test_legacy_policy_conflict_does_not_write_or_promote_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state = _fixture(root, delivered=True)
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            retired = {
                "问题一求解/q1_solver.m", "问题一求解/q1_analysis.m",
                "问题一求解/问题一结果深化分析.py", "问题一求解/问题一结果深化分析.xlsx",
            }
            self.assertTrue(retired.isdisjoint(required), required)
            state["subproblems"]["Q1"]["solver_execution"] = {
                "primary": {"backend": "matlab", "selection_reason": "retired v9 choice"},
            }
            _save(root, state)
            before = (root / "state/project_state.yaml").read_bytes()
            before_files = bytes_in(root)
            report = sync_project.synchronize(root, write=True)
            self.assertEqual(report["status"], "failed")
            self.assertFalse(report["write_performed"])
            self.assertTrue(any("项目数值后端" in issue for issue in report["issues"]), report)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
            self.assertFalse((root / "sync_report.yaml").exists())
            required, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("项目数值后端" in issue for issue in issues), issues)
            self.assertTrue(retired.isdisjoint(required), required)
            self.assertEqual(bytes_in(root), before_files)

    def test_registered_workbook_needs_standard_path_and_validated_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state = _fixture(root, delivered=True)
            entry = state["subproblems"]["Q1"]
            workbook = root / entry["solution_workbook"]
            retired = workbook.with_name("old_result.xlsx")
            retired.write_bytes(workbook.read_bytes())
            entry["solution_workbook"] = retired.relative_to(root).as_posix()
            _, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("不是当前标准工作簿" in issue for issue in issues), issues)

            entry["solution_workbook"] = workbook.relative_to(root).as_posix()
            workbook.write_bytes(workbook.read_bytes() + b"changed")
            _, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("已验收SHA-256绑定不一致" in issue for issue in issues), issues)


if __name__ == "__main__":
    unittest.main()
