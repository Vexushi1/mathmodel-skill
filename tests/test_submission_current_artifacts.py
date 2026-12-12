from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import stage_code
import submission_requirements as REQUIREMENTS
from project_transaction import ProjectFormatError
from submission_requirements import current_analysis_artifacts
from tests.current_package_fixture import attach_package_paper
from tests.current_paper_fixture import scalar_approval, scalar_framework, scalar_identity
from tests.current_receipt_fixture import (
    deliver_stage, file_hash, promote_stage, replace_config, run_python_stage,
)
from tests.test_audit_package_completeness import (
    PACK, VALIDATOR, archive, compile_fixture, complete_project, save_state,
)
from tests.test_solver_backend_downstream_identity import source_project_fixture


def write_files(root, names):
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("historical fixture: " + name).encode("utf-8"))


def rerun_primary(root, state, config, source):
    """Execute the same scalar equation after changing its helper or input location."""
    root = Path(root).resolve()
    entry = state["subproblems"]["Q1"]
    code = root / entry["code"]
    model = next(row["path"] for row in state["data"]["sources"] if row["name"] == "model")
    identity = scalar_identity(input_source=model)
    entry.update(scalar_approval(identity))
    state["project"]["current_phase"] = "solve_validate"
    (root / "模型论文框架.md").write_text(scalar_framework(identity), encoding="utf-8", newline="\n")
    code.write_text(replace_config(source, config), encoding="utf-8", newline="\n")
    save_state(root, state)
    deliver_stage(root, code)
    candidate = run_python_stage(root, code, {"model": model})
    issues, official, state = promote_stage(root, candidate)
    if issues:
        raise AssertionError(issues)
    book = openpyxl.load_workbook(official, read_only=True, data_only=True)
    try:
        values = dict(book["核心指标"].iter_rows(min_row=2, values_only=True))
        assert values == {"解": 3, "绝对方程残差": 0}, values
    finally:
        book.close()
    state["subproblems"]["Q1"].update(
        result_analysis_status="not_required",
        result_analysis_requirement_reason="The unchanged exact scalar equation needs no additional analysis")
    save_state(root, state)
    shutil.rmtree(root / "final_latex")
    state = attach_package_paper(root, 1)
    compile_fixture(root, state)
    return state


def unchecked_archive(root, files, input_roles):
    """Build an explicit invalid-package fixture for the independent validator."""
    package = root / "submission/unchecked.zip"
    package.parent.mkdir(exist_ok=True)
    manifest = PACK.build_manifest(root, files, kind="reproducibility", metadata={"input_roles": input_roles})
    with zipfile.ZipFile(package, "w") as bundle:
        for path in files:
            bundle.write(path, path.relative_to(root).as_posix())
        bundle.writestr(VALIDATOR.MANIFEST_NAME, yaml.safe_dump(manifest, allow_unicode=True))
    return package


class SubmissionCurrentArtifactsTests(unittest.TestCase):
    def test_package_requires_current_plot_mapping_even_when_retired_matlab_path_exists(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, questions=1)
            required, issues = REQUIREMENTS.reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            self.assertIn(state["subproblems"]["Q1"]["matlab_script"], required)
            output = yaml.safe_load(REQUIREMENTS.OUTPUT_CONTRACT.read_text(encoding="utf-8"))
            broken = deepcopy(output)
            broken["per_question"].pop("plot_scripts")
            broken["per_question"]["matlab_script"] = "q{阿拉伯序号}_plot.m"
            authority = root / "output_contract.yaml"
            authority.write_text(yaml.safe_dump(broken, allow_unicode=True), encoding="utf-8")
            with patch.object(REQUIREMENTS, "OUTPUT_CONTRACT", authority):
                _, issues = REQUIREMENTS.reproducibility_requirements(root, state)
            self.assertTrue(any("per_question.plot_scripts" in issue for issue in issues), issues)

    def test_not_required_excludes_exact_residuals_without_misclassifying_other_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, questions=1)
            residuals = {
                "问题一求解/问题一结果深化分析.py", "问题一求解/q1_analysis.m",
                "问题一求解/问题一结果深化分析.xlsx", "问题一结果深化分析.py",
                "结果数据表/问题一/问题一敏感性与鲁棒性结果.xlsx",
                "结果数据表/问题一/问题一结果深化分析.xlsx",
                "结果数据表/问题一/问题一求解结果.xlsx",
                "结果数据表/问题一/q1_plot.m", "问题一求解.py",
            }
            ordinary = {
                "附件/嵌套/问题一结果深化分析.xlsx", "附件/q1_analysis.m",
                "问题一求解/分析说明.txt", "参数分析.txt",
            }
            write_files(root, residuals | ordinary)
            excluded, issues = current_analysis_artifacts(root, state, required_files=[])
            self.assertEqual(issues, [])
            self.assertTrue(residuals <= excluded)
            self.assertFalse(ordinary & excluded)
            compile_fixture(root, state)
            package = archive(root)
            with zipfile.ZipFile(package) as bundle:
                names = set(bundle.namelist())
            self.assertFalse(residuals & names)
            self.assertIn("附件/附件1.xlsx", names)
            self.assertFalse(ordinary & names)
            self.assertTrue({"final_latex/main.log", "final_latex/main.fls"} <= names)
            self.assertTrue(all((root / name).is_file() for name in residuals | ordinary))
            report = VALIDATOR.validate_package(root, package)
            self.assertEqual(report["status"], "passed", report)

    def test_manual_zip_cannot_reintroduce_unselected_analysis_with_valid_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            complete_project(root, questions=1)
            residual = "问题一求解/问题一结果深化分析.xlsx"
            write_files(root, [residual])
            output = root / "submission/fixture.zip"
            selected = PACK.reproducibility_files(root, output)
            package = archive(root, files=[*selected, root / residual])
            report = VALIDATOR.validate_package(root, package)
            self.assertEqual(report["status"], "failed", report)
            self.assertTrue(any(residual in issue for issue in report["issues"]), report)

    def test_analysis_selection_is_per_question_and_current_backend(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, analysis="passed")
            inactive = state["subproblems"]["Q2"]
            inactive["result_analysis_status"] = "not_required"
            inactive["result_analysis_requirement_reason"] = "No current alternative-world claim"
            for field in ("result_analysis_code", "result_analysis_workbook", "analysis_code_sha256",
                          "analysis_execution_status"):
                inactive.pop(field, None)
            inactive["solver_execution"].pop("analysis")
            for field in ("artifact_hashes", "validated_artifact_hashes"):
                inactive[field].pop("analysis_code", None)
                inactive[field].pop("result_analysis_workbook", None)
            save_state(root, state)
            write_files(root, ["问题一求解/q1_analysis.m"])
            compile_fixture(root, state)
            package = archive(root)
            with zipfile.ZipFile(package) as bundle:
                names = set(bundle.namelist())
            active_paths = {state["subproblems"]["Q1"][field] for field in (
                "result_analysis_code", "result_analysis_workbook",
            )}
            self.assertTrue(active_paths <= names)
            self.assertNotIn("问题一求解/q1_analysis.m", names)
            self.assertFalse(any(name.startswith("问题二求解/") and "结果深化分析" in name for name in names))
            report = VALIDATOR.validate_package(root, package)
            self.assertEqual(report["status"], "passed", report)
            for missing in active_paths:
                with self.subTest(missing=missing):
                    self.assertEqual(VALIDATOR.validate_package(root, archive(root, omit=[missing]))["status"], "failed")

    def test_matlab_primary_source_is_distinct_from_inactive_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = source_project_fixture(root, ("matlab",))
            entry = state["subproblems"]["Q1"]
            entry.update(result_analysis_status="not_required",
                         result_analysis_requirement_reason="Source-only selection fixture")
            save_state(root, state)
            _, config = stage_code.parse_stage_config(root / entry["code"])
            required = {entry["code"], *(row["path"] for row in config["code_dependencies"])}
            residuals = {"问题一求解/q1_analysis.m", "问题一求解/问题一结果深化分析.py",
                         "问题一求解/问题一结果深化分析.xlsx"}
            write_files(root, residuals)
            excluded, issues = current_analysis_artifacts(root, state, required_files=required)
            self.assertEqual(issues, [])
            names = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()} - excluded
            self.assertIn("问题一求解/q1_solver.m", names)
            self.assertFalse(residuals & names)
            self.assertNotEqual(entry.get("primary_execution_status"), "accepted")
            with self.assertRaises(SystemExit):
                PACK.reproducibility_files(root, root / "submission/fixture.zip")

    def test_contract_named_file_required_as_current_helper_or_input_is_kept(self):
        for role in ("helper", "input", "retired_name_input"):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = complete_project(root, questions=1)
                entry = state["subproblems"]["Q1"]
                code = root / entry["code"]
                _, config = stage_code.parse_stage_config(code)
                source = code.read_text(encoding="utf-8")
                if role == "helper":
                    relative = "问题一求解/问题一结果深化分析.py"
                    helper = root / relative
                    helper.write_text("FACTOR = 1\n", encoding="utf-8", newline="\n")
                    config["code_dependencies"].append({"path": relative, "sha256": file_hash(helper)})
                    source = source.replace("from stage_run import StageRun",
                                            "from stage_run import StageRun\nfrom 问题一结果深化分析 import FACTOR")
                    source = source.replace("solution = rhs / coefficient", "solution = rhs / coefficient * FACTOR")
                    self.assertIn("* FACTOR", source)
                else:
                    relative = ("结果数据表/问题一/问题一敏感性与鲁棒性结果.xlsx"
                                if role == "retired_name_input" else "问题一求解/问题一结果深化分析.xlsx")
                    target = root / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    model = next(row for row in state["data"]["sources"] if row["name"] == "model")
                    shutil.copyfile(root / model["path"], target)
                    model["path"] = relative
                state = rerun_primary(root, state, config, source)
                package = archive(root)
                with zipfile.ZipFile(package) as bundle:
                    self.assertIn(relative, bundle.namelist())
                report = VALIDATOR.validate_package(root, package)
                self.assertEqual(report["status"], "passed", report)

    def test_pending_and_invalid_not_required_are_not_qualified_by_collection(self):
        for disposition in ("pending", "reasonless", "registered"):
            with self.subTest(disposition=disposition), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = complete_project(root, questions=1)
                selected = PACK.reproducibility_files(root, root / "submission/fixture.zip")
                input_roles = PACK.package_role_inputs(root, state)[0]
                entry = state["subproblems"]["Q1"]
                if disposition == "pending":
                    entry["result_analysis_status"] = "pending"
                elif disposition == "reasonless":
                    entry.pop("result_analysis_requirement_reason")
                else:
                    entry["result_analysis_workbook"] = "问题一求解/问题一结果深化分析.xlsx"
                    write_files(root, [entry["result_analysis_workbook"]])
                save_state(root, state)
                with self.assertRaises(SystemExit):
                    PACK.reproducibility_files(root, root / "submission/fixture.zip")
                report = VALIDATOR.validate_package(root, unchecked_archive(root, selected, input_roles))
                self.assertEqual(report["status"], "failed", report)

    def test_unrelated_artifact_registration_does_not_exempt_inactive_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, questions=1)
            selected = PACK.reproducibility_files(root, root / "submission/fixture.zip")
            input_roles = PACK.package_role_inputs(root, state)[0]
            residual = "问题一求解/问题一结果深化分析.xlsx"
            write_files(root, [residual])
            state["artifacts"]["approved_figures"] = [residual]
            save_state(root, state)
            excluded, issues = current_analysis_artifacts(root, state, required_files=[residual])
            self.assertEqual(issues, [])
            self.assertIn(residual, excluded)
            with self.assertRaises(SystemExit):
                PACK.reproducibility_files(root, root / "submission/fixture.zip")
            report = VALIDATOR.validate_package(root, unchecked_archive(root, [*selected, root / residual], input_roles))
            self.assertEqual(report["status"], "failed", report)
            self.assertTrue(any(residual in issue for issue in report["issues"]), report)

    def test_legacy_backup_without_root_backend_does_not_acquire_modern_qualification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, questions=1)
            selected = PACK.reproducibility_files(root, root / "submission/fixture.zip")
            input_roles = PACK.package_role_inputs(root, state)[0]
            state.pop("execution")
            save_state(root, state)
            residual = "问题一求解/问题一结果深化分析.xlsx"
            write_files(root, [residual])
            with self.assertRaises(SystemExit):
                PACK.reproducibility_files(root, root / "submission/fixture.zip")
            package = unchecked_archive(root, [*selected, root / residual], input_roles)
            with zipfile.ZipFile(package) as bundle:
                self.assertIn(residual, bundle.namelist())
            self.assertEqual(VALIDATOR.validate_package(root, package)["status"], "failed")

    def test_invalid_root_backend_and_unsafe_registered_analysis_paths_are_refused(self):
        for case in ("invalid_backend", "missing_reason", "escape", "parent_alias"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = complete_project(root, questions=1)
                if case == "invalid_backend":
                    state["execution"]["solver_backend"] = "auto"
                elif case == "missing_reason":
                    state["execution"].pop("solver_backend_selection_reason")
                else:
                    state["subproblems"]["Q1"]["result_analysis_workbook"] = (
                        "../outside.xlsx" if case == "escape" else "附件/../问题一求解/问题一结果深化分析.xlsx"
                    )
                save_state(root, state)
                with self.assertRaises(SystemExit):
                    PACK.reproducibility_files(root, root / "submission/fixture.zip")

    def test_current_selection_reports_case_alias(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, questions=1)
            write_files(root, ["问题一求解/Q1_ANALYSIS.m"])
            _, issues = current_analysis_artifacts(root, state, required_files=[])
            self.assertTrue(issues)

    def test_non_mapping_state_has_controlled_collection_diagnostic(self):
        for content in ("[]", "2", "unexpected", "[broken"):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                complete_project(root, questions=1)
                (root / "state/project_state.yaml").write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(ProjectFormatError, "project_state.yaml: .*格式"):
                    PACK.reproducibility_files(root, root / "submission/fixture.zip")
                self.assertFalse((root / "submission").exists())

    def test_current_selection_reports_symlink_alias(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = complete_project(root, questions=1)
            target = root / "附件/附件1.xlsx"
            link = root / "问题一求解/问题一结果深化分析.xlsx"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Host does not permit synthetic symlink creation")
            _, issues = current_analysis_artifacts(root, state, required_files=[])
            self.assertTrue(issues)


if __name__ == "__main__":
    unittest.main()
