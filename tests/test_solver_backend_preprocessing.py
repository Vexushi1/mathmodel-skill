"""Current Python preprocessing, candidate acceptance and native consumer fixtures."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_code_delivery as CODE
import validate_user_execution as RECEIPT
from tests.current_receipt_fixture import (
    deliver_stage, instantiate_stage, load_state, promote_stage, replace_config,
    run_python_stage, save_state, file_hash,
)

MODEL_ROLE = {"role": "model", "kind": "preprocessing_workbook", "format": "xlsx", "sheet": "模型输入",
              "fields": [{"name": "coefficient", "type": "number", "unit": "1"},
                         {"name": "right_hand_side", "type": "number", "unit": "1"},
                         {"name": "sensitivity_coefficients", "type": "text", "unit": "1"}]}


def prepare_model_preprocessing(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    raw = root / "data/raw.csv"
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_text('coefficient,right_hand_side,sensitivity_coefficients\n2,6,"[1.5,2,3]"\n', encoding="utf-8")
    state = {"project": {"evidence_format": "2.0.0", "current_phase": "data_preprocessing"},
             "data": {"sources": [{"name": "samples", "path": "data/raw.csv", "role": "raw input"}]},
             "preprocessing": {"decision": "project_level", "covered_raw_sources": ["data/raw.csv"]},
             "subproblems": {"Q1": {"status": "designed", "selected_model": "a*x=b", "capabilities": {}}}}
    save_state(root, state)
    code, config, _ = instantiate_stage(root, ROOT / "tests/fixtures/solver_backends/python_preprocessing.py",
                                         "数据预处理/数据预处理.py")
    deliver_stage(root, code)
    return code, config, {"samples": raw}


class SolverBackendPreprocessingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.prepare_root(Path(temporary.name))

    def prepare_root(self, root: Path):
        self.root = root.resolve()
        self.pre_code, self.pre_config, self.bindings = prepare_model_preprocessing(self.root)
        self.state = load_state(self.root)
        self.raw_hash = file_hash(self.bindings["samples"])
        self.official = self.root / "数据预处理/数据预处理结果.xlsx"
        self.pre_workbook = self.official

    def save_state(self):
        save_state(self.root, self.state)

    def preprocessing_workbook(self, version="2.0.0"):
        self.pre_workbook = run_python_stage(self.root, self.pre_code, self.bindings)
        if version != "2.0.0":
            book = openpyxl.load_workbook(self.pre_workbook)
            try:
                for row in book["运行配置"]:
                    if row[0].value == "run_receipt_version":
                        row[1].value = version
                book.save(self.pre_workbook)
            finally:
                book.close()

    def accept_candidate(self):
        issues, _, self.state = promote_stage(self.root, self.pre_workbook)
        return issues

    def accept_preprocessing(self):
        self.preprocessing_workbook()
        self.assertEqual(self.accept_candidate(), [])
        self.assertEqual(self.state["preprocessing"]["status"], "accepted")
        self.assertEqual(self.state["preprocessing"]["quality_status"], "passed")
        self.assertIn("bundle_sha256", self.state["preprocessing"])
        self.pre_workbook = self.official
        return file_hash(self.official)

    def plot_index_workbook(self, index_rows, source_sheets):
        self.preprocessing_workbook()
        book = openpyxl.load_workbook(self.pre_workbook)
        try:
            for title, rows in {"绘图数据索引": index_rows, **source_sheets}.items():
                if title in book.sheetnames:
                    del book[title]
                sheet = book.create_sheet(title)
                for row in rows:
                    sheet.append(row)
            book.save(self.pre_workbook)
        finally:
            book.close()

    def test_plot_index_accepts_matching_observations_including_zero_and_false(self):
        self.plot_index_workbook([
            ["图组", "图作用", "源工作表", "横轴字段", "处理后字段", "验证字段", "单位", "论文位置"],
            ["F1", "变化曲线", "底层数据", "期次", "变化量", "是否超限", "m", "第三节"],
            ["F2", "前后比较", "处理前后对比"],
            ["F3", "分类", "分类观测"],
        ], {
            "底层数据": [["期次", "变化量", "是否超限"], [1, 0, False]],
            "处理前后对比": [["对象", "指标", "处理前", "处理后"], ["A", "合格", None, False]],
            "分类观测": [["类别"], ["闲置"]],
        })
        issues = self.accept_candidate()
        self.assertEqual(issues, [])
        self.assertEqual(self.state["preprocessing"]["status"], "accepted")
        self.assertEqual(self.state["preprocessing"]["workbook_sha256"],
                         hashlib.sha256(self.pre_workbook.read_bytes()).hexdigest())

    def test_plot_index_rejects_each_unsupported_figure_and_does_not_register_hash(self):
        headers = ["图组", "图作用", "源工作表", "横轴字段", "处理前字段", "处理后字段", "分组字段", "验证字段"]
        rows = [headers, ["F1", "有效观测", "底层数据", "对象", "值"]]
        expected = []
        for source in RECEIPT.PREPROCESSING_EVIDENCE_SHEETS:
            if source != "处理前后对比":
                rows.append(["管理表", "错误引用", source])
                expected.append((len(rows), source))
        for selector in headers[3:]:
            row = ["字段缺失", "核对", "底层数据"] + [None] * 5
            row[headers.index(selector)] = "缺失列"
            rows.append(row)
            expected.append((len(rows), f"{selector}=缺失列"))
        for source, fields, message in (
            ("缺表", [], "不存在的工作表"),
            ("图表页", [], "非数据工作表"),
            (None, [], "源工作表"),
            ("只有表头", [], "底层数据行"),
            ("格式空行", [], "底层数据行"),
            ("跨行", ["x", "y"], "底层数据行"),
            ("同名列", ["x"], "唯一字段"),
            ("处理前后对比", ["对象"], "底层数据行"),
        ):
            rows.append(["无效观测", "核对", source, *fields])
            expected.append((len(rows), message))
        self.plot_index_workbook(rows, {
            "只有表头": [["数值"]],
            "格式空行": [["数值", None], ["   ", 10], ["#DIV/0!"], ["=0"]],
            "跨行": [["x", "y"], [1, None], [None, 2]],
            "同名列": [["x", "x"], [1, 2]],
            "处理前后对比": [["对象", "指标", "处理前", "处理后"], ["A", "偏移量"]],
        })
        book = openpyxl.load_workbook(self.pre_workbook)
        try:
            chart = openpyxl.chart.BarChart()
            chart.add_data(openpyxl.chart.Reference(book["底层数据"], min_col=2, min_row=1, max_row=2))
            book.create_chartsheet("图表页").add_chart(chart)
            book.save(self.pre_workbook)
        finally:
            book.close()
        issues = self.accept_candidate()
        for index, message in expected:
            with self.subTest(index=index, message=message):
                self.assertTrue(any(f"第{index}行" in issue and message in issue for issue in issues), issues)
        self.assertFalse(any("（F1）" in issue for issue in issues))
        self.assertEqual(self.state["preprocessing"]["status"], "awaiting_user_preprocessing")
        self.assertEqual(self.state["preprocessing"].get("quality_status", "pending"), "pending")
        self.assertNotIn("workbook_sha256", self.state["preprocessing"])
        self.assertNotIn("workbook", self.state["preprocessing"])
        self.assertEqual(self.state["data"]["active_source_mode"], "raw")
        self.assertEqual(self.state["project"]["current_phase"], "data_preprocessing")

    def test_streamed_index_handles_short_rows_and_excel_errors(self):
        self.plot_index_workbook([
            ["图组", "图作用", "源工作表", "验证字段"],
            ["F1", "完整", "底层数据"],
            ["F2"],
            ["F3", "核对", "底层数据", "#N/A"],
            ["F4", "核对", "只有错误值", "值"],
            ["F5", "核对", "另一张表", "值"],
        ], {"只有错误值": [["值"], ["#REF!"]], "另一张表": [["值"], [False]]})
        # Streaming writers can omit dimension metadata and trailing empty cells.
        source = openpyxl.load_workbook(self.pre_workbook, read_only=True)
        streamed = openpyxl.Workbook(write_only=True)
        try:
            for sheet in source:
                out = streamed.create_sheet(sheet.title)
                for row in sheet.values:
                    out.append(row)
        finally:
            source.close()
        streamed.save(self.pre_workbook)
        streamed.close()
        issues = self.accept_candidate()
        for label, fact in (("F2", "源工作表"), ("F3", "错误单元格"), ("F4", "底层数据行")):
            self.assertTrue(any(label in issue and fact in issue for issue in issues), issues)
        self.assertFalse(any("（F1）" in issue or "（F5）" in issue for issue in issues), issues)
        self.assertNotIn("workbook_sha256", self.state["preprocessing"])

    def test_rejected_index_preserves_previously_accepted_digest(self):
        digest = self.accept_preprocessing()
        self.plot_index_workbook([["图组", "图作用", "源工作表", "验证字段", "验证字段"],
                                  ["F1", "核对", "底层数据", "值", "对象"]], {})
        issues = self.accept_candidate()
        self.assertTrue(any("列名重复" in issue for issue in issues), issues)
        self.assertEqual(self.state["preprocessing"]["status"], "accepted")
        self.assertEqual(self.state["preprocessing"]["workbook_sha256"], digest)
        self.assertEqual(file_hash(self.official), digest)
        self.assertNotEqual(digest, hashlib.sha256(self.pre_workbook.read_bytes()).hexdigest())

    def primary_code(self, backend="matlab", *, extra="", roles=None):
        self.state["execution"] = {"solver_backend": backend,
                                   "solver_backend_selection_reason": "Current accepted preprocessing consumer"}
        self.save_state()
        suffix = "m" if backend == "matlab" else "py"
        relative = "问题一求解/" + ("q1_solver.m" if backend == "matlab" else "问题一求解.py")
        code, config, _ = instantiate_stage(self.root, ROOT / f"templates/code/current/q1_solver.{suffix}",
            relative, updates={"input_roles": roles or [MODEL_ROLE]})
        if extra:
            text = code.read_text(encoding="utf-8")
            marker = "stage = hsk_stage_run(entrypoint, RUN_CONFIG, bindings);"
            code.write_text(text.replace(marker, marker + "\n" + extra, 1), encoding="utf-8", newline="\n")
        return code, config

    def mixed_consumers(self):
        self.accept_preprocessing()
        self.state["execution"] = {"solver_backend": "python", "solver_backend_selection_reason": "Scalar fixture"}
        raw = self.root / "independent.json"
        raw.write_text('{"coefficient":2,"right_hand_side":18}', encoding="utf-8")
        self.state["data"]["sources"].append({"name": "model", "path": raw.name, "role": "raw"})
        for key in ("Q2", "Q3"):
            self.state["subproblems"][key] = deepcopy(self.state["subproblems"]["Q1"])
        self.save_state()
        for index, label in enumerate("一二三", 1):
            name = "问题" + label
            role = MODEL_ROLE if index < 3 else {"role": "model", "kind": "raw", "format": "bytes"}
            code, _, _ = instantiate_stage(self.root, ROOT / "templates/code/current/q1_solver.py",
                f"{name}求解/{name}求解.py", updates={"problem_name": name, "input_roles": [role],
                                                     "expected_workbook": f"{name}求解/{name}求解结果.xlsx"})
            if index > 1:
                source = code.read_text(encoding="utf-8").replace("PQ-Q1-", f"PQ-Q{index}-")
                code.write_text(source, encoding="utf-8", newline="\n")
            deliver_stage(self.root, code)
            candidate = run_python_stage(self.root, code, {"model": self.official if index < 3 else raw})
            issues, _, self.state = promote_stage(self.root, candidate)
            self.assertEqual(issues, [])
        return deepcopy(self.state["subproblems"]["Q3"])

    def check_scoped_repair(self, independent):
        state = load_state(self.root)
        for key in ("Q1", "Q2"):
            entry = state["subproblems"][key]
            self.assertEqual(entry["status"], "designed")
            self.assertEqual(entry["primary_execution_status"], "pending")
            self.assertIn("data", entry["stale_layers"])
            self.assertIn("solution_workbook", entry["stale_layers"])
        self.assertEqual(state["subproblems"]["Q3"], independent)
        self.assertEqual(CODE.ANALYSIS_PREREQUISITES.primary_issues(self.root, state, independent), [])
        self.assertEqual(RECEIPT.validate_one(self.root, self.root / independent["solution_workbook"], state, False), [])

    def test_shared_source_change_keeps_independent_primary(self):
        independent = self.mixed_consumers()
        self.pre_code.write_bytes(self.pre_code.read_bytes() + b"\n# corrected common step\n")
        deliver_stage(self.root, self.pre_code)
        self.check_scoped_repair(independent)

    def test_shared_candidate_change_and_replay_respect_input_roles(self):
        independent = self.mixed_consumers()
        self.state["project"]["current_phase"] = "result_analysis"
        self.save_state()
        original, = (self.root / "_candidates").glob("*/数据预处理结果.xlsx")
        before = (self.root / "state/project_state.yaml").read_bytes()
        self.assertEqual(promote_stage(self.root, original)[0], [])
        self.assertEqual((self.root / "state/project_state.yaml").read_bytes(), before)
        self.preprocessing_workbook()
        self.assertEqual(self.accept_candidate(), [])
        self.check_scoped_repair(independent)

    def test_shared_rejection_cannot_be_closed_by_replaying_an_old_candidate(self):
        self.accept_preprocessing()
        original, = (self.root / "_candidates").glob("*/数据预处理结果.xlsx")
        self.state["project"]["current_phase"] = "result_analysis"
        RECEIPT._apply_analysis_events(self.state, "Q1", {"analysis_preprocessing_rejected"},
                                       CODE.STATE_TRANSITION_CONTRACT)
        self.save_state()
        self.preprocessing_workbook()
        for candidate in (original, self.pre_workbook):
            self.assertTrue(promote_stage(self.root, candidate)[0])
            self.assertEqual(load_state(self.root), self.state)
        deliver_stage(self.root, self.pre_code)
        waiting = load_state(self.root)
        self.assertTrue(promote_stage(self.root, original)[0])
        self.assertEqual(load_state(self.root), waiting)

    def test_shared_rejection_follows_typed_edges_and_preserves_unrelated_answers(self):
        independent = self.mixed_consumers()
        entry = self.state["subproblems"]["Q3"]
        _, config = CODE.STAGE_CODE.parse_stage_config(self.root / entry["code"])
        entry["depends_on"] = [{"question": "Q1", "kind": "data"}]
        self.save_state()
        edge = CODE.QUESTION_DEPENDENCIES.inspect(self.root, "Q3", config=config)
        self.assertTrue(any("downstream raw inputs" in message for message in edge["issues"]), edge)
        for kind in ("model", "result"):
            state = deepcopy(self.state)
            q3 = state["subproblems"]["Q3"]
            q3["depends_on"] = [{"question": "Q2", "kind": kind}]
            RECEIPT._apply_analysis_events(state, "Q1", {"analysis_preprocessing_rejected"},
                                           CODE.STATE_TRANSITION_CONTRACT)
            self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "redo_required")
            self.assertIn("data", state["subproblems"]["Q2"]["stale_layers"])
            if kind == "model":
                self.assertEqual(q3, dict(independent, depends_on=q3["depends_on"]))
            else:
                self.assertIn("solution_workbook", q3["stale_layers"])
                self.assertNotIn("data", q3["stale_layers"])

        for field in ("input_members", "data_hash"):
            state = deepcopy(self.state)
            q3 = state["subproblems"]["Q3"]
            q3["depends_on"] = []
            if field == "input_members":
                q3["solver_execution"]["primary"].pop(field)
            else:
                q3[field] = "0" * 64
            RECEIPT._invalidate_preprocessing(state, CODE.STATE_TRANSITION_CONTRACT)
            self.assertIn("data", q3["stale_layers"])

    def test_independent_roles_cannot_relabel_a_shared_source_or_its_copy(self):
        self.accept_preprocessing()
        independent = self.root / "independent.csv"
        self.state["data"]["sources"].append({"name": "model", "path": independent.name, "role": "raw"})
        code, _ = self.primary_code("python", roles=[{"role": "model", "kind": "raw", "format": "bytes"}])
        for content in (self.official.read_bytes(), self.bindings["samples"].read_bytes(),
                        self.bindings["samples"].read_bytes().replace(b"2,6,", b"2.0,6.0,")):
            independent.write_bytes(content)
            issues, _ = CODE.validate_script(self.root, code, "primary")
            self.assertTrue(any("covered preprocessing source" in item for item in issues), issues)

    def test_accepted_preprocessing_bytes_feed_a_real_current_solve(self):
        digest = self.accept_preprocessing()
        preprocessing = deepcopy(self.state["preprocessing"])
        code, _ = self.primary_code("python")
        deliver_stage(self.root, code)
        candidate = run_python_stage(self.root, code, {"model": self.official})
        issues, workbook, state = promote_stage(self.root, candidate)
        self.assertEqual(issues, [])
        entry = state["subproblems"]["Q1"]
        self.assertEqual(entry["primary_execution_status"], "accepted")
        self.assertEqual(entry["solver_execution"]["primary"]["input_members"][0]["byte_sha256"], digest)
        self.assertEqual(state["preprocessing"], preprocessing)
        book = openpyxl.load_workbook(workbook, data_only=True)
        try:
            self.assertEqual(dict(book["核心指标"].values)["解"], 3)
        finally:
            book.close()

    def test_matlab_cannot_read_covered_raw_source_even_with_accepted_workbook(self):
        self.accept_preprocessing()
        for reader in ("readcell", "readtable", "readmatrix"):
            with self.subTest(reader=reader):
                code, _ = self.primary_code(extra=f"values = {reader}('data/raw.csv');")
                issues, _ = CODE.validate_script(self.root, code, "primary")
                self.assertTrue(any("不得重读已覆盖原始数据源" in issue for issue in issues), issues)
        code, _ = self.primary_code(extra="% readcell('data/raw.csv') is only a comment")
        self.assertEqual(CODE.validate_script(self.root, code, "primary")[0], [])
        code, _ = self.primary_code(roles=[MODEL_ROLE, {"role": "raw", "kind": "raw", "format": "bytes"}])
        self.assertTrue(CODE.validate_script(self.root, code, "primary")[0])

    def test_matlab_cannot_consume_changed_accepted_preprocessing_bytes(self):
        digest = self.accept_preprocessing()
        self.assertNotEqual(self.raw_hash, digest)
        self.official.write_bytes(self.official.read_bytes() + b"changed")
        code, _ = self.primary_code()
        issues, _ = CODE.validate_script(self.root, code, "primary")
        self.assertTrue(any("预处理" in issue for issue in issues), issues)

    def test_preprocessing_rejects_each_retired_receipt_before_state_changes(self):
        for version in ("1.0.0", "1.1.0", "1.2.0", "1.3.0", "1.4.0"):
            with self.subTest(version=version):
                self.preprocessing_workbook(version)
                before = (self.root / "state/project_state.yaml").read_bytes()
                issues = self.accept_candidate()
                self.assertTrue(any("版本" in issue or "version" in issue for issue in issues), issues)
                self.assertEqual((self.root / "state/project_state.yaml").read_bytes(), before)
                self.assertFalse(self.official.exists())


def prepare_native_preprocessing(root: Path) -> tuple[dict, str]:
    """Execute and accept the current Python model-input stage for native consumers."""
    root = Path(root).resolve()
    code, _, bindings = prepare_model_preprocessing(root)
    candidate = run_python_stage(root, code, bindings)
    issues, workbook, state = promote_stage(root, candidate)
    assert not issues, issues
    return state, file_hash(workbook)


if __name__ == "__main__":
    unittest.main()
