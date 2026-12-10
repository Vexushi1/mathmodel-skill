from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import warnings
from unittest.mock import patch
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import plot_backend
from tests.current_package_fixture import compile_fixture, complete_project
from project_transaction import JOURNAL_RELATIVE_PATH, LOCK_RELATIVE_PATH, _project_lock
from submission_requirements import bound_compile_files


def load_script(name):
    spec = importlib.util.spec_from_file_location("audit_" + name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


PACK = load_script("hsk_pack_submission")
VALIDATOR = load_script("validate_submission_package")


def save_state(root, state):
    (root / "state").mkdir(exist_ok=True)
    (root / "state/project_state.yaml").write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")


def archive(root, *, omit=(), files=None, kind="reproducibility", metadata=None):
    package = root / "submission/fixture.zip"
    package.parent.mkdir(exist_ok=True)
    files = files if files is not None else PACK.reproducibility_files(root, package)
    files = [path for path in files if path.resolve().relative_to(root.resolve()).as_posix() not in omit]
    metadata = dict(metadata or {})
    if kind == "reproducibility":
        state = yaml.safe_load((root / "state/project_state.yaml").read_bytes())
        metadata["input_roles"] = PACK.package_role_inputs(root, state)[0]
    manifest = PACK.build_manifest(root, files, kind=kind, metadata=metadata)
    with zipfile.ZipFile(package, "w") as bundle:
        for path in files:
            bundle.write(path, path.resolve().relative_to(root.resolve()).as_posix())
        bundle.writestr(VALIDATOR.MANIFEST_NAME, yaml.safe_dump(manifest, allow_unicode=True))
    return package


def profile(root, patterns):
    path = root / "fixture-profiles.yaml"
    path.write_text(yaml.safe_dump({"profiles": {"DEMO": {"edition_rules": {
        "verification_status": "verified", "verified_at": "2026-09-20", "source": "synthetic fixture",
        "submission_files": patterns,
    }}}}), encoding="utf-8")
    return path


class PackageCompletenessTests(unittest.TestCase):
    def test_persistent_transaction_lock_is_not_packaged_or_deleted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            complete_project(root, raw_auxiliary="附件/" + Path(LOCK_RELATIVE_PATH).name)
            with _project_lock(root):
                pass
            lock = root / LOCK_RELATIVE_PATH
            original = lock.read_bytes()
            ordinary = root / '附件' / lock.name
            self.assertTrue(ordinary.is_file())
            package = archive(root)
            with zipfile.ZipFile(package) as bundle:
                manifest = yaml.safe_load(bundle.read(VALIDATOR.MANIFEST_NAME))
                self.assertNotIn(LOCK_RELATIVE_PATH, bundle.namelist())
                self.assertNotIn(LOCK_RELATIVE_PATH, {row['path'] for row in manifest['files']})
                self.assertIn(ordinary.relative_to(root).as_posix(), bundle.namelist())
            report = VALIDATOR.validate_package(root, package)
            self.assertEqual(report['status'], 'passed', report['issues'])
            self.assertEqual(lock.read_bytes(), original)
            # A pending journal is not silently omitted or made deliverable.
            files = PACK.reproducibility_files(root, package)
            (root / JOURNAL_RELATIVE_PATH).write_text('status: prepared\n', encoding='utf-8')
            previous_package = package.read_bytes()
            with patch.object(sys, "argv", ["hsk_pack_submission.py", str(root), "--mode", "reproducibility",
                                           "--output", "submission/fixture.zip"]):
                with self.assertRaisesRegex(ValueError, "recovery|required|transaction"):
                    PACK.main()
            self.assertEqual(package.read_bytes(), previous_package)
            pending = archive(root, files=[*files, root / JOURNAL_RELATIVE_PATH])
            with zipfile.ZipFile(pending) as bundle:
                self.assertIn(JOURNAL_RELATIVE_PATH, bundle.namelist())
            self.assertEqual(VALIDATOR.validate_package(root, pending)['status'], 'failed')

    def test_two_question_required_analysis_package_rejects_omitted_question_and_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = complete_project(root, analysis="passed")
            good = archive(root)
            self.assertEqual(VALIDATOR.validate_package(root, good)["status"], "passed")
            omitted = [value for key, entry in state["subproblems"].items() for field, value in entry.items()
                       if field in {"code", "solution_workbook", "matlab_script", "result_analysis_code", "result_analysis_workbook"}
                       and (key == "Q2" or field.startswith("result_analysis"))]
            report = VALIDATOR.validate_package(root, archive(root, omit=omitted))
            self.assertEqual(report["status"], "failed")
            for name in omitted:
                self.assertTrue(any(name in issue for issue in report["issues"]), report)

    def test_each_question_and_preprocessing_required_file_is_checked_independently(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = complete_project(root, analysis="passed", preprocessing=True)
            required = [state["subproblems"]["Q2"][field] for field in (
                "code", "solution_workbook", "matlab_script", "result_analysis_code", "result_analysis_workbook",
            )]
            required += ["数据预处理/" + name for name in ("数据预处理.py", "数据预处理结果.xlsx", "data_process.m")]
            for name in required:
                with self.subTest(name=name):
                    report = VALIDATOR.validate_package(root, archive(root, omit=[name]))
                    self.assertEqual(report["status"], "failed")
                    self.assertTrue(any(name in issue for issue in report["issues"]), report)

    def test_not_required_does_not_demand_analysis_and_nested_attachment_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            complete_project(root)
            package = archive(root)
            report = VALIDATOR.validate_package(root, package)
            self.assertEqual(report["status"], "passed", report)
            with zipfile.ZipFile(package) as bundle:
                self.assertIn("附件/附件1.xlsx", bundle.namelist())
                self.assertFalse(any("结果深化分析" in name for name in bundle.namelist()))

    def test_undecided_or_reasonless_analysis_and_missing_question_state_cannot_claim_complete(self):
        for disposition in ("pending", "reasonless", "missing_questions", "missing_preprocessing"):
            with self.subTest(disposition=disposition), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                state = complete_project(root)
                package = archive(root)
                if disposition == "missing_questions":
                    state.pop("subproblems")
                elif disposition == "missing_preprocessing":
                    state.pop("preprocessing")
                elif disposition == "reasonless":
                    state["subproblems"]["Q1"].pop("result_analysis_requirement_reason")
                else:
                    state["subproblems"]["Q1"]["result_analysis_status"] = "pending"
                save_state(root, state)
                with self.assertRaises(SystemExit):
                    PACK.reproducibility_files(root, package)
                report = VALIDATOR.validate_package(root, package)
                self.assertEqual(report["status"], "failed")
                diagnostic = {"pending": "Analysis Necessity Gate", "reasonless": "not_required缺少",
                              "missing_questions": "缺少当前subproblems", "missing_preprocessing": "preprocessing.decision"}[disposition]
                self.assertTrue(any(diagnostic in issue for issue in report["issues"]), report)

    def test_explicit_current_paths_are_required_not_same_suffix_substitutes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = complete_project(root)
            current = state["subproblems"]["Q2"]["solution_workbook"]
            substitute = "已登记材料/精确主结果.xlsx"
            target = root / substitute
            target.parent.mkdir()
            target.write_bytes((root / current).read_bytes())
            result = VALIDATOR.validate_package(root, archive(root))
            self.assertEqual(result["status"], "passed", result)
            report = VALIDATOR.validate_package(root, archive(root, omit=[current]))
            self.assertTrue(any(current in issue for issue in report["issues"]), report)
            state["subproblems"]["Q2"]["solution_workbook"] = substitute
            save_state(root, state)
            with self.assertRaises(SystemExit):
                PACK.reproducibility_files(root, root / "submission/fixture.zip")
            report = VALIDATOR.validate_package(root, root / "submission/fixture.zip")
            self.assertTrue(any("不是当前标准工作簿" in issue for issue in report["issues"]), report)

    def test_official_missing_exact_file_is_rejected_by_generator_and_independent_validator(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            complete_project(root)
            patterns = ["final_latex/main.pdf", "required-disclosure.txt"]
            profiles = profile(root, patterns)
            metadata = {"competition_profile": "DEMO", "rule_verification_status": "verified",
                        "rule_verified_at": "2026-09-20", "rule_source": "synthetic fixture",
                        "submission_files_allowlist": patterns}
            with patch.object(PACK, "COMPETITION_PROFILES", profiles), patch.object(VALIDATOR, "COMPETITION_PROFILES", profiles):
                with self.assertRaisesRegex(SystemExit, "required-disclosure"):
                    PACK.official_files(root, "DEMO")
                package = archive(root, files=[root / "final_latex/main.pdf"], kind="official", metadata=metadata)
                report = VALIDATOR.validate_package(root, package)
                self.assertEqual(report["status"], "failed")
                self.assertTrue(any("required-disclosure" in issue for issue in report["issues"]), report)
                (root / "required-disclosure.txt").write_text("synthetic required disclosure")
                files, metadata = PACK.official_files(root, "DEMO")
                self.assertEqual(VALIDATOR.validate_package(root, archive(root, files=files, kind="official", metadata=metadata))["status"], "passed")

    def test_official_pdf_only_and_optional_wildcard_keep_their_existing_meaning(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            complete_project(root)
            profiles = profile(root, ["final_latex/main.pdf", "optional/*.txt"])
            with patch.object(PACK, "COMPETITION_PROFILES", profiles), patch.object(VALIDATOR, "COMPETITION_PROFILES", profiles):
                for add_optional in (False, True):
                    if add_optional:
                        (root / "optional").mkdir()
                        (root / "optional/item.txt").write_text("fixture")
                    files, metadata = PACK.official_files(root, "DEMO")
                    package = archive(root, files=files, kind="official", metadata=metadata)
                    self.assertEqual(VALIDATOR.validate_package(root, package)["status"], "passed")
                    self.assertEqual(len(files), 2 if add_optional else 1)

    def test_v4_bound_recorder_and_log_are_collected_and_required_but_other_auxiliaries_are_not(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = complete_project(root)
            compile_fixture(root, state)
            package = archive(root)
            with zipfile.ZipFile(package) as bundle:
                self.assertIn("final_latex/main.fls", bundle.namelist())
                self.assertIn("final_latex/main.log", bundle.namelist())
                self.assertNotIn("final_latex/unused.fls", bundle.namelist())
                self.assertNotIn("final_latex/unused.log", bundle.namelist())
            self.assertEqual(VALIDATOR.validate_package(root, package)["status"], "passed")
            for missing in ("final_latex/main.fls", "final_latex/main.log", "final_latex/compile_report.yaml",
                            "final_latex/latex_audit_report.yaml", "final_latex/values.cfg", "final_latex/main.tex",
                            "state/project_state.yaml", "模型论文框架.md"):
                result = VALIDATOR.validate_package(root, archive(root, omit=[missing]))
                self.assertTrue(any(missing in issue for issue in result["issues"]), result)

    def test_retired_report_is_rejected_without_synthesizing_recorder_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = complete_project(root)
            files = PACK.reproducibility_files(root, root / "submission/fixture.zip")
            (root / state["artifacts"]["compile_report"]).write_text("report_schema_version: 3.0.0\n", encoding="utf-8")
            bound, issues = bound_compile_files(root, state)
            self.assertEqual(bound, set())
            self.assertTrue(any("5.0.0" in issue for issue in issues), issues)
            with self.assertRaisesRegex(SystemExit, "5.0.0"):
                PACK.reproducibility_files(root, root / "submission/rejected.zip")
            report = VALIDATOR.validate_package(root, archive(root, files=files))
            self.assertEqual(report["status"], "failed", report)
            self.assertTrue(any("5.0.0" in issue for issue in report["issues"]), report)

    def test_contract_defaults_and_declared_inputs_figures_are_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = complete_project(root, analysis="passed", preprocessing=True)
            omitted = state["subproblems"]["Q2"]["result_analysis_workbook"]
            for number, (question, entry) in enumerate(state["subproblems"].items(), 1):
                declared = entry.pop("matlab_script")
                name = "问题" + ("一", "二")[number - 1]
                inferred = plot_backend.resolve_question_script(root, state, question, name, number)
                self.assertEqual(inferred.relative, declared)
                entry["matlab_script"] = declared
            state["artifacts"]["approved_figures"].append("figures/正式图.svg")
            (root / "figures").mkdir(exist_ok=True)
            (root / "figures/正式图.svg").write_text("synthetic figure")
            save_state(root, state)
            compile_fixture(root, state)
            result = VALIDATOR.validate_package(root, archive(root))
            self.assertEqual(result["status"], "passed", result)
            for name in (omitted, "附件/附件1.xlsx", "figures/正式图.svg"):
                report = VALIDATOR.validate_package(root, archive(root, omit=[name]))
                self.assertTrue(any(name in item for item in report["issues"]), report)

    def test_registered_preprocessing_paths_and_activated_pending_analysis_are_not_omitted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            current = "已登记预处理.xlsx"
            state = complete_project(root, analysis="passed", preprocessing=True,
                                     preprocessing_workbook=current)
            entry = state["subproblems"]["Q2"]
            entry.update(result_analysis_status="pending", result_analysis_requirement_reason="planned evidence",
                         analysis_methods=["参数敏感性"])
            save_state(root, state)
            compile_fixture(root, state)
            result = VALIDATOR.validate_package(root, archive(root))
            self.assertEqual(result["status"], "passed", result)
            for name in (entry["result_analysis_code"], entry["result_analysis_workbook"], current):
                report = VALIDATOR.validate_package(root, archive(root, omit=[name]))
                self.assertTrue(any(name in issue for issue in report["issues"]), report)

    def test_directory_data_sources_require_each_real_member_not_a_directory_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = complete_project(root, raw_auxiliary="附件/嵌套/第二附件.json")
            package = archive(root)
            with zipfile.ZipFile(package) as bundle:
                self.assertNotIn("附件", bundle.namelist())
                self.assertNotIn("附件/", bundle.namelist())
            result = VALIDATOR.validate_package(root, package)
            self.assertEqual(result["status"], "passed", result)
            name = "附件/嵌套/第二附件.json"
            result = VALIDATOR.validate_package(root, archive(root, omit=[name]))
            self.assertEqual(result["status"], "failed", result)
            self.assertTrue(any(name in item for item in result["issues"]), result)
            state["data"]["sources"][1]["path"] = "不存在的数据目录/第二附件.json"
            save_state(root, state)
            with self.assertRaises(SystemExit):
                PACK.reproducibility_files(root, package)
            result = VALIDATOR.validate_package(root, package)
            self.assertEqual(result["status"], "failed", result)
            self.assertTrue(any("不存在的数据目录" in item for item in result["issues"]), result)

    def test_current_changed_or_wrong_binding_and_escaping_recorded_inputs_are_rejected(self):
        cases = ("changed_recorder", "wrong_recorder", "outside_log", "outside_source", "outside_actual", "outside_audit", "wrong_main")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                state = complete_project(root)
                path, report = compile_fixture(root, state)
                package = archive(root)
                if case == "changed_recorder":
                    (root / "final_latex/main.fls").write_bytes(b"changed")
                elif case == "wrong_recorder":
                    report["recorder"] = "unused.fls"
                elif case == "outside_log":
                    report["log"] = "../outside.log"
                elif case == "outside_audit":
                    report["latex_audit_report"] = "../outside.yaml"
                elif case == "wrong_main":
                    report["main"] = "other.tex"
                else:
                    field = "source_files" if case == "outside_source" else "actual_input_files"
                    report[field] = [{"path": "../outside.tex"}]
                path.write_text(yaml.safe_dump(report), encoding="utf-8")
                with self.assertRaises(SystemExit):
                    PACK.reproducibility_files(root, package)
                result = VALIDATOR.validate_package(root, package)
                self.assertEqual(result["status"], "failed", result)
                self.assertTrue(any("编译" in item for item in result["issues"]), result)

    def test_archive_integrity_rejections_survive_complete_required_set(self):
        for case, diagnostic in (("hash", "哈希"), ("duplicate", "重复文件名"), ("outside", "越出项目根目录"), ("undeclared", "未声明")):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                complete_project(root)
                package = archive(root)
                with zipfile.ZipFile(package) as bundle:
                    entries = {name: bundle.read(name) for name in bundle.namelist()}
                if case == "hash":
                    entries["final_latex/main.pdf"] = b"tampered"
                elif case == "outside":
                    payload = b"outside fixture member"
                    manifest = yaml.safe_load(entries[VALIDATOR.MANIFEST_NAME])
                    manifest["files"].append({"path": "../outside.txt", "sha256": hashlib.sha256(payload).hexdigest()})
                    entries[VALIDATOR.MANIFEST_NAME] = yaml.safe_dump(manifest)
                    entries["../outside.txt"] = payload
                elif case == "undeclared":
                    entries["undeclared.txt"] = b"undeclared"
                with warnings.catch_warnings(), zipfile.ZipFile(package, "w") as bundle:
                    warnings.simplefilter("ignore", UserWarning)
                    for name, payload in entries.items():
                        bundle.writestr(name, payload)
                    if case == "duplicate":
                        bundle.writestr("final_latex/main.pdf", entries["final_latex/main.pdf"])
                report = VALIDATOR.validate_package(root, package)
                self.assertTrue(any(diagnostic in item for item in report["issues"]), report)

    def test_official_exact_directory_or_escape_fails_and_multiple_wildcard_matches_work(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            complete_project(root)
            for pattern in ("final_latex", "../outside.pdf", ""):
                with self.subTest(pattern=pattern), self.assertRaises(SystemExit):
                    PACK._expand_allowlist(root, ["final_latex/main.pdf", pattern])
                with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                    VALIDATOR.expand_allowlist(root, ["final_latex/main.pdf", pattern])
            folder = root / "optional"
            folder.mkdir()
            for name in ("one.txt", "two.txt"):
                (folder / name).write_text("fixture")
            files = PACK._expand_allowlist(root, ["final_latex/main.pdf", "optional/*.txt"])
            self.assertEqual(len(files), 3)
            self.assertEqual(VALIDATOR.expand_allowlist(root, ["final_latex/main.pdf", "optional/*.txt"]),
                             {path.relative_to(root.resolve()).as_posix() for path in files})


if __name__ == "__main__":
    unittest.main()
