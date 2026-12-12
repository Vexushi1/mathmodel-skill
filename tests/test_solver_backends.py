from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from unittest.mock import patch
from pathlib import Path

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stage_code as STAGE
import validate_code_delivery as CODE
import validate_user_execution as RECEIPT
import analysis_prerequisites as PREREQUISITES
from tests.current_receipt_fixture import (deliver_stage, file_hash, instantiate_stage, load_state,
                                           promote_stage, replace_config, run_python_stage, save_state)
from stage_inputs import observe_inputs


class SolverBackendTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "问题一求解").mkdir()

    def config(self, backend="python", stage="primary", **updates):
        data = self.root / "data.csv"
        if not data.exists():
            data.write_text("value\n10\n", encoding="utf-8")
        result = {"stage": stage, "problem_name": "问题一", "solver_backend": backend,
                  "input_roles": [{"role": "samples", "kind": "raw", "format": "bytes"}], "solver": "direct",
                  "random_seed": 2026, "tolerance": 1e-8, "iteration_or_time_limit": "direct",
                  "expected_workbook": f"问题一求解/问题一{'求解结果' if stage == 'primary' else '结果深化分析'}.xlsx",
                  "run_receipt_protocol_version": "2.0.0", "code_dependencies": []}
        result.update(updates)
        return result

    def source(self, config, extra=""):
        backend, stage = config.get("solver_backend", "python"), config["stage"]
        if stage in {"primary", "analysis"}:
            self.current_backend = backend
        if backend == "matlab":
            stem = "q1_solver" if stage == "primary" else "q1_analysis"
            path = self.root / "问题一求解" / (stem + ".m")
            encoded = json.dumps(config, ensure_ascii=False).replace("'", "''")
            text = f"function {stem}()\nRUN_CONFIG=jsondecode('{encoded}');\n{extra}\nend\n"
        else:
            name = "问题一求解.py" if stage == "primary" else "问题一结果深化分析.py"
            path = self.root / "问题一求解" / name
            text = f"RUN_CONFIG={config!r}\n{extra}\ndef main():\n    return 0\nif __name__ == '__main__':\n    main()\n"
        path.write_text(text, encoding="utf-8")
        return path

    def entry(self, source, config, *, accepted=False):
        stage = config["stage"]
        fingerprint = STAGE.stage_code_fingerprint(self.root, source, config.get("code_dependencies", []))
        record = {"bundle_sha256": fingerprint["bundle_sha256"]}
        if accepted:
            record["validated_bundle_sha256"] = fingerprint["bundle_sha256"]
        return {"code" if stage == "primary" else "result_analysis_code": source.relative_to(self.root).as_posix(),
                "primary_code_sha256" if stage == "primary" else "analysis_code_sha256": fingerprint["entry_sha256"],
                "solver_execution": {stage: record}, "data_hash": observe_inputs(self.root, config, self.state())["semantic_data_sha256"], "capabilities": {}}

    def state(self, entry=None, *, backend=None):
        backend = backend or getattr(self, "current_backend", "python")
        state = {"project": {"evidence_format": "2.0.0", "current_phase": "solve_validate"}, "preprocessing": {"decision": "not_needed"},
                 "execution": {"solver_backend": backend,
                               "solver_backend_selection_reason": "全题维护微例已审视"},
                 "subproblems": {"Q1": entry or {"status": "designed"}},
                 "data": {"sources": [{"name": "samples", "path": "data.csv", "role": "raw"}]}}
        directory = self.root / "state"
        directory.mkdir(exist_ok=True)
        (directory / "project_state.yaml").write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
        return state

    def delivery_cli(self, source):
        captured = io.StringIO()
        with patch.object(sys, "argv", [
            "validate_code_delivery.py", str(self.root), "--script", str(source), "--write", "--strict",
        ]), redirect_stdout(captured):
            code = CODE.main()
        return code, yaml.safe_load(captured.getvalue())

    def test_python_and_matlab_identity_and_plot_rejection(self):
        for backend in ("python", "matlab"):
            source = self.source(self.config(backend))
            self.assertEqual(CODE.script_identity(source), ("问题一", "primary"))
            self.assertEqual(STAGE.script_identity(source).backend, backend)
        with self.assertRaises(ValueError):
            CODE.script_identity(self.root / "问题一求解/q1_plot.m")

    def test_q10_uses_shared_contract_mapping(self):
        folder = self.root / "问题十求解"
        folder.mkdir()
        source = folder / "q10_solver.m"
        source.write_text("function q10_solver()\nend")
        self.assertEqual(STAGE.resolve_stage_code(self.root, "Q10", "primary", "matlab").path, source.resolve())

    def test_missing_current_solver_mapping_never_uses_legacy_python_names(self):
        contract = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        authority = self.root / "authority"
        (authority / "core").mkdir(parents=True)
        for backend in ("python", "matlab"):
            for stage, key in (("primary", "primary"), ("analysis", "result_analysis")):
                self.source(self.config(backend, stage))
                for shape in ("missing", "null", "empty", "missing_backend", "missing_stage"):
                    broken = deepcopy(contract)
                    question = broken["per_question"]
                    question["python_scripts"] = deepcopy(contract["per_question"]["solver_scripts"]["python"])
                    if shape == "missing":
                        question.pop("solver_scripts")
                    elif shape == "null":
                        question["solver_scripts"] = None
                    elif shape == "empty":
                        question["solver_scripts"] = {}
                    elif shape == "missing_backend":
                        question["solver_scripts"].pop(backend)
                    else:
                        question["solver_scripts"][backend].pop(key)
                    (authority / "core/output_contract.yaml").write_text(
                        yaml.safe_dump(broken, allow_unicode=True), encoding="utf-8")
                    with self.subTest(backend=backend, stage=stage, shape=shape), patch.object(STAGE, "ROOT", authority):
                        with self.assertRaisesRegex(STAGE.StageCodeError, "solver_scripts"):
                            STAGE.planned_stage_code_path(self.root, "Q1", stage, backend, entry={})
                        with self.assertRaisesRegex(STAGE.StageCodeError, "solver_scripts"):
                            STAGE.resolve_stage_code(self.root, "Q1", stage, backend)

    def test_unselected_matlab_and_ambiguous_candidates_are_rejected(self):
        self.source(self.config("matlab"))
        with self.assertRaisesRegex(ValueError, "显式"):
            STAGE.resolve_stage_code(self.root, "Q1", "primary")
        self.source(self.config("python"))
        with self.assertRaisesRegex(ValueError, "多个后端"):
            STAGE.resolve_stage_code(self.root, "Q1", "primary")
        self.assertEqual(STAGE.resolve_stage_code(self.root, "Q1", "primary", "matlab").backend, "matlab")

    def test_chosen_missing_backend_never_falls_back(self):
        self.source(self.config("python"))
        with self.assertRaisesRegex(STAGE.StageCodeMissingError, "fallback"):
            STAGE.resolve_stage_code(self.root, "Q1", "primary", "matlab")
        with self.assertRaises(STAGE.StageCodeError) as caught:
            STAGE.resolve_stage_code(self.root, "Q1", "primary", "matlab",
                                     entry={"code": "问题一求解/q1_solver.m"})
        self.assertNotIsInstance(caught.exception, STAGE.StageCodeMissingError)

    def test_declared_path_backend_mismatch_is_rejected(self):
        config = self.config("python")
        source = self.source(config)
        entry = self.entry(source, config)
        entry["solver_execution"]["primary"]["backend"] = "matlab"
        with self.assertRaisesRegex(ValueError, "冲突"):
            STAGE.resolve_stage_code(self.root, "Q1", "primary", entry=entry)

    def test_root_python_stage_is_rejected_and_current_source_is_selected(self):
        for stage, name in (("primary", "问题一求解.py"), ("analysis", "问题一结果深化分析.py")):
            with self.subTest(stage=stage):
                path = self.root / name
                path.write_text("x=1\n")
                with self.assertRaisesRegex(STAGE.StageCodeError, "根目录"):
                    STAGE.resolve_stage_code(self.root, "Q1", stage)
                field = "code" if stage == "primary" else "result_analysis_code"
                with self.assertRaisesRegex(STAGE.StageCodeError, "退役"):
                    STAGE.resolve_stage_code(self.root, "Q1", stage, entry={field: name})
                current = self.root / "问题一求解" / name
                current.parent.mkdir(exist_ok=True)
                current.write_text("x=2\n")
                selected = STAGE.resolve_stage_code(self.root, "Q1", stage)
                self.assertEqual(selected.path, current.resolve())
                self.assertEqual(path.read_text(), "x=1\n")

    def test_planned_entry_rejects_retired_registration_before_code_exists(self):
        before = set(self.root.rglob("*"))
        for entry in ({"robustness_workbook": ""},
                      {"artifact_hashes": {"robustness_workbook": "a" * 64}},
                      {"solution_workbook": "结果数据表/问题一/问题一求解结果.xlsx"}):
            with self.subTest(entry=entry), self.assertRaisesRegex(STAGE.StageCodeError, "退役"):
                STAGE.planned_stage_code_path(self.root, "Q1", "primary", "python", entry=entry)
        self.assertEqual(set(self.root.rglob("*")), before)
        self.assertEqual(STAGE.planned_stage_code_path(self.root, "Q1", "primary", "python", entry={}),
                         (self.root / "问题一求解/问题一求解.py").resolve())

    def test_accepted_analysis_binding_rejects_retired_directory_aliases(self):
        paths = ("问题一求解/问题一结果深化分析.xlsx",
                 "结果数据表/问题一/问题一结果深化分析.xlsx")
        for relative in paths:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            book = openpyxl.Workbook()
            book.active.append(["数值", 27])
            book.save(path)
            book.close()
        (self.root / "附件").mkdir()
        for relative in (paths[0], paths[1], "附件/../" + paths[1]):
            workbook = (self.root / relative).resolve()
            entry = {"analysis_execution_status": "accepted", "result_analysis_status": "passed",
                     "result_analysis_workbook": relative,
                     "validated_artifact_hashes": {"result_analysis_workbook":
                                                   hashlib.sha256(workbook.read_bytes()).hexdigest()}}
            with self.subTest(relative=relative):
                self.assertEqual(PREREQUISITES.accepted_analysis_workbook_matches(self.root, entry, workbook),
                                 relative == paths[0])

    def test_fingerprint_is_order_independent_and_uses_raw_bytes(self):
        source = self.source(self.config())
        dependencies = []
        for name, content in (("甲.py", b"x=1\r\n"), ("z.py", b"x=2\n")):
            (self.root / name).write_bytes(content)
            dependencies.append({"path": name, "sha256": hashlib.sha256(content).hexdigest()})
        a = STAGE.stage_code_fingerprint(self.root, source, dependencies)
        b = STAGE.stage_code_fingerprint(self.root, source, list(reversed(dependencies)))
        self.assertEqual(a, b)
        expected = hashlib.sha256()
        for row in a["files"]:
            expected.update(row["path"].encode("utf-8") + b"\0" + bytes.fromhex(row["sha256"]))
        self.assertEqual(a["bundle_sha256"], expected.hexdigest())
        self.assertEqual(a["entry_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())

    def test_fingerprint_rejects_bad_paths_missing_duplicates_and_self(self):
        source = self.source(self.config())
        cases = ["../outside.py", "C:/outside.py", "missing.py", source.relative_to(self.root).as_posix(), "./x.py"]
        for path in cases:
            with self.subTest(path=path), self.assertRaises(ValueError):
                STAGE.stage_code_fingerprint(self.root, source, [{"path": path, "sha256": "a" * 64}])

    @unittest.skipUnless(os.name == "nt", "Win32 8.3 path API")
    def test_real_windows_short_paths_preserve_bundle_identity_and_snapshot(self):
        import ctypes
        import project_snapshot as snapshot

        short_name = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
        short_name.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        short_name.restype = ctypes.c_uint32

        def short_path(path):
            size = short_name(str(path), None, 0)
            if not size:
                self.skipTest("Filesystem does not expose an 8.3 alias")
            buffer = ctypes.create_unicode_buffer(size)
            self.assertTrue(short_name(str(path), buffer, size))
            return Path(buffer.value)

        source = self.source(self.config())
        canonical_root, canonical_source = self.root.resolve(), source.resolve()
        short_root, short_source = short_path(canonical_root), short_path(canonical_source)
        if short_root == canonical_root and short_source == canonical_source:
            self.skipTest("8.3 names are disabled on this volume")
        expected = STAGE.stage_code_fingerprint(canonical_root, canonical_source)
        for root, entry in ((short_root, source), (canonical_root, short_source), (short_root, short_source)):
            with self.subTest(root=root, entry=entry):
                self.assertEqual(STAGE.stage_code_fingerprint(root, entry), expected)
        outside = self.root / "outside.py"
        outside.write_text("value=1\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "越出"):
            STAGE.stage_code_fingerprint(canonical_source.parent, short_path(outside))
        with self.assertRaisesRegex(ValueError, "非规范"):
            STAGE.stage_code_fingerprint(short_root, short_root / "问题一求解/../问题一求解/问题一求解.py")
        with self.assertRaisesRegex(ValueError, "源码文件不存在"):
            STAGE.stage_code_fingerprint(short_root, short_root / "问题一求解/missing.m")
        with self.assertRaises(STAGE.StageCodeMissingError):
            STAGE.resolve_stage_code(short_root, "Q1", "analysis", "matlab")

        from tests.test_conformance_execution import source_fixture
        project = canonical_root / "current delivery"
        project.mkdir()
        _, delivered_source, _ = source_fixture(project)
        supplied_root = short_path(project)
        self.assertNotEqual(supplied_root, project)
        validated = {}
        issues, config = CODE.validate_script(supplied_root, delivered_source, "primary", native_report=validated)
        self.assertEqual(issues, [], issues)
        with self.assertRaises(ValueError):
            delivered_source.relative_to(supplied_root)

        def project_bytes():
            return {path.relative_to(project).as_posix(): path.read_bytes() if path.is_file() else None
                    for path in project.rglob("*")}

        before = project_bytes()
        unnormalized = delivered_source.parent / ".." / delivered_source.parent.name / delivered_source.name
        with self.assertRaisesRegex(ValueError, "非规范"):
            CODE.update_state(supplied_root, config, unnormalized)
        self.assertEqual(project_bytes(), before)
        CODE.update_state(supplied_root, config, delivered_source,
                          expected_source_sha256=file_hash(delivered_source),
                          expected_bundle_sha256=validated["validated_bundle_sha256"],
                          validated_observed_sources=validated["validated_observed_sources"])
        delivered = load_state(project)["subproblems"]["Q1"]
        self.assertEqual(delivered["code"], "问题一求解/问题一求解.py")
        self.assertEqual(delivered["solver_execution"]["primary"]["bundle_sha256"],
                         validated["validated_bundle_sha256"])

        source.write_text("value=1\n", encoding="utf-8")
        schema = yaml.safe_load((ROOT / "core/workbook_schema.yaml").read_text(encoding="utf-8"))
        observed = snapshot._snapshot_question(short_root, "问题一", {"status": "designed"}, schema, "a" * 64, None)
        self.assertEqual(observed["primary_code"], "问题一求解/问题一求解.py")

    def test_entry_symlink_and_outside_path_remain_rejected(self):
        source = self.source(self.config())
        alias = self.root / "alias.py"
        try:
            alias.symlink_to(source)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation unavailable: {exc}")
        with self.assertRaisesRegex(ValueError, "符号链接"):
            STAGE.stage_code_fingerprint(self.root, alias)
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / "outside.py"
            external.write_text("value=1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "越出"):
                STAGE.stage_code_fingerprint(self.root, external)

    def test_wrong_helper_hash_fails_but_snapshot_can_observe_current(self):
        source = self.source(self.config())
        helper = self.root / "helper.py"
        helper.write_text("value=2\n")
        dependencies = [{"path": "helper.py", "sha256": "a" * 64}]
        with self.assertRaisesRegex(ValueError, "不一致"):
            STAGE.stage_code_fingerprint(self.root, source, dependencies)
        self.assertEqual(len(STAGE.stage_code_fingerprint(self.root, source, dependencies, check_declared_hashes=False)["files"]), 2)

    def test_declared_helpers_are_checked_without_sync(self):
        helper = self.root / "helper.py"
        helper.write_text("value=2\n")
        config = self.config(code_dependencies=[{"path": "helper.py", "sha256": hashlib.sha256(helper.read_bytes()).hexdigest()}])
        source = self.source(config, "import helper")
        entry = self.entry(source, config, accepted=True)
        self.assertEqual(STAGE.validate_stage_binding(
            self.root, entry, "primary", require_validated=True, project_backend="python"), [])
        helper.write_text("value=3\n")
        self.assertTrue(STAGE.validate_stage_binding(
            self.root, entry, "primary", require_validated=True, project_backend="python"))
        state = self.state(entry)
        self.assertTrue(any("依赖SHA" in issue for issue in PREREQUISITES.primary_issues(self.root, state, entry)))

    def test_local_python_import_requires_explicit_dependency(self):
        (self.root / "helper.py").write_text("value=2")
        config = self.config()
        source = self.source(config, "import helper")
        self.assertTrue(any("未声明" in issue for issue in STAGE.dependency_reference_issues(self.root, source, config)))

    def test_dynamic_python_import_is_not_assumed_closed(self):
        config = self.config()
        source = self.source(config, "module=__import__('helper')")
        self.assertTrue(STAGE.dependency_reference_issues(self.root, source, config))

    def test_modern_python_and_matlab_static_delivery(self):
        for backend in ("python", "matlab"):
            config = self.config(backend)
            source = self.source(config)
            self.state(backend=backend)
            self.assertEqual(CODE.validate_script(self.root, source)[0], [])

    def test_matlab_must_have_new_protocol(self):
        config = self.config("matlab", run_receipt_protocol_version="1.0.0")
        self.assertTrue(any("2.0.0" in issue for issue in CODE.validate_script(self.root, self.source(config))[0]))

    def test_current_preprocessing_supports_the_same_bundle_protocol(self):
        from tests.test_current_receipt import prepare_preprocessing_project, prepare_preprocessing
        prepare_preprocessing_project(self.root)
        source, _ = prepare_preprocessing(self.root)
        self.assertEqual(CODE.validate_script(self.root, source, "preprocessing")[0], [])

    def test_config_mutation_and_bundle_self_reference_are_rejected(self):
        config = self.config()
        source = self.source(config, "RUN_CONFIG['tolerance']=1.0")
        self.assertTrue(any("覆盖" in issue for issue in CODE.validate_script(self.root, source)[0]))
        config["code_bundle_sha256"] = "a" * 64
        self.assertTrue(any("入口自身" in issue for issue in CODE.validate_script(self.root, self.source(config))[0]))
        source = self.source(self.config(), "def shadow():\n    RUN_CONFIG = {}")
        self.assertTrue(any("局部重定义" in issue for issue in CODE.validate_script(self.root, source)[0]))

    def test_nested_tolerance_is_not_silently_stringified(self):
        config = self.config(tolerance={"AbsTol": 1e-6})
        self.assertTrue(any("标量" in issue for issue in CODE.validate_script(self.root, self.source(config))[0]))

    def test_delivery_persists_delivered_but_not_validated_bundle(self):
        config = self.config()
        source = self.source(config)
        self.state()
        CODE.update_state(self.root, config, source)
        entry = yaml.safe_load((self.root / "state/project_state.yaml").read_text(encoding="utf-8"))["subproblems"]["Q1"]
        self.assertEqual(entry["primary_execution_status"], "awaiting_user_execution")
        self.assertIn("bundle_sha256", entry["solver_execution"]["primary"])
        self.assertNotIn("validated_bundle_sha256", entry["solver_execution"]["primary"])

    def receipt(self, config, bundle="b" * 64):
        result = {field: config[field] for field in RECEIPT.RUN_RECEIPT_ECHO_FIELDS}
        result.update(run_receipt_version="2.0.0", solver_backend=config["solver_backend"],
                      code_bundle_sha256=bundle, data_sha256="a" * 64)
        return result

    def test_current_receipt_echo_and_downgrade_checks(self):
        config = self.config("matlab")
        receipt = self.receipt(config)
        self.assertEqual(RECEIPT.validate_run_receipt_binding(receipt, config), [])
        for key, value in (("solver_backend", "python"), ("run_receipt_version", "1.0.0"), ("code_bundle_sha256", ""), ("tolerance", 1.0)):
            with self.subTest(key=key):
                changed = {**receipt, key: value}
                self.assertTrue(RECEIPT.validate_run_receipt_binding(changed, config))

    def test_old_receipts_never_gain_current_binding(self):
        for stage in ("primary", "preprocessing"):
            for version in (None, "1.0.0", "1.1.0"):
                config = self.config(stage=stage)
                returned = self.receipt(config)
                returned["run_receipt_version"] = version
                self.assertTrue(RECEIPT.validate_run_receipt_binding(returned, config))
                config["run_receipt_protocol_version"] = version
                self.assertTrue(RECEIPT.validate_run_receipt_binding(returned, config))

    def test_duplicate_receipt_keys_are_rejected(self):
        path = self.root / "duplicate.xlsx"
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = "运行配置"
        sheet.append(["项目", "值"])
        sheet.append(["solver_backend", "matlab"])
        sheet.append(["solver_backend", "python"])
        book.save(path)
        self.assertTrue(any("重复" in issue for issue in RECEIPT.configuration_map(path)[1]))

    def primary_workbook(self, source, config, bundle):
        path = self.root / "问题一求解/问题一求解结果.xlsx"
        book = openpyxl.Workbook()
        runtime = book.active
        runtime.title = "运行配置"
        runtime.append(["项目", "值"])
        receipt = self.receipt(config, bundle)
        receipt.update(execution_owner="user", execution_profile="full_fidelity",
                       code_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), solver_version="fixture",
                       actual_stop_reason="direct", repetitions_or_scenarios=1, grid_or_time_range="direct",
                       fallback_used=False, platform="fixture", primary_quality_protocol_version="1.0.0")
        receipt.update({flag: False for flag in RECEIPT.FALSE_FLAGS})
        for key, value in receipt.items():
            runtime.append([key, value])
        quality = book.create_sheet("主结果质量门")
        quality.append(["Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差", "实际值", "证据工作表", "阈值来源"])
        quality.append(["PQ-Q1-01", "完整计算", True, "fixture", "bool_true", True, True, "基础数值证据", "solver_tolerance"])
        evidence = book.create_sheet("基础数值证据")
        evidence.append(["检查项", "数值"])
        evidence.append(["full", 1])
        metrics = book.create_sheet("核心指标")
        metrics.append(["指标", "数值"])
        metrics.append(["完整执行次数", 1])
        audit = book.create_sheet("数据审计")
        audit.append(["等级", "检查项", "信息", "处理方式"])
        audit.append(["Info", "当前输入绑定", "合成输入按声明data_sha256核验", "保持原值"])
        book.save(path)
        return path

    def current_primary(self, *, accepted=False):
        from tests.current_receipt_smoke import deliver_stage as deliver_scalar
        (self.root / "model.json").write_text('{"coefficient":2,"right_hand_side":6}', encoding="utf-8")
        state = self.state()
        state["data"]["sources"] = [{"name": "model", "path": "model.json", "role": "raw"}]
        save_state(self.root, state)
        source = deliver_scalar(self.root, "python", "primary")
        candidate = run_python_stage(self.root, source, {"model": self.root / "model.json"})
        if accepted:
            issues, candidate, _ = promote_stage(self.root, candidate)
            self.assertEqual(issues, [])
        return source, candidate, load_state(self.root)

    def test_receipt_acceptance_sets_only_validated_stage_bundle(self):
        _, candidate, state = self.current_primary()
        bundle = state["subproblems"]["Q1"]["solver_execution"]["primary"]["bundle_sha256"]
        issues, _, state = promote_stage(self.root, candidate)
        self.assertEqual(issues, [])
        entry = state["subproblems"]["Q1"]
        self.assertEqual(entry["primary_execution_status"], "accepted")
        self.assertEqual(entry["solver_execution"]["primary"]["validated_bundle_sha256"], bundle)
        self.assertNotIn("analysis", entry["solver_execution"])

    def test_wrong_bundle_receipt_does_not_create_validated_identity(self):
        _, candidate, state = self.current_primary()
        book = openpyxl.load_workbook(candidate)
        for key, value in book["运行配置"].iter_rows(min_row=2):
            if key.value == "code_bundle_sha256":
                value.value = "f" * 64
        book.save(candidate)
        book.close()
        before = (self.root / "state/project_state.yaml").read_bytes()
        issues, _, state = promote_stage(self.root, candidate)
        self.assertTrue(any("bundle" in issue for issue in issues))
        self.assertEqual((self.root / "state/project_state.yaml").read_bytes(), before)
        self.assertNotIn("validated_bundle_sha256", state["subproblems"]["Q1"]["solver_execution"]["primary"])

    def test_accepted_primary_freeze_includes_dependency_changes(self):
        source, _, state = self.current_primary(accepted=True)
        state["project"]["current_phase"] = "figure_evidence"
        save_state(self.root, state)
        config = STAGE.parse_stage_config(source)[1]
        helper = self.root / config["code_dependencies"][0]["path"]
        helper.write_text(helper.read_text(encoding="utf-8") + "\nUPDATED_HELPER = True\n", encoding="utf-8")
        config["code_dependencies"][0]["sha256"] = file_hash(helper)
        source.write_text(replace_config(source.read_text(encoding="utf-8"), config), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "冻结"):
            CODE.update_state(self.root, config, source)

    def test_selection_without_entry_sha_cannot_claim_new_binding(self):
        config = self.config()
        source = self.source(config)
        entry = self.entry(source, config)
        entry.pop("primary_code_sha256")
        self.assertTrue(any("入口SHA" in issue for issue in STAGE.validate_stage_binding(
            self.root, entry, "primary", project_backend="python")))

    def test_uppercase_bundle_hashes_keep_identical_binding(self):
        _, workbook, state = self.current_primary(accepted=True)
        entry = state["subproblems"]["Q1"]
        for field in ("bundle_sha256", "validated_bundle_sha256"):
            entry["solver_execution"]["primary"][field] = entry["solver_execution"]["primary"][field].upper()
        save_state(self.root, state)
        self.assertEqual(STAGE.validate_stage_binding(
            self.root, entry, "primary", require_validated=True, project_backend="python"), [])
        self.assertEqual(RECEIPT.validate_one(self.root, workbook, state, False), [])

    def test_new_python_cannot_become_legacy_by_removing_selection(self):
        config = self.config()
        source = self.source(config)
        entry = self.entry(source, config)
        entry.pop("solver_execution")
        self.assertTrue(STAGE.requires_bundle_binding(self.root, entry, "primary"))
        self.assertTrue(STAGE.validate_stage_binding(self.root, entry, "primary"))
        config["run_receipt_protocol_version"] = "1.0.0"
        self.source(config)
        self.assertTrue(STAGE.requires_bundle_binding(self.root, entry, "primary"))
        source.write_text("value=1\n", encoding="utf-8")
        self.assertTrue(STAGE.requires_bundle_binding(self.root, entry, "primary"))
        for selection in ([], [1], {"primary": []}, {"primary": {"backend": "python"}}):
            self.assertTrue(STAGE.validate_stage_binding(self.root, {"solver_execution": selection}, "primary"))

    def test_invalid_selection_payload_returns_issues_not_attribute_error(self):
        for payload in ([], [1], "matlab", {"primary": []}, {"primary": ["matlab"]}, {"primary": "matlab"}, {"primary": {"backend": []}}):
            with self.subTest(payload=payload):
                self.assertTrue(STAGE.validate_stage_binding(self.root, {"solver_execution": payload}, "primary"))
                with self.assertRaises(ValueError):
                    STAGE.resolve_stage_code(self.root, "Q1", "primary", entry={"solver_execution": payload})

    def test_delivery_rejects_source_changed_after_static_check(self):
        config = self.config()
        source = self.source(config)
        self.state()
        state_path = self.root / "state/project_state.yaml"
        before = state_path.read_bytes()
        checked_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        source.write_text(source.read_text(encoding="utf-8") + "\n# changed after validation\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "检查后改变"):
            CODE.update_state(self.root, config, source, expected_source_sha256=checked_hash)
        self.assertEqual(state_path.read_bytes(), before)

    def test_native_analysis_cannot_rebind_a_changed_source(self):
        config = self.config("matlab")
        source = self.source(config)
        self.state()

        def analyze(path, executable):
            path.write_text(path.read_text(encoding="utf-8") + "\n% changed before native analysis\n", encoding="utf-8")
            return {"status": "passed", "issues": [], "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

        with patch.object(CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=analyze):
            issues, _ = CODE.validate_script(self.root, source, require_native=True)
        self.assertTrue(any("原生检查源码" in issue for issue in issues))
        self.assertTrue(any("期间改变" in issue for issue in issues))

    def test_delivery_invalid_solver_selection_is_reported(self):
        config = self.config()
        source = self.source(config)
        for payload in ([], {"primary": []}, {"primary": "matlab"}):
            self.state({"solver_execution": payload})
            issues, _ = CODE.validate_script(self.root, source)
            self.assertTrue(any("must be a mapping" in issue for issue in issues), issues)
            with self.assertRaisesRegex(ValueError, "must be a mapping"):
                CODE.update_state(self.root, config, source)

    def test_project_preprocessing_mode_binds_the_one_accepted_workbook(self):
        from tests.test_current_receipt import run_preprocessing
        candidate = run_preprocessing(self.root)
        issues, pre, state = promote_stage(self.root, candidate)
        self.assertEqual(issues, [])
        relative = pre.relative_to(self.root.resolve()).as_posix()
        for backend in ("python", "matlab"):
            for stage in ("primary", "analysis"):
                with self.subTest(backend=backend, stage=stage):
                    check = lambda paths, preprocessed=True: CODE._decision_gate_issues(
                        self.root, stage, paths, "", backend, preprocessed, state)
                    self.assertEqual(check([relative]), [])
                    self.assertTrue(check([relative], False))
                    self.assertTrue(check([relative, "称重.csv"]))
                    self.assertTrue(check(["other.xlsx"]))
                    state["preprocessing"]["workbook_sha256"] = "f" * 64
                    self.assertTrue(check([relative]))
                    state["preprocessing"]["workbook_sha256"] = file_hash(pre)
        pre.write_bytes(pre.read_bytes() + b"modified bytes")
        self.assertTrue(CODE._decision_gate_issues(self.root, "primary", [relative], "", "python", True, state))

    def test_preprocessing_identity_mode_is_not_a_raw_data_bypass(self):
        self.state()
        config = self.config(data_identity_mode="preprocessing_workbook")
        source = self.source(config)
        self.assertTrue(any("不接受 data_identity_mode" in issue for issue in CODE.validate_script(self.root, source)[0]))
        for value in (None, "raw", [], {}):
            config["data_identity_mode"] = value
            self.assertTrue(any("data_identity_mode" in issue for issue in CODE.validate_script(self.root, self.source(config))[0]))
        config = self.config(data_identity_mode="combined", run_receipt_protocol_version="1.0.0")
        self.assertTrue(any("data_identity_mode" in issue for issue in CODE.validate_script(self.root, self.source(config))[0]))
        receipt = self.receipt(self.config(), "f" * 64)
        receipt["data_identity_mode"] = "preprocessing_workbook"
        self.assertTrue(any("data_identity_mode" in issue for issue in RECEIPT.validate_run_receipt_binding(receipt, self.config())))

    def helper_source(self, body="y=x;", *, backend="matlab"):
        helper = self.root / "问题一求解/helper.m"
        helper.write_text("function y=helper(x)\n" + body + "\nend\n", encoding="utf-8")
        config = self.config(backend, code_dependencies=[{
            "path": helper.relative_to(self.root).as_posix(), "sha256": hashlib.sha256(helper.read_bytes()).hexdigest()}])
        return self.source(config), helper, config

    def test_declared_matlab_helpers_cannot_hide_syntax_or_dynamic_execution(self):
        self.state(backend="matlab")
        for body in ("y=(;", "mlock; y=x;", "eval('y=x');", "system('python other.py');", "y=py.solver(x);"):
            source, helper, config = self.helper_source(body)
            issues, _ = CODE.validate_script(self.root, source)
            self.assertTrue(issues, body)
        source, _, _ = self.helper_source("persistent cache; y=x;")
        self.assertEqual(CODE.validate_script(self.root, source)[0], [])

    def test_every_matlab_helper_is_natively_checked_and_bound(self):
        self.state(backend="matlab")
        source, helper, config = self.helper_source()
        reports = {}
        visited = []

        def analyze(path, executable):
            visited.append(path)
            return {"status": "passed", "issues": [], "warnings": [], "release": "test-only-mock",
                    "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

        with patch.object(CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=analyze):
            self.assertEqual(CODE.validate_script(self.root, source, require_native=True, native_report=reports)[0], [])
        self.assertEqual(visited, [source, helper])
        self.assertEqual(reports["dependency_code_quality"][helper.relative_to(self.root).as_posix()]["native_analysis_status"], "passed")
        before = (self.root / "state/project_state.yaml").read_bytes()
        with self.assertRaisesRegex(ValueError, "bundle在代码检查后改变"):
            CODE.update_state(self.root, config, source, expected_bundle_sha256="f" * 64)
        self.assertEqual((self.root / "state/project_state.yaml").read_bytes(), before)

        def mutate_helper(path, executable):
            result = analyze(path, executable)
            if path == helper:
                helper.write_text(helper.read_text(encoding="utf-8") + "% changed after analysis\n", encoding="utf-8")
            return result

        with patch.object(CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=mutate_helper):
            issues, _ = CODE.validate_script(self.root, source, require_native=True)
        self.assertTrue(any("bundle在工程/原生检查期间改变" in item for item in issues))

    def test_explicit_native_requirement_blocks_helper_failure_or_unavailability(self):
        self.state(backend="matlab")
        source, helper, _ = self.helper_source()
        for status in ("failed", "unverified"):
            def analyze(path, executable):
                return {"status": status if path == helper else "passed", "issues": ["helper not verified"] if path == helper else [],
                        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            with patch.object(CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=analyze):
                self.assertTrue(any("helper not verified" in item for item in CODE.validate_script(self.root, source, require_native=True)[0]))

    def test_delivery_without_matlab_preserves_native_gap_and_delivered_identity(self):
        self.state(backend="matlab")
        source, helper, config = self.helper_source()
        with patch.object(CODE.shutil, "which", return_value=None), patch.object(
            CODE.MATLAB_CHECKS, "native_code_analysis"
        ) as native:
            code, report = self.delivery_cli(source)
        native.assert_not_called()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["issues"], [])
        self.assertFalse(report["task_code_executed"])
        self.assertTrue(any("原生分析未核验" in warning for warning in report["warnings"]))
        metrics = report["code_quality_metrics"][source.relative_to(self.root).as_posix()]
        self.assertEqual(metrics["native_analysis_status"], "unverified")
        self.assertEqual(metrics["dependency_code_quality"][helper.relative_to(self.root).as_posix()]["native_analysis_status"], "unverified")
        state = yaml.safe_load((self.root / "state/project_state.yaml").read_text(encoding="utf-8"))
        entry = state["subproblems"]["Q1"]
        expected = STAGE.stage_code_fingerprint(self.root, source, config["code_dependencies"])
        self.assertEqual(entry["primary_code_sha256"], expected["entry_sha256"])
        self.assertEqual(entry["solver_execution"]["primary"]["bundle_sha256"], expected["bundle_sha256"])
        self.assertEqual(entry["primary_execution_status"], "awaiting_user_execution")
        self.assertNotIn("validated_bundle_sha256", entry["solver_execution"]["primary"])
        workbook = self.primary_workbook(source, config, expected["bundle_sha256"])
        before = (self.root / "state/project_state.yaml").read_bytes()
        self.assertTrue(RECEIPT.validate_one(self.root, workbook, state, True))
        self.assertEqual((self.root / "state/project_state.yaml").read_bytes(), before)
        self.assertEqual(entry["primary_execution_status"], "awaiting_user_execution")

    def test_delivery_automatically_checks_available_native_tool_and_all_helpers(self):
        self.state(backend="matlab")
        source, helper, _ = self.helper_source()
        visited = []

        def analyze(path, executable):
            visited.append((path, executable))
            return {"status": "passed", "issues": [], "warnings": [], "release": "test-only-mock",
                    "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

        with patch.object(CODE.shutil, "which", return_value="synthetic-matlab"), patch.object(
            CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=analyze
        ):
            code, report = self.delivery_cli(source)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(len(visited), 2)
        for (actual, executable), expected in zip(visited, (source, helper)):
            self.assertTrue(actual.samefile(expected), (actual, expected))
            self.assertEqual(executable, "synthetic-matlab")
        self.assertEqual(report["code_quality_metrics"][source.relative_to(self.root).as_posix()]["native_analysis_status"], "passed")

    def test_optional_helper_native_gap_does_not_hide_real_failure(self):
        for status in ("unverified", "failed"):
            with self.subTest(status=status):
                self.state(backend="matlab")
                source, helper, _ = self.helper_source()
                state_path = self.root / "state/project_state.yaml"
                before = state_path.read_bytes()

                def analyze(path, executable):
                    return {"status": status if path.samefile(helper) else "passed", "warnings": [],
                            "issues": ["helper diagnostic"] if path.samefile(helper) else [],
                            "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

                with patch.object(CODE.shutil, "which", return_value="synthetic-matlab"), patch.object(
                    CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=analyze
                ):
                    code, report = self.delivery_cli(source)
                self.assertEqual(code, 1 if status == "failed" else 0, report)
                self.assertEqual(report["status"], "failed" if status == "failed" else "passed")
                metrics = report["code_quality_metrics"][source.relative_to(self.root).as_posix()]
                self.assertEqual(metrics["native_analysis_status"], status)
                if status == "failed":
                    self.assertEqual(state_path.read_bytes(), before)
                    self.assertTrue(any("helper diagnostic" in issue for issue in report["issues"]))
                else:
                    self.assertEqual(report["issues"], [])
                    self.assertTrue(any("helper diagnostic" in warning for warning in report["warnings"]))

    def test_unfinished_optional_native_check_cannot_hide_source_or_input_drift(self):
        for changed in ("entry", "helper", "input"):
            with self.subTest(changed=changed):
                self.state(backend="matlab")
                source, helper, _ = self.helper_source()
                state_path = self.root / "state/project_state.yaml"
                before = state_path.read_bytes()

                def analyze(path, executable):
                    if path.samefile(source):
                        target = {"entry": source, "helper": helper, "input": self.root / "data.csv"}[changed]
                        with target.open("ab") as stream:
                            stream.write(b"\n% changed while native tool was unavailable\n")
                    return {"status": "unverified", "issues": ["tool did not finish"], "warnings": []}

                with patch.object(CODE.shutil, "which", return_value="synthetic-matlab"), patch.object(
                    CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=analyze
                ):
                    code, report = self.delivery_cli(source)
                self.assertEqual(code, 1, report)
                self.assertEqual(report["status"], "failed")
                self.assertEqual(state_path.read_bytes(), before)
                self.assertTrue(report["issues"])
                self.assertTrue(any("tool did not finish" in warning for warning in report["warnings"]))

    def test_optional_native_errors_limits_and_wrong_source_still_block_delivery(self):
        for target_name in ("entry", "helper"):
            for finding in ("error", "complexity", "source"):
                with self.subTest(target=target_name, finding=finding):
                    self.state(backend="matlab")
                    source, helper, _ = self.helper_source()
                    state_path = self.root / "state/project_state.yaml"
                    before = state_path.read_bytes()
                    target = source if target_name == "entry" else helper

                    def analyze(path, executable):
                        result = {"status": "passed", "issues": [], "warnings": [],
                                  "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                        if not path.samefile(target):
                            return {**result, "status": "unverified", "issues": ["native unavailable for other source"]}
                        if finding == "error":
                            result.update(status="failed", issues=["actual native error"])
                        elif finding == "complexity":
                            result["complexity_metrics"] = [{"line": 1, "value": 26}]
                        else:
                            result["source_sha256"] = "f" * 64
                        return result

                    with patch.object(CODE.shutil, "which", return_value="synthetic-matlab"), patch.object(
                        CODE.MATLAB_CHECKS, "native_code_analysis", side_effect=analyze
                    ):
                        code, report = self.delivery_cli(source)
                    self.assertEqual(code, 1, report)
                    self.assertEqual(report["status"], "failed")
                    self.assertTrue(report["issues"])
                    self.assertEqual(state_path.read_bytes(), before)
                    if finding == "error":
                        metrics = report["code_quality_metrics"][source.relative_to(self.root).as_posix()]
                        self.assertEqual(metrics["native_analysis_status"], "failed")

    def test_python_shell_or_matlab_launch_does_not_form_a_single_solver(self):
        for body in ("import subprocess as sp\nsp.run(['matlab'])", "from os import system as launch\nlaunch('matlab')",
                     "import matlab.engine\nmatlab.engine.start_matlab()"):
            config = self.config()
            source = self.source(config, extra=body)
            self.assertTrue(STAGE.dependency_reference_issues(self.root, source, config))

    def test_aliased_dynamic_loading_is_not_a_declared_source_closure(self):
        for body in ("from importlib import import_module as load\nload('extra')",
                     "import importlib as loader\nloader.import_module('extra')",
                     "from runpy import run_path as load\nload('extra.py')",
                     "from importlib.util import spec_from_file_location as load\nload('extra','extra.py')"):
            source = self.source(self.config(), extra=body)
            self.assertTrue(any("动态Python" in issue for issue in STAGE.dependency_reference_issues(self.root, source, self.config())))

    def test_analysis_receipt_requires_the_declared_accepted_primary_identity(self):
        config = self.config("matlab", "analysis", primary_workbook_sha256="a" * 64)
        receipt = self.receipt(config, "f" * 64)
        receipt["primary_workbook_sha256"] = "A" * 64
        self.assertEqual(RECEIPT.validate_run_receipt_binding(receipt, config), [])
        for value in (None, "", "f" * 64):
            receipt["primary_workbook_sha256"] = value
            self.assertTrue(any("primary_workbook_sha256" in issue for issue in RECEIPT.validate_run_receipt_binding(receipt, config)))
        receipt.pop("primary_workbook_sha256")
        receipt["run_receipt_version"] = "1.0.0"
        config["run_receipt_protocol_version"] = "1.0.0"
        self.assertTrue(any("run_receipt_version" in issue for issue in RECEIPT.validate_run_receipt_binding(receipt, config)))


if __name__ == "__main__":
    unittest.main()
