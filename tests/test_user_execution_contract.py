from __future__ import annotations

import hashlib
import json
import io
import importlib.util
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest import mock

import openpyxl
import yaml

from tests.current_receipt_fixture import (
    file_hash, instantiate_stage, replace_config, run_python_stage,
)
from stage_inputs import capture_roles, member_digest

ROOT = Path(__file__).resolve().parents[1]
FALSE_FLAGS = (
    "allow_reduced_data", "allow_coarser_grid", "allow_shorter_horizon",
    "allow_fewer_repetitions", "allow_relaxed_tolerance",
    "allow_silent_solver_fallback",
)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


CODE = load_module("validate_code_delivery", ROOT / "scripts" / "validate_code_delivery.py")
RECEIPT = load_module("validate_user_execution", ROOT / "scripts" / "validate_user_execution.py")
ARTIFACTS = load_module("user_execution_artifacts", ROOT / "scripts" / "artifact_fingerprint.py")


class UserExecutionContractTests(unittest.TestCase):
    def make_project(self, root: Path) -> Path:
        (root / "state").mkdir()
        data = root / "data.csv"
        data.write_text("value\n1\n", encoding="utf-8")
        folder = root / "问题一求解"
        folder.mkdir()
        code, _, self.code_dependencies = instantiate_stage(
            root, ROOT / "tests/fixtures/current_control_stage.py", "问题一求解/问题一求解.py")
        config = self.config("primary", "问题一求解结果.xlsx")
        observed = capture_roles(config["input_roles"], {"samples": data})
        self.data_hash = member_digest(observed.trusted_members, semantic=True)
        self.write_code(code, config)
        state = {
            "project": {"competition": "test", "problem": "A", "current_phase": "solve_validate", "evidence_format": "2.0.0"},
            "execution": {"solver_backend": "python",
                          "solver_backend_selection_reason": "全题维护微例及用户执行环境已审视"},
            "data": {"active_source_mode": "raw", "sources": [{"name": "samples", "path": "data.csv", "role": "raw"}]},
            "preprocessing": {
                "decision": "not_needed", "level": "none", "status": "not_applicable",
                "evidence": ["fixture raw data is directly usable"], "operations": [],
                "forbidden_operations": [], "downstream_data_source": "raw",
                "quality_status": "not_applicable",
            },
            "requirements": {"total": 0, "completed": [], "pending": []}, "decisions": {},
            "subproblems": {"Q1": {"status": "designed", "selected_model": "m", "capabilities": {},
                "result_quality_status": "pending", "result_analysis_status": "pending",
                "framework_section": "Q1", "result_summary_status": "pending"}},
            "variables": {"locked": [], "source": {}},
            "paper_framework": {"path": "模型论文框架.md", "version": "v0.8-project-memory", "sync_status": "current",
                "last_sync_scope": "design", "proposition_default_budget": 4, "proposition_count": 0,
                "proposition_status": "not_assessed", "propositions": []},
            "artifacts": {"code": [], "results": [], "figures": [], "papers": []},
            "risks": [], "next_gate": {"module": "solve_validate", "condition": "code"},
        }
        self.write_state(root, state)
        return code

    def config(self, stage: str, workbook: str) -> dict:
        config = {
            "execution_owner": "user", "execution_profile": "full_fidelity", "stage": stage,
            "problem_name": "问题一", "solver": "test", "random_seed": 2026, "tolerance": 1e-8,
            "iteration_or_time_limit": "all rows", "expected_workbook": "问题一求解/" + workbook,
            "solver_backend": "python", "run_receipt_protocol_version": "2.0.0",
            "input_roles": [{"role": "samples", "kind": "raw", "format": "csv",
                             "fields": [{"name": "value", "type": "number", "unit": "1"}]}],
            "code_dependencies": getattr(self, "code_dependencies", []),
            **{flag: False for flag in FALSE_FLAGS},
        }
        if stage == "analysis":
            config["primary_workbook"] = "问题一求解/问题一求解结果.xlsx"
            config["primary_workbook_sha256"] = getattr(self, "primary_workbook_sha", "b" * 64)
            if getattr(self, "analysis_experiments", None):
                config["ordinary_experiments"] = self.analysis_experiments
        return config

    def write_code(self, path: Path, config: dict, marker: int = 0) -> None:
        source = (ROOT / "tests/fixtures/current_control_stage.py").read_text(encoding="utf-8")
        source = replace_config(source, config).replace("SOURCE_MARKER = 0", f"SOURCE_MARKER = {marker}")
        path.write_text(source, encoding="utf-8", newline="\n")

    def write_state(self, root: Path, state: dict) -> None:
        (root / "state" / "project_state.yaml").write_text(
            yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n"
        )

    def read_state(self, root: Path) -> dict:
        return yaml.safe_load((root / "state" / "project_state.yaml").read_text(encoding="utf-8"))

    def make_primary_workbook(self, root: Path, code: Path, data_hash: str | None = None) -> Path:
        candidate = run_python_stage(root, code, {"samples": "data.csv"})
        if data_hash is not None:
            book = openpyxl.load_workbook(candidate)
            try:
                for row in book["运行配置"]:
                    if row[0].value == "data_sha256":
                        row[1].value = data_hash
                book.save(candidate)
            finally:
                book.close()
        return candidate

    def make_analysis_workbook(self, root: Path, code: Path) -> Path:
        return run_python_stage(root, code, {"samples": "data.csv"})

    def accept_workbook(self, root: Path, candidate: Path, state: dict | None = None) -> list[str]:
        if state is not None:
            self.write_state(root, state)
        issues = RECEIPT.promote_candidate(root, candidate, write=True)
        saved = self.read_state(root)
        if state is not None:
            def reload_into(current, persisted):
                for key in set(current) - set(persisted):
                    del current[key]
                for key, value in persisted.items():
                    if isinstance(value, dict) and isinstance(current.get(key), dict):
                        reload_into(current[key], value)
                    else:
                        current[key] = value
            reload_into(state, saved)
        return issues

    def accept_primary(self, root: Path, code: Path) -> dict:
        issues, config = CODE.validate_script(root, code, "primary")
        self.assertEqual(issues, [])
        CODE.update_state(root, config, code)
        workbook = self.make_primary_workbook(root, code)
        self.assertEqual(self.accept_workbook(root, workbook), [])
        state = self.read_state(root)
        self.primary_workbook_sha = file_hash(root / state["subproblems"]["Q1"]["solution_workbook"])
        return state

    @staticmethod
    def ordinary_experiments(methods):
        fixtures = (("参数敏感性", "sensitivity-a", "参数扰动是否改变方案排序", "方案A"),
                    ("场景压力测试", "stress-a", "需求升高时能否执行", "需求增加可行"))
        return [{"id": identifier, "method": method, "target": target, "claim": claim}
                for method, identifier, target, claim in fixtures if method in methods]

    def make_analysis_code(self, root: Path, marker: int = 0, *, experiments=None) -> Path:
        methods = self.read_state(root)["subproblems"]["Q1"].get("analysis_methods", ())
        self.analysis_experiments = self.ordinary_experiments(methods) if experiments is None else experiments
        code = root / "问题一求解" / "问题一结果深化分析.py"
        self.write_code(code, self.config("analysis", "问题一结果深化分析.xlsx"), marker)
        return code

    def activate_analysis(self, root: Path) -> None:
        state = self.read_state(root)
        state["subproblems"]["Q1"].update(
            result_analysis_requirement_reason="Current answer has a material parameter risk",
            analysis_methods=["参数敏感性"],
        )
        self.write_state(root, state)

    def test_code_delivery_does_not_mark_solved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            issues, config = CODE.validate_script(root, code, "primary")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, code)
            state = self.read_state(root)
            self.assertEqual(state["subproblems"]["Q1"]["status"], "designed")
            self.assertEqual(state["subproblems"]["Q1"]["primary_execution_status"], "awaiting_user_execution")
            self.assertEqual(state["subproblems"]["Q1"]["data_hash"], self.data_hash)

    def test_reduced_flag_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            text = code.read_text(encoding="utf-8").replace("'allow_reduced_data': False", "'allow_reduced_data': True")
            code.write_text(text, encoding="utf-8")
            issues, _ = CODE.validate_script(root, code, "primary")
            self.assertTrue(any("allow_reduced_data" in item for item in issues))

    def test_retired_primary_quality_marker_is_rejected_in_both_stages(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.make_project(root)
            for stage, filename in (("primary", "问题一求解.py"), ("analysis", "问题一结果深化分析.py")):
                with self.subTest(stage=stage):
                    config = self.config(stage, filename.removesuffix(".py") + ".xlsx")
                    config["primary_quality_protocol_version"] = "1.0.0"
                    code = root / "问题一求解" / filename
                    self.write_code(code, config)
                    before = (root / "state/project_state.yaml").read_bytes()
                    issues, _ = CODE.validate_script(root, code, stage)
                    self.assertTrue(any("primary_quality_protocol_version" in item for item in issues), issues)
                    self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)

    def test_primary_workbook_acceptance_marks_solved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            state = self.accept_primary(root, code)
            self.assertEqual(state["subproblems"]["Q1"]["status"], "solved")
            self.assertEqual(state["subproblems"]["Q1"]["result_quality_status"], "passed")

    def test_current_primary_receipt_rejects_an_unresolved_verification_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            code = self.make_project(root)
            _, config = CODE.validate_script(root, code, "primary")
            CODE.update_state(root, config, code)
            workbook = self.make_primary_workbook(root, code)
            for marker in (None, '="PQ-Q1-01"'):
                with self.subTest(marker=marker):
                    book = openpyxl.load_workbook(workbook)
                    book["主结果质量门"]["A2"] = marker
                    book.save(workbook)
                    book.close()
                    state = self.read_state(root)
                    before = (root / "state/project_state.yaml").read_bytes()
                    issues = self.accept_workbook(root, workbook)
                    self.assertTrue(any("主结果质量门" in issue for issue in issues), issues)
                    self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
                    self.assertEqual(self.read_state(root), state)
                    self.assertNotIn("solution_workbook", state["subproblems"]["Q1"].get("validated_artifact_hashes", {}))

    def test_primary_receipt_qualifies_typed_metric_observations_and_interval_endpoints(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            code = self.make_project(root)
            issues, config = CODE.validate_script(root, code, "primary")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, code)
            workbook = self.make_primary_workbook(root, code)
            baseline = workbook.read_bytes()
            optional = ["夜间湿度", None, None, False, "夜间传感器停机"]
            for metrics, interval, accepted in (
                (None, None, False), ([["必答", None]], None, False),
                ([["必答", "Infinity"]], None, False), ([["必答", True]], None, False),
                ([["必答", 0], optional], None, True), ([optional], None, False),
                ([["约束激活", False, "逻辑"]], None, True), ([["推荐班次", "夜班", "文本"]], None, True),
                ([["目标", 1]], (0, 1), True), ([["目标", 1]], (-2, -1), True),
                ([["目标", 1]], (0, 0), True), ([["目标", 1]], (100, -100), False),
                ([["目标", 1]], (0, None), False), ([["目标", 1]], (None, 1), False),
            ):
                with self.subTest(metrics=metrics, interval=interval):
                    workbook.write_bytes(baseline)
                    state = self.read_state(root)
                    entry = state["subproblems"]["Q1"]
                    book = openpyxl.load_workbook(workbook)
                    del book["核心指标"]
                    if metrics is not None:
                        sheet = book.create_sheet("核心指标")
                        sheet.append(["指标", "数值", "值类型", "是否必需", "缺失原因"])
                        for row in metrics:
                            sheet.append(row)
                    if interval is not None:
                        gate = book["主结果质量门"]
                        gate["H2"], gate["B2"], gate["D2"] = "不确定性区间", "区间检查", "见不确定性区间"
                        sheet = book.create_sheet("不确定性区间")
                        sheet.append(["指标", "下界", "上界", "置信水平"])
                        sheet.append(["已批准的预测", *interval, 0.95])
                        entry["capabilities"] = {"requires_uncertainty_quantification": True}
                    book.save(workbook)
                    book.close()
                    before_state = deepcopy(state)
                    issues = self.accept_workbook(root, workbook, state)
                    self.assertEqual(not issues, accepted, issues)
                    if accepted:
                        self.assertEqual(entry["status"], "solved")
                        self.assertEqual(entry["primary_execution_status"], "accepted")
                        self.assertEqual(entry["validated_artifact_hashes"]["solution_workbook"], file_hash(workbook))
                    else:
                        self.assertEqual(state, before_state)

    def test_primary_schema_failures_never_acquire_validated_workbook_hash(self):
        for missing in ("核心指标", "数据审计", None):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                code = self.make_project(root)
                _, config = CODE.validate_script(root, code, "primary")
                CODE.update_state(root, config, code)
                workbook = self.make_primary_workbook(root, code)
                book = openpyxl.load_workbook(workbook)
                if missing:
                    del book[missing]
                else:
                    quality = book["主结果质量门"]
                    quality.delete_rows(2)
                    quality.append(["PQ-Q1-01", "均衡", True, "rows", "<=", 1e-6, 0,
                                    "均衡残差", "locked_model_tolerance"])
                    evidence = book.create_sheet("均衡残差")
                    evidence.append(["主体或均衡", "残差", "容差", "是否满足", "残差 "])
                    evidence.append(["单主体", 0.01, 1e-6, True, 0])
                book.save(workbook)
                book.close()
                state = self.read_state(root)
                if missing is None:
                    state["subproblems"]["Q1"]["capabilities"] = {"requires_equilibrium_residual": True}
                issues = self.accept_workbook(root, workbook, state)
                self.assertTrue(any("结构Schema" in issue for issue in issues), issues)
                entry = state["subproblems"]["Q1"]
                self.assertEqual(entry["primary_execution_status"], "awaiting_user_execution")
                self.assertEqual(entry["result_quality_status"], "pending")
                self.assertNotIn("solution_workbook", entry.get("validated_artifact_hashes", {}))

    def test_analysis_structure_failure_does_not_become_accepted_or_core_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            primary = self.make_project(root)
            self.accept_primary(root, primary)
            self.activate_analysis(root)
            analysis = self.make_analysis_code(root)
            _, config = CODE.validate_script(root, analysis, "analysis")
            CODE.update_state(root, config, analysis)
            workbook = self.make_analysis_workbook(root, analysis)
            book = openpyxl.load_workbook(workbook)
            book["分析设计"].cell(1, 1, "旧风险字段")
            book.save(workbook)
            book.close()
            state = self.read_state(root)
            primary_hash = state["subproblems"]["Q1"]["validated_artifact_hashes"]["solution_workbook"]
            issues = self.accept_workbook(root, workbook, state)
            entry = state["subproblems"]["Q1"]
            self.assertTrue(any("结构Schema" in issue for issue in issues), issues)
            self.assertEqual(entry["analysis_execution_status"], "awaiting_user_execution")
            self.assertEqual(entry["result_analysis_status"], "pending")
            self.assertNotIn("result_analysis_workbook", entry["validated_artifact_hashes"])
            self.assertEqual(entry["validated_artifact_hashes"]["solution_workbook"], primary_hash)
            self.assertEqual(entry["primary_execution_status"], "accepted")

    @staticmethod
    def add_pressure_evidence(book, record=("stress", "增加需求", 0, False)):
        sheet = book.create_sheet("场景压力测试")
        sheet.append(["场景", "变化条件", "结果指标", "是否可行", "检验ID", "观测状态"])
        sheet.append([*record, "stress-a", "completed"])

    def prepare_ordinary_analysis(self, root: Path, methods: list[str]) -> Path:
        primary = self.make_project(root)
        self.accept_primary(root, primary)
        self.activate_analysis(root)
        state = self.read_state(root)
        state["subproblems"]["Q1"]["analysis_methods"] = methods
        self.write_state(root, state)
        analysis = self.make_analysis_code(root)
        issues, config = CODE.validate_script(root, analysis, "analysis")
        self.assertEqual(issues, [])
        CODE.update_state(root, config, analysis)
        return self.make_analysis_workbook(root, analysis)

    def test_each_registered_ordinary_method_requires_substantive_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            workbook = self.prepare_ordinary_analysis(root, ["参数敏感性", "场景压力测试"])
            original = workbook.read_bytes()
            cases = (
                ("missing", None, True, False),
                ("placeholder", ("stress", " ", 0, False), True, False),
                ("missing_with_negative_summary", None, False, False),
                ("observed_zero_and_false", ("stress", "增加需求", 0, False), True, True),
            )
            for case, record, maintained, complete in cases:
                with self.subTest(case=case):
                    workbook.write_bytes(original)
                    book = openpyxl.load_workbook(workbook)
                    try:
                        book["结论稳定性汇总"]["D2"] = maintained
                        book["结论稳定性汇总"]["F2"] = "support" if maintained else "reject"
                        if record is not None:
                            self.add_pressure_evidence(book, record)
                        book.save(workbook)
                    finally:
                        book.close()
                    state = self.read_state(root)
                    state["project"]["current_phase"] = "result_analysis"
                    self.assertEqual(state["project"]["evidence_format"], "2.0.0")
                    issues = self.accept_workbook(root, workbook, state)
                    entry = state["subproblems"]["Q1"]
                    if complete:
                        self.assertEqual(issues, [], issues)
                        self.assertEqual(entry["analysis_execution_status"], "accepted")
                    else:
                        self.assertTrue(any("场景压力测试" in issue for issue in issues), issues)
                        self.assertEqual(entry["analysis_execution_status"], "awaiting_user_execution")
                        self.assertEqual(entry["result_analysis_status"], "pending")
                        self.assertNotIn("result_analysis_workbook", entry["validated_artifact_hashes"])
                    self.assertEqual(entry["primary_execution_status"], "accepted")
                    self.assertEqual(entry["validated_artifact_hashes"]["solution_workbook"],
                                     self.primary_workbook_sha)
                    self.assertNotIn("solution_workbook", entry.get("stale_layers", []))

    def test_returned_experiments_are_reconstructed_from_the_delivered_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            primary = self.make_project(root)
            self.accept_primary(root, primary)
            self.activate_analysis(root)
            first, = self.ordinary_experiments(["参数敏感性"])
            second = {**first, "id": "sensitivity-b", "target": "补贴退出后方案是否可行", "claim": "无补贴时仍可行"}
            optional = {**first, "id": "explore-c", "required": False}
            source = self.make_analysis_code(root, experiments=[first, second, optional])
            issues, config = CODE.validate_script(root, source, "analysis")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, source)
            workbook = self.make_analysis_workbook(root, source)
            book = openpyxl.load_workbook(workbook)
            # Multiple observations do not replace a distinct required experiment.
            book["参数敏感性"].append(["p", 0, 1, False, first["id"], "completed"])
            book["参数敏感性"]["F4"] = "technical_failure"
            book["结论稳定性汇总"]["F4"] = None
            book["结论稳定性汇总"]["D4"] = None
            book.save(workbook)
            book.close()
            state = self.read_state(root)
            self.assertEqual(self.accept_workbook(root, workbook, state), [])
            accepted = state["subproblems"]["Q1"]["validated_artifact_hashes"]["result_analysis_workbook"]
            original = workbook.read_bytes()
            for case in ("deleted", "missing_disposition", "technical_failure", "receipt_identity_removed"):
                with self.subTest(case=case):
                    workbook.write_bytes(original)
                    book = openpyxl.load_workbook(workbook)
                    if case == "deleted":
                        for name in ("分析设计", "参数敏感性", "结论稳定性汇总"):
                            book[name].delete_rows(3)
                    elif case == "missing_disposition":
                        book["结论稳定性汇总"]["F3"] = None
                    elif case == "technical_failure":
                        book["参数敏感性"]["F3"] = "technical_failure"
                    else:
                        runtime = book["运行配置"]
                        for row in runtime.iter_rows():
                            if row[0].value == "input_members":
                                runtime.delete_rows(row[0].row)
                                break
                    book.save(workbook)
                    book.close()
                    self.assertNotEqual(hashlib.sha256(workbook.read_bytes()).hexdigest(), accepted)
                    issues = self.accept_workbook(root, workbook, state)
                    expected = "input_members" if case == "receipt_identity_removed" else second["id"]
                    self.assertTrue(any(expected in issue for issue in issues), issues)
                    self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")
                    self.assertEqual(state["subproblems"]["Q1"]["primary_execution_status"], "accepted")
                    self.assertEqual(state["subproblems"]["Q1"]["validated_artifact_hashes"]["result_analysis_workbook"], accepted)

    def test_posthoc_unadjudicated_row_cannot_pass_or_reject_a_frozen_claim(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            workbook = self.prepare_ordinary_analysis(root, ["参数敏感性"])
            original = workbook.read_bytes()
            for identifier, disposition, expected in (
                ("posthoc", None, "accepted"), (None, None, "accepted"),
                ("posthoc", "support", "rejected"), ("posthoc", "reject", "rejected"),
            ):
                with self.subTest(identifier=identifier, disposition=disposition):
                    workbook.write_bytes(original)
                    book = openpyxl.load_workbook(workbook)
                    book["结论稳定性汇总"].append([
                        "事后探索", "参数敏感性", "未确定范围", disposition == "support",
                        identifier, disposition, "参数敏感性",
                    ])
                    book.save(workbook)
                    book.close()
                    state = self.read_state(root)
                    before_state = deepcopy(state)
                    issues = self.accept_workbook(root, workbook, state)
                    self.assertNotIn("存在核心结论未保持", issues)
                    self.assertEqual(state["subproblems"]["Q1"]["primary_execution_status"], "accepted")
                    if expected == "rejected":
                        self.assertTrue(any("posthoc" in issue for issue in issues), issues)
                        self.assertEqual(state, before_state)
                    else:
                        self.assertEqual(issues, [])
                        self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")
            book = openpyxl.load_workbook(workbook)
            summary = book["结论稳定性汇总"]
            summary.delete_rows(2)
            summary["F2"] = None
            book.save(workbook)
            book.close()
            self.assertEqual(RECEIPT.analysis_passed(workbook, ordinary_experiments=self.analysis_experiments)[:2],
                             (False, "failed"))
            state = self.read_state(root)
            issues = self.accept_workbook(root, workbook, state)
            self.assertTrue(any("sensitivity-a" in issue for issue in issues), issues)
            self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")

    def test_optional_observations_only_overturn_the_same_frozen_required_claim(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.accept_primary(root, self.make_project(root))
            self.activate_analysis(root)
            required, = self.ordinary_experiments(["参数敏感性"])
            corroboration = {**required, "id": "second-check", "required": False}
            side_claim = {**corroboration, "id": "extra-scenario", "claim": required["claim"] + "（扩展场景）"}
            plan = [required, corroboration, side_claim]
            source = self.make_analysis_code(root, experiments=plan)
            issues, config = CODE.validate_script(root, source, "analysis")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, source)
            workbook = self.make_analysis_workbook(root, source)
            original = workbook.read_bytes()
            baseline_state = self.read_state(root)
            official = root / config["expected_workbook"]
            for label, summary_edits, failed_observation, expected in (
                ("side supports", {}, None, "accepted"),
                ("side modifies", {"D4": False, "F4": "modify"}, None, "accepted"),
                ("side rejects", {"D4": False, "F4": "reject"}, None, "accepted"),
                ("shared claim rejected", {"D3": False, "F3": "reject"}, None, "redo_required"),
                ("required claim rejected", {"D2": False, "F2": "reject"}, None, "redo_required"),
                ("failed attempt", {"D3": False, "F3": None}, "F3", "accepted"),
                ("side lacks evidence", {"D4": False, "F4": "reject"}, "F4", "rejected"),
                ("required evidence missing", {"D3": False, "F3": "reject"}, "F2", "rejected"),
                ("summary substitutes claim", {"A4": required["claim"], "D4": False, "F4": "reject"}, None, "rejected"),
            ):
                with self.subTest(label=label):
                    self.write_state(root, deepcopy(baseline_state))
                    official.unlink(missing_ok=True)
                    book = openpyxl.load_workbook(io.BytesIO(original))
                    for cell, value in summary_edits.items():
                        book["结论稳定性汇总"][cell] = value
                    if failed_observation:
                        book["参数敏感性"][failed_observation] = "technical_failure"
                    book.save(workbook)
                    book.close()
                    before = workbook.read_bytes()
                    state = self.read_state(root)
                    issues = self.accept_workbook(root, workbook, state)
                    entry = state["subproblems"]["Q1"]
                    self.assertEqual(entry["analysis_execution_status"],
                                     "awaiting_user_execution" if expected == "rejected" else expected, issues)
                    self.assertEqual("存在核心结论未保持" in issues, expected == "redo_required")
                    self.assertEqual(entry["primary_execution_status"],
                                     "pending" if expected == "redo_required" else "accepted")
                    self.assertEqual(file_hash(root / entry["solution_workbook"]), self.primary_workbook_sha)
                    self.assertEqual(workbook.read_bytes(), before)

            self.write_state(root, deepcopy(baseline_state))
            official.unlink(missing_ok=True)
            book = openpyxl.load_workbook(io.BytesIO(original))
            book["结论稳定性汇总"].delete_rows(2)
            book.save(workbook)
            book.close()
            self.assertEqual(RECEIPT.analysis_passed(workbook, ordinary_experiments=plan)[:2], (False, "failed"))
            state = self.read_state(root)
            issues = self.accept_workbook(root, workbook, state)
            self.assertTrue(any(required["id"] in issue for issue in issues), issues)
            self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "awaiting_user_execution")

    def test_missing_source_cannot_turn_an_optional_failure_into_core_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.accept_primary(root, self.make_project(root))
            self.activate_analysis(root)
            first, = self.ordinary_experiments(["参数敏感性"])
            optional = {**first, "id": "explore", "required": False}
            source = self.make_analysis_code(root, experiments=[first, optional])
            issues, config = CODE.validate_script(root, source, "analysis")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, source)
            book_path = self.make_analysis_workbook(root, source)
            book = openpyxl.load_workbook(book_path)
            book["参数敏感性"]["F3"] = "technical_failure"
            book["结论稳定性汇总"]["D3"] = False
            book["结论稳定性汇总"]["F3"] = None
            book.save(book_path)
            book.close()
            state = self.read_state(root)
            self.assertEqual(self.accept_workbook(root, book_path, state), [])
            before = yaml.safe_dump(state, allow_unicode=True)
            source.unlink()
            issues = self.accept_workbook(root, book_path, state)
            self.assertTrue(any("无法判定主张处置" in issue for issue in issues), issues)
            self.assertNotIn("存在核心结论未保持", issues)
            self.assertEqual(yaml.safe_dump(state, allow_unicode=True), before)

    def test_static_delivery_rejects_omitted_plan_duplicate_id_and_caller_substitution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.accept_primary(root, self.make_project(root))
            self.activate_analysis(root)
            row, = self.ordinary_experiments(["参数敏感性"])
            before = (root / "state/project_state.yaml").read_bytes()
            for rows, diagnostic in (([], "冻结实验"), ([row, row], "重复检验ID")):
                source = self.make_analysis_code(root, experiments=rows)
                issues, config = CODE.validate_script(root, source, "analysis")
                self.assertTrue(any(diagnostic in issue for issue in issues), issues)
                with self.assertRaisesRegex(ValueError, diagnostic):
                    CODE.update_state(root, config, source)
            source = self.make_analysis_code(root, experiments=[row])
            _, config = CODE.validate_script(root, source, "analysis")
            config.pop("ordinary_experiments")
            with self.assertRaisesRegex(ValueError, "源码配置不一致"):
                CODE.update_state(root, config, source)
            source.write_text(source.read_text(encoding="utf-8")
                              + "\nRUN_CONFIG['ordinary_experiments'].append({'id': 'late'})\n", encoding="utf-8")
            issues, _ = CODE.validate_script(root, source, "analysis")
            self.assertTrue(any("动态修改" in issue for issue in issues), issues)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)

    def test_python_and_matlab_returned_plan_is_bound_to_the_exact_source_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            plan = self.ordinary_experiments(["参数敏感性", "场景压力测试"])
            for ext, backend in (("py", "python"), ("m", "matlab")):
                with self.subTest(backend=backend):
                    source = root / ("q1_analysis." + ext)
                    config = {"stage": "analysis", "solver_backend": backend, "run_receipt_protocol_version": "2.0.0",
                              "code_dependencies": [], "input_roles": [{"role": "samples", "kind": "raw", "format": "bytes"}],
                              "ordinary_experiments": plan}
                    body = ("RUN_CONFIG = " + repr(config) if backend == "python" else
                            "function q1_analysis()\nRUN_CONFIG = jsondecode('" +
                            json.dumps(config, ensure_ascii=False) + "');\nend")
                    source.write_text(body, encoding="utf-8")
                    entry = {"result_analysis_code": source.name, "analysis_code_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
                    state = {"project": {"evidence_format": "2.0.0"}}
                    recovered, issues = RECEIPT.delivered_stage_config(root, state, entry, "analysis")
                    self.assertEqual(issues, [])
                    self.assertEqual(recovered["ordinary_experiments"], plan)
                    source.write_text(body.replace("stress-a", "other"), encoding="utf-8")
                    recovered, issues = RECEIPT.delivered_stage_config(root, state, entry, "analysis")
                    self.assertIsNone(recovered)
                    self.assertTrue(any("SHA-256" in detail for detail in issues))

    def test_padded_registered_method_requires_the_source_plan_at_every_entry(self):
        from project_snapshot import _validate_workbook

        schema = yaml.safe_load((ROOT / "core/workbook_schema.yaml").read_bytes())
        for method in (" 参数敏感性 ", " parameter_sensitivity "):
            with self.subTest(method=method), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                # A previously delivered source without an ordinary method had no experiment list.
                workbook = self.prepare_ordinary_analysis(root, ["历史自定义"])
                state = self.read_state(root)
                entry = state["subproblems"]["Q1"]
                entry["analysis_methods"] = [method]
                self.write_state(root, state)
                source = root / entry["result_analysis_code"]

                issues, config = CODE.validate_script(root, source, "analysis")
                self.assertTrue(any("冻结实验" in issue for issue in issues), issues)
                with self.assertRaisesRegex(ValueError, "冻结实验"):
                    CODE.update_state(root, config, source)
                snapshot = _validate_workbook(workbook, "result_analysis", schema, entry, project_root=root)
                self.assertTrue(any("冻结实验" in issue for issue in snapshot), snapshot)
                issues = self.accept_workbook(root, workbook, state)
                self.assertTrue(any("冻结实验" in issue for issue in issues), issues)
                self.assertEqual(entry["analysis_execution_status"], "awaiting_user_execution")
                self.assertEqual(entry["primary_execution_status"], "accepted")

                source = self.make_analysis_code(root, experiments=self.ordinary_experiments(["参数敏感性"]))
                issues, config = CODE.validate_script(root, source, "analysis")
                self.assertEqual(issues, [])
                CODE.update_state(root, config, source)
                workbook = self.make_analysis_workbook(root, source)
                state = self.read_state(root)
                entry = state["subproblems"]["Q1"]
                self.assertEqual(_validate_workbook(workbook, "result_analysis", schema, entry, project_root=root), [])
                self.assertEqual(self.accept_workbook(root, workbook, state), [])
                self.assertEqual(entry["analysis_execution_status"], "accepted")

    def test_unknown_legacy_analysis_method_does_not_invent_a_required_sheet(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            workbook = self.prepare_ordinary_analysis(root, ["历史项目自定义分析名称"])
            state = self.read_state(root)
            issues = self.accept_workbook(root, workbook, state)
            self.assertEqual(issues, [], issues)
            self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")

    def test_unversioned_analysis_is_rejected_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            candidate = self.prepare_ordinary_analysis(root, ["参数敏感性"])
            self.assertEqual(self.accept_workbook(root, candidate), [])
            state = self.read_state(root)
            state["project"].pop("evidence_format")
            entry = state["subproblems"]["Q1"]
            official = root / entry["result_analysis_workbook"]
            code = root / entry["result_analysis_code"]
            config = CODE.STAGE_CODE.parse_stage_config(code)[1]
            config.pop("run_receipt_protocol_version")
            self.write_code(code, config)
            self.write_state(root, state)
            before = {path.relative_to(root).as_posix(): path.read_bytes()
                      for path in root.rglob("*") if path.is_file()}
            self.assertTrue(any("evidence_format" in issue
                                for issue in RECEIPT.validate_one(root, official, state, False)))
            with self.assertRaisesRegex(RECEIPT.PROJECT_TX.ProjectFormatError, "evidence_format|当前版本"):
                RECEIPT.promote_candidate(root, candidate, write=True)
            self.assertEqual({path.relative_to(root).as_posix(): path.read_bytes()
                              for path in root.rglob("*") if path.is_file()}, before)

    def test_malformed_summary_is_failed_evidence_without_a_core_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            workbook = self.prepare_ordinary_analysis(root, ["参数敏感性"])
            for value in (None, "未核对"):
                with self.subTest(value=value):
                    book = openpyxl.load_workbook(workbook)
                    try:
                        book["结论稳定性汇总"]["D2"] = value
                        book.save(workbook)
                    finally:
                        book.close()
                    state = self.read_state(root)
                    state["project"]["current_phase"] = "result_analysis"
                    self.assertEqual(state["project"]["evidence_format"], "2.0.0")
                    issues = self.accept_workbook(root, workbook, state)
                    self.assertTrue(any("是否保持" in issue for issue in issues), issues)
                    self.assertNotIn("存在核心结论未保持", issues)
                    entry = state["subproblems"]["Q1"]
                    self.assertEqual(entry["analysis_execution_status"], "awaiting_user_execution")
                    self.assertEqual(entry["result_analysis_status"], "pending")
                    self.assertEqual(entry["primary_execution_status"], "accepted")
                    self.assertEqual(state["project"]["current_phase"], "result_analysis")
                    self.assertNotIn("solution_workbook", entry.get("stale_layers", []))

    def test_accepted_analysis_rechecks_new_required_coverage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            candidate = self.prepare_ordinary_analysis(root, ["参数敏感性"])
            self.assertEqual(self.accept_workbook(root, candidate), [])
            state = self.read_state(root)
            entry = state["subproblems"]["Q1"]
            official = root / entry["result_analysis_workbook"]
            accepted = entry["validated_artifact_hashes"]["result_analysis_workbook"]
            self.assertEqual(RECEIPT.validate_one(root, official, state, False), [])
            entry["analysis_methods"].append("场景压力测试")
            self.write_state(root, state)
            before = (root / "state/project_state.yaml").read_bytes()
            issues = RECEIPT.validate_one(root, official, state, False)
            self.assertTrue(any("场景压力测试" in issue for issue in issues), issues)
            self.assertEqual(file_hash(official), accepted)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
            observed_only = self.read_state(root)
            del observed_only["subproblems"]["Q1"]["validated_artifact_hashes"]["result_analysis_workbook"]
            issues = RECEIPT.validate_one(root, official, observed_only, False)
            self.assertTrue(any("已验收摘要" in issue for issue in issues), issues)
            book = openpyxl.load_workbook(candidate)
            book["参数敏感性"]["D2"] = 3.0
            book.save(candidate)
            book.close()
            issues = self.accept_workbook(root, candidate)
            self.assertTrue(any("场景压力测试" in issue for issue in issues), issues)
            self.assertEqual(file_hash(official), accepted)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)

    def test_malformed_capability_context_returns_issues_without_qualification(self):
        for field in ("capabilities",):
            for invalid in ([], ["unexpected"], "unexpected"):
                with self.subTest(field=field, invalid=invalid), tempfile.TemporaryDirectory() as temp:
                    root = Path(temp).resolve()
                    code = self.make_project(root)
                    _, config = CODE.validate_script(root, code, "primary")
                    CODE.update_state(root, config, code)
                    workbook = self.make_primary_workbook(root, code)
                    state = self.read_state(root)
                    entry = state["subproblems"]["Q1"]
                    entry[field] = invalid
                    issues = self.accept_workbook(root, workbook, state)
                    self.assertTrue(any(field in issue and "Schema" in issue for issue in issues), issues)
                    self.assertNotEqual(entry["primary_execution_status"], "accepted")
                    self.assertNotIn("solution_workbook", entry.get("validated_artifact_hashes", {}))

    def test_retired_or_malformed_question_context_is_rejected_before_qualification(self):
        cases = (
            ("problem_types", None, "problem_types"),
            ("problem_types", {}, "problem_types"),
            ("model_hash", None, "model_hash"),
            ("validation_status", "passed", "validation_status"),
            ("classification", [], "classification"),
            ("classification", {"capabilities": {}}, "classification.capabilities"),
            ("classification", {"legacy_task_packs": []}, "classification.legacy_task_packs"),
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            issues, config = CODE.validate_script(root, code, "primary")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, code)
            workbook = self.make_primary_workbook(root, code)
            captured = workbook.read_bytes()
            baseline = self.read_state(root)
            for field, invalid, diagnostic in cases:
                with self.subTest(field=field, value=invalid):
                    state = deepcopy(baseline)
                    entry = state["subproblems"]["Q1"]
                    entry[field] = invalid
                    self.write_state(root, state)
                    before = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
                    observed = {"project": {}, "skill": {}}
                    issues, context_valid = RECEIPT._workbook_schema_issues(
                        captured, entry, "primary", observed, require_ordinary_method_coverage=False,
                    )
                    self.assertFalse(context_valid)
                    self.assertTrue(any(diagnostic in issue for issue in issues), issues)
                    self.assertIn("core/workbook_schema.yaml", observed["skill"])
                    issues = RECEIPT.validate_one(root, workbook, state, False)
                    self.assertTrue(any(f"subproblems.Q1.{diagnostic}" in issue for issue in issues), issues)
                    issues, _ = CODE.validate_script(root, code, "primary")
                    self.assertTrue(any(diagnostic in issue for issue in issues), issues)
                    with self.assertRaises(RECEIPT.ARTIFACT_IDENTITY.ArtifactIdentityError):
                        RECEIPT.promote_candidate(root, workbook, write=True)
                    with self.assertRaises(CODE.ARTIFACT_IDENTITY.ArtifactIdentityError):
                        CODE.update_state(root, config, code)
                    self.assertEqual({path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}, before)
                    self.assertNotEqual(entry["primary_execution_status"], "accepted")
                    self.assertNotIn("solution_workbook", entry.get("validated_artifact_hashes", {}))

    def test_active_comparison_retains_budget_before_unbounded_candidate_read(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            _, config = CODE.validate_script(root, code, "primary")
            CODE.update_state(root, config, code)
            workbook = self.make_primary_workbook(root, code)
            with workbook.open("r+b") as handle:
                handle.truncate(32 * 1024 * 1024 + 1)
            state = self.read_state(root)
            state["subproblems"]["Q1"]["analysis_comparison"] = {"protocol_version": "1.0.0"}
            read_bytes = Path.read_bytes
            def forbid_unbounded_candidate(path):
                if path.resolve() == workbook.resolve():
                    raise AssertionError("unbounded candidate read")
                return read_bytes(path)
            with mock.patch.object(Path, "read_bytes", forbid_unbounded_candidate):
                with self.assertRaisesRegex(ValueError, "读取上限|byte budget"):
                    self.accept_workbook(root, workbook, state)
            self.assertNotEqual(state["subproblems"]["Q1"]["primary_execution_status"], "accepted")

    def test_primary_recomputed_threshold_is_required_even_with_close_reported_actual(self):
        for threshold, reported, expected in ((1e-12, 9e-13, False), (1e-9, 1.5e-12, True)):
            with self.subTest(threshold=threshold), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                code = self.make_project(root)
                _, config = CODE.validate_script(root, code, "primary")
                CODE.update_state(root, config, code)
                workbook = self.make_primary_workbook(root, code)
                book = openpyxl.load_workbook(workbook)
                book["主结果质量门"].delete_rows(2)
                book["主结果质量门"].append([
                    "PQ-Q1-01", "均衡", True, "重算残差", "<=", threshold,
                    reported, "均衡残差", "locked_model_tolerance",
                ])
                evidence = book.create_sheet("均衡残差")
                evidence.append(["主体或均衡", "残差", "容差", "是否满足"])
                evidence.append(["单主体均衡", 1.5e-12, 1e-9, True])
                book.save(workbook)
                book.close()
                state = self.read_state(root)
                state["subproblems"]["Q1"]["capabilities"] = {"requires_equilibrium_residual": True}
                issues = self.accept_workbook(root, workbook, state)
                entry = state["subproblems"]["Q1"]
                self.assertEqual(not issues, expected, issues)
                self.assertEqual(entry["primary_execution_status"], "accepted" if expected else "awaiting_user_execution")
                self.assertEqual("solution_workbook" in entry.get("validated_artifact_hashes", {}), expected)

    def test_workbook_changed_after_capture_cannot_acquire_qualification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            _, config = CODE.validate_script(root, code, "primary")
            CODE.update_state(root, config, code)
            workbook = self.make_primary_workbook(root, code)
            state = self.read_state(root)
            original_quality = RECEIPT.quality_passed

            def change_after_capture(raw):
                self.assertIsInstance(raw, bytes)
                result = original_quality(raw)
                workbook.write_bytes(workbook.read_bytes() + b"changed-after-capture")
                return result

            with mock.patch.object(RECEIPT, "quality_passed", side_effect=change_after_capture):
                with self.assertRaises((RuntimeError, ValueError)):
                    self.accept_workbook(root, workbook, state)
            entry = state["subproblems"]["Q1"]
            self.assertNotEqual(entry["primary_execution_status"], "accepted")
            self.assertNotIn("solution_workbook", entry.get("validated_artifact_hashes", {}))

    def test_no_workbooks_reports_failure_without_empty_receipt_transaction(self):
        for strict in (False, True):
            with self.subTest(strict=strict), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                self.make_project(root)
                before = (root / "state/project_state.yaml").read_bytes()
                args = ["validate_user_execution.py", str(root), "--write", *( ["--strict"] if strict else [])]
                output = io.StringIO()
                with mock.patch("sys.argv", args), redirect_stdout(output), mock.patch.object(
                    RECEIPT.PROJECT_TX, "commit_project_state") as commit:
                    code = RECEIPT.main()
                self.assertEqual(code, 1 if strict else 0)
                self.assertIn("status: failed", output.getvalue())
                self.assertIn("no_workbooks: true", output.getvalue())
                self.assertIn("未发现待验收工作簿", output.getvalue())
                commit.assert_not_called()
                self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)

    def test_primary_receipt_cli_commits_captured_state_and_workbook(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            _, config = CODE.validate_script(root, code, "primary")
            CODE.update_state(root, config, code)
            workbook = self.make_primary_workbook(root, code)
            generation = RECEIPT.PROJECT_TX.state_generation(self.read_state(root))
            output = io.StringIO()
            with mock.patch("sys.argv", ["validate_user_execution.py", str(root), "--workbook", str(workbook), "--write", "--strict"]), redirect_stdout(output):
                self.assertEqual(RECEIPT.main(), 0)
            report = yaml.safe_load(output.getvalue())
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["checked_workbooks"], [workbook.relative_to(root.resolve()).as_posix()])
            state = self.read_state(root)
            self.assertEqual(RECEIPT.PROJECT_TX.state_generation(state), generation + 1)
            self.assertEqual(state["subproblems"]["Q1"]["validated_artifact_hashes"]["solution_workbook"],
                             hashlib.sha256(workbook.read_bytes()).hexdigest())

    def test_data_hash_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = self.make_project(root)
            _, config = CODE.validate_script(root, code, "primary")
            CODE.update_state(root, config, code)
            workbook = self.make_primary_workbook(root, code, data_hash="b" * 64)
            state = self.read_state(root)
            issues = self.accept_workbook(root, workbook, state)
            self.assertTrue(any("data_sha256" in item for item in issues))

    def test_analysis_filename_and_stage_must_match(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.make_project(root)
            code = root / "问题一求解" / "问题一结果深化分析.py"
            self.write_code(code, self.config("primary", "问题一求解结果.xlsx"))
            issues, _ = CODE.validate_script(root, code)
            self.assertTrue(any("文件名对应analysis阶段" in item for item in issues))

    def test_analysis_requires_accepted_primary(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.make_project(root)
            analysis = self.make_analysis_code(root)
            issues, config = CODE.validate_script(root, analysis, "analysis")
            self.assertTrue(any("主工作簿未accepted" in item for item in issues), issues)
            with self.assertRaisesRegex(ValueError, "主工作簿未accepted"):
                CODE.update_state(root, config, analysis)

    def test_analysis_delivery_keeps_primary_path_and_hash_frozen(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            primary = self.make_project(root)
            state = self.accept_primary(root, primary)
            self.activate_analysis(root)
            primary_hash = state["subproblems"]["Q1"]["primary_code_sha256"]
            analysis = self.make_analysis_code(root)
            issues, config = CODE.validate_script(root, analysis, "analysis")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, analysis)
            state = self.read_state(root)
            entry = state["subproblems"]["Q1"]
            self.assertEqual(entry["code"], "问题一求解/问题一求解.py")
            self.assertEqual(entry["result_analysis_code"], "问题一求解/问题一结果深化分析.py")
            self.assertEqual(entry["primary_code_sha256"], primary_hash)
            self.assertEqual(entry["analysis_code_sha256"], hashlib.sha256(analysis.read_bytes()).hexdigest())

    def test_analysis_change_does_not_invalidate_primary_quality(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            primary = self.make_project(root)
            self.accept_primary(root, primary)
            self.activate_analysis(root)
            analysis = self.make_analysis_code(root)
            _, config = CODE.validate_script(root, analysis, "analysis")
            CODE.update_state(root, config, analysis)
            state = self.read_state(root)
            state["subproblems"]["Q1"]["result_quality_status"] = "passed"
            self.write_state(root, state)
            self.write_code(analysis, self.config("analysis", "问题一结果深化分析.xlsx"), marker=1)
            _, config = CODE.validate_script(root, analysis, "analysis")
            CODE.update_state(root, config, analysis)
            entry = self.read_state(root)["subproblems"]["Q1"]
            self.assertEqual(entry["result_quality_status"], "passed")
            self.assertEqual(entry["result_analysis_status"], "pending")
            self.assertIn("result_analysis_workbook", entry["stale_layers"])
            self.assertNotIn("solution_workbook", entry["stale_layers"])

    def test_failed_analysis_conclusion_uses_core_answer_rejection_return(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            primary = self.make_project(root)
            self.accept_primary(root, primary)
            self.activate_analysis(root)
            analysis = self.make_analysis_code(root)
            issues, config = CODE.validate_script(root, analysis, "analysis")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, analysis)
            workbook = self.make_analysis_workbook(root, analysis)
            book = openpyxl.load_workbook(workbook)
            book["结论稳定性汇总"]["D2"] = False
            book["结论稳定性汇总"]["F2"] = "reject"
            book.save(workbook)
            book.close()
            state = self.read_state(root)
            state["project"]["current_phase"] = "result_analysis"
            state["next_gate"] = {"module": "result_analysis", "condition": "review"}
            self.assertEqual(state["project"]["evidence_format"], "2.0.0")
            state["subproblems"]["Q1"].update(
                model_challenge_status="passed", human_model_approval_status="approved",
            )
            issues = self.accept_workbook(root, workbook, state)
            self.assertIn("存在核心结论未保持", issues)
            entry = state["subproblems"]["Q1"]
            self.assertEqual(state["project"]["current_phase"], "solve_validate")
            self.assertEqual(state["next_gate"]["module"], "solve_validate")
            self.assertEqual(entry["status"], "designed")
            self.assertEqual(entry["result_analysis_status"], "redo_required")
            self.assertEqual(entry["analysis_execution_status"], "redo_required")
            self.assertIn("solution_workbook", entry["stale_layers"])
            self.assertEqual(entry["human_model_approval_status"], "approved")

    def test_old_project_analysis_conclusion_does_not_change_state(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            workbook = self.prepare_ordinary_analysis(root, ["参数敏感性"])
            book = openpyxl.load_workbook(workbook)
            book["结论稳定性汇总"]["D2"] = False
            book["结论稳定性汇总"]["F2"] = "reject"
            book.save(workbook)
            book.close()
            state = self.read_state(root)
            state["project"]["evidence_format"] = "1.0.0"
            self.write_state(root, state)
            before = {path.relative_to(root).as_posix(): path.read_bytes()
                      for path in root.rglob("*") if path.is_file()}
            with self.assertRaisesRegex(RECEIPT.PROJECT_TX.ProjectFormatError, "evidence_format|当前版本"):
                RECEIPT.promote_candidate(root, workbook, write=True)
            self.assertEqual({path.relative_to(root).as_posix(): path.read_bytes()
                              for path in root.rglob("*") if path.is_file()}, before)

    def test_accepted_primary_is_frozen_outside_solve_validate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            primary = self.make_project(root)
            self.accept_primary(root, primary)
            state = self.read_state(root)
            state["project"]["current_phase"] = "result_analysis"
            self.write_state(root, state)
            self.write_code(primary, self.config("primary", "问题一求解结果.xlsx"), marker=2)
            issues, config = CODE.validate_script(root, primary, "primary")
            self.assertEqual(issues, [])
            with self.assertRaisesRegex(ValueError, "已accepted并冻结"):
                CODE.update_state(root, config, primary)


class ResidualUnitReceiptTests(unittest.TestCase):
    def test_bound_residual_units_control_receipt_state_and_validated_hash(self):
        from tests.test_v10_project_delivery_receipt import ProjectDeliveryReceiptTests

        for value, unit, accepted in ((50, "cm", True), (0.5, "km", False)):
            with self.subTest(unit=unit):
                fixture = ProjectDeliveryReceiptTests()
                fixture.setUp()
                self.addCleanup(fixture.doCleanups)
                fixture.configure_approved_primary_quality(residual_unit="m", residual_threshold=1)
                fixture.deliver_and_execute_primary_fixture()
                book = openpyxl.load_workbook(fixture.candidate)
                sheet = book["均衡残差"]
                columns = {cell.value: cell.column for cell in sheet[1]}
                sheet.cell(2, columns["残差"]).value = value
                sheet.cell(2, columns["容差"]).value = max(1, abs(value))
                sheet.cell(2, columns["单位"]).value = unit
                quality = book["主结果质量门"]
                actual = next(cell.column for cell in quality[1] if cell.value == "实际值")
                quality.cell(2, actual).value = 0.5
                book.save(fixture.candidate)
                book.close()
                output = io.StringIO()
                with mock.patch("sys.argv", ["validate_user_execution.py", str(fixture.root),
                                             "--workbook", str(fixture.candidate), "--strict", "--write"]), redirect_stdout(output):
                    result = RECEIPT.main()
                self.assertEqual(result == 0, accepted, output.getvalue())
                entry = fixture.state()["subproblems"]["Q1"]
                self.assertEqual(entry["primary_execution_status"], "accepted" if accepted else "awaiting_user_execution")
                self.assertEqual(entry["status"] == "solved", accepted)
                self.assertEqual("solution_workbook" in entry.get("validated_artifact_hashes", {}), accepted)
                if not accepted:
                    self.assertIn("PQ-Q1-01", output.getvalue())


if __name__ == "__main__":
    unittest.main()
