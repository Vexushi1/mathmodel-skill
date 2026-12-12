from __future__ import annotations

import importlib.util
from io import BytesIO
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


NUMERICAL = load_module(
    "validate_numerical_evidence_v714", ROOT / "scripts" / "validate_numerical_evidence.py"
)


QUALITY_COLUMNS = [
    "Verification ID", "检查项", "是否通过", "证据", "判定关系",
    "阈值或容差", "实际值", "证据工作表", "阈值来源",
]


class V714NumericalVerificationTests(unittest.TestCase):
    def make_book(self, path: Path, quality_row: list, sheet: str, headers: list, row: list) -> Path:
        book = openpyxl.Workbook()
        quality = book.active
        quality.title = "主结果质量门"
        quality.append(QUALITY_COLUMNS)
        quality.append(quality_row)
        quality.cell(2, 5).data_type = "s"  # Keep the allowed "==" relation as text, not an Excel formula.
        evidence = book.create_sheet(sheet)
        evidence.append(headers)
        evidence.append(row)
        book.save(path)
        return path

    def test_contract_draws_hard_primary_analysis_boundary(self):
        contract = yaml.safe_load(
            (ROOT / "core/numerical_verification_contract.yaml").read_text(encoding="utf-8")
        )
        rule = contract["authority_boundary"]["primary_rule"]
        self.assertIn("alternative algorithms", rule)
        self.assertIn("result analysis after the primary workbook is accepted", rule)
        forbidden = set(contract["scope"]["forbidden_as_primary_quality"])
        for token in (
            "parameter_sensitivity",
            "scenario_stress_testing",
            "alternative_algorithm_comparison",
            "structural_robustness",
            "heterogeneity_analysis",
        ):
            self.assertIn(token, forbidden)
        pqs = contract["primary_quality_specification"]
        self.assertIn("threshold_source", pqs["required_item_fields"])
        trace = contract["quality_trace"]
        self.assertEqual(trace["required_for"], "every_primary_workbook")
        self.assertIn("Verification ID", trace["required_columns"])

    def test_feasibility_contradiction_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "可行性", True, "rows", "<=", 1e-6, 1e-2, "约束违反检查", "solver_tolerance"],
                "约束违反检查",
                ["约束编号", "约束含义", "违反量", "容差", "是否满足"],
                ["C1", "x<=1", 1e-2, 1e-6, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_feasibility_check": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("是否满足" in item for item in issues))
            self.assertTrue(any("是否通过" in item for item in issues))

    def test_consistent_failed_residual_row_cannot_be_hidden_by_lax_summary_threshold(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "守恒", True, "rows", "<=", 1.0, 1e-2, "守恒残差", "locked_model_tolerance"],
                "守恒残差",
                ["守恒量", "残差", "容差", "是否满足"],
                ["质量", 1e-2, 1e-6, False],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_conservation_residual": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("未满足容差" in item for item in issues), issues)

    def test_residual_actual_is_recomputed_from_bottom_level_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "守恒", True, "rows", "<=", 1e-6, 1e-9, "守恒残差", "locked_model_tolerance"],
                "守恒残差",
                ["守恒量", "残差", "容差", "是否满足"],
                ["质量", 5e-7, 1e-6, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_conservation_residual": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("重算指标不一致" in item for item in issues))

    def test_recomputed_metric_must_satisfy_threshold_independently_of_reporting_tolerance(self):
        cases = (
            (1e-10, 1e-12, 0.0, False),
            (1.5e-12, 1e-12, 9e-13, False),  # Report is within atol but crosses the criterion.
            (1e-12, 1e-12, 1e-12, True),
            (9e-13, 1e-12, 9e-13, True),
            (1e-10, 1e-9, 1e-10, True),
        )
        for residual, threshold, reported, expected in cases:
            with self.subTest(residual=residual, threshold=threshold), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "问题一求解结果.xlsx"
                self.make_book(
                    path,
                    ["PQ-Q1-01", "均衡", True, "rows", "<=", threshold, reported,
                     "均衡残差", "locked_model_tolerance"],
                    "均衡残差", ["主体或均衡", "残差", "容差", "是否满足"],
                    ["单主体", residual, 1e-9, True],
                )
                passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                    path, {"requires_equilibrium_residual": True}, force_strict=True,
                )
                self.assertEqual(passed, expected, issues)
                if not expected:
                    self.assertTrue(any("重算指标未达到主质量判据" in item for item in issues), issues)
                if residual == 1.5e-12:
                    self.assertFalse(any("重算指标不一致" in item for item in issues), issues)

    def bound_residuals(self, criteria, details, *, capabilities=None):
        from primary_quality_specification import normalize_specification
        book = openpyxl.Workbook()
        quality = book.active
        quality.title = "主结果质量门"
        quality.append([*QUALITY_COLUMNS, "单位"])
        sheet = book.create_sheet("均衡残差")
        sheet.append(["主体或均衡", "残差", "容差", "是否满足", "单位", "Verification ID"])
        items = []
        for identifier, unit, summary in criteria:
            item = dict(id=identifier, metric=f"残差 {identifier}", relation="abs<=", threshold=1,
                        threshold_source="locked_model_tolerance", evidence_sheet=sheet.title, unit=unit)
            items.append(item)
            quality.append([identifier, item["metric"], True, "底层观测", "abs<=", 1,
                            summary, sheet.title, item["threshold_source"], unit])
        for value, unit, identifier in details:
            sheet.append(["观测", value, max(1, abs(value)), True, unit, identifier])
        output = BytesIO()
        book.save(output)
        book.close()
        spec = normalize_specification({"version": "1.0.0", "items": items}, "Q1")
        return NUMERICAL.validate_primary_numerical_evidence(
            output.getvalue(), capabilities, approved_specification=spec,
        )

    def test_bound_residual_converts_into_approved_unit_before_rechecking_threshold(self):
        for value, source, target, passed in (
            (0.5, "m", "m", True), (-50, "cm", "m", True), (0.0005, "km", "m", True),
            (500, "mm", "m", True),
            (0.5, "km", "m", False), (500, "m", "m", False), (0.5, "s", "m", False),
            (0.5, None, "m", False), (0.5, "custom-A", "custom-A", True),
            (0.5, "custom-B", "custom-A", False), (0.5, 1, "1", True),
            (0.5, "dimensionless", "1", True), (0.5, None, "1", False),
            (0.5, False, "1", False), (0.5, "unknown", "unknown", False),
        ):
            with self.subTest(value=value, source=source, target=target):
                outcome, issues, _ = self.bound_residuals(
                    [("PQ-Q1-01", target, 0.5)], [(value, source, None)],
                )
                self.assertEqual(outcome, passed, issues)
                if not passed:
                    self.assertTrue(any("PQ-Q1-01" in issue for issue in issues), issues)

    def test_conversion_never_uses_reporting_tolerance_for_the_approved_limit(self):
        passed, issues, _ = self.bound_residuals(
            [("PQ-Q1-01", "m", 1)], [(100.0000000001, "cm", "PQ-Q1-01")],
        )
        self.assertFalse(passed, issues)
        self.assertTrue(any("重算指标未达到主质量判据" in issue for issue in issues), issues)
        self.assertFalse(any("重算指标不一致" in issue for issue in issues), issues)

    def test_two_residual_criteria_share_a_sheet_only_with_distinct_row_bindings(self):
        distance, timing = "PQ-Q1-01", "PQ-Q1-02"
        criteria = [(distance, "m", 0.5), (timing, "s", 0.1)]
        rows = [(25, "cm", distance), (0.1, "s", timing), (-50, "cm", distance)]
        for details, passed in (
            (rows, True), (list(reversed(rows)), True), (rows[:1] + rows[2:], False),
            ([(25, "cm", None), *rows[1:]], False), ([(25, "cm", "PQ-Q1-03"), *rows[1:]], False),
            ([(25, "cm", timing), *rows[1:]], False), ([*rows, (0.6, "m", distance)], False),
        ):
            with self.subTest(rows=details):
                outcome, issues, _ = self.bound_residuals(
                    criteria, details, capabilities={"requires_equilibrium_residual": True},
                )
                self.assertEqual(outcome, passed, issues)

    def test_reporting_relative_tolerance_does_not_apply_unit_scale_floor(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "均衡", True, "rows", "<=", 1e-9, 0.0,
                 "均衡残差", "locked_model_tolerance"],
                "均衡残差", ["主体或均衡", "残差", "容差", "是否满足"],
                ["单主体", 1e-10, 1e-9, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_equilibrium_residual": True}, force_strict=True,
            )
            self.assertFalse(passed)
            self.assertTrue(any("重算指标不一致" in item for item in issues), issues)
            self.assertFalse(any("未达到主质量判据" in item for item in issues), issues)

    def test_duplicate_normalized_or_empty_evidence_headers_are_rejected(self):
        for extra in ("残差", "残差 ", " "):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "问题一求解结果.xlsx"
                self.make_book(
                    path,
                    ["PQ-Q1-01", "均衡", True, "rows", "<=", 1e-6, 0,
                     "均衡残差", "locked_model_tolerance"],
                    "均衡残差", ["主体或均衡", "残差", "容差", "是否满足", extra],
                    ["单主体", 0.01, 1e-6, True, 0],
                )
                passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                    path, {"requires_equilibrium_residual": True}, force_strict=True,
                )
                self.assertFalse(passed)
                self.assertTrue(any("字段" in item for item in issues), issues)

    def test_discretization_requires_marked_primary_evidence_and_matches_metric(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "离散精度", True, "rows", "<=", 1e-3, 5e-4, "离散精度", "numerical_method_accuracy_target"],
                "离散精度",
                ["离散参数", "取值", "目标指标", "相对变化", "用于主判定"],
                ["dt", 0.01, "J", 5e-4, True],
            )
            passed, issues, report = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_discretization_check": True}
            )
            self.assertTrue(passed, issues)
            self.assertTrue(report["strict"])

    def test_failed_quality_relation_is_blocking_even_when_declared_false(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "离散精度", False, "rows", "<=", 1e-4, 5e-4, "离散精度", "numerical_method_accuracy_target"],
                "离散精度",
                ["离散参数", "取值", "目标指标", "相对变化", "用于主判定"],
                ["dt", 0.01, "J", 5e-4, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_discretization_check": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("未达到主质量判据" in item for item in issues), issues)

    def test_convergence_marker_is_not_result_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "主迭代收敛", True, "rows", "bool_true", True, True, "收敛诊断", "solver_tolerance"],
                "收敛诊断",
                ["迭代或样本数", "指标", "数值", "判定", "用于主判定"],
                [100, "residual", 1e-9, True, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_convergence_diagnostic": True}
            )
            self.assertTrue(passed, issues)

    def make_boolean_book(self, path, capability, value, *, relation="bool_true", actual=True, declared=True):
        if capability == "requires_convergence_diagnostic":
            sheet = "收敛诊断"
            headers = ["迭代或样本数", "指标", "数值", "判定", "用于主判定"]
            row = [100, "residual", 1e-9, value, True]
        else:
            sheet = "泄漏检查"
            headers = ["检查项", "是否通过", "证据"]
            row = ["训练验证分离", value, "sample keys"]
        return self.make_book(
            path,
            ["PQ-Q1-01", "布尔主证据", declared, "rows", relation, 1, actual, sheet, "solver_tolerance"],
            sheet, headers, row,
        )

    def test_failed_boolean_evidence_cannot_pass_a_numeric_relation(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            for capability in ("requires_convergence_diagnostic", "requires_leakage_check"):
                for value in (False, 0, "false", "0"):
                    for relation in ("<=", "abs<="):
                        with self.subTest(capability=capability, value=value, relation=relation):
                            self.make_boolean_book(path, capability, value, relation=relation, actual=0)
                            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                                path, {capability: True}, force_strict=True
                            )
                            self.assertFalse(passed, issues)

    def test_boolean_evidence_requires_contract_relation_even_when_true(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            for capability in ("requires_convergence_diagnostic", "requires_leakage_check"):
                for relation in ("<=", ">=", "abs<=", "=="):
                    with self.subTest(capability=capability, relation=relation):
                        self.make_boolean_book(path, capability, True, relation=relation, actual=1)
                        passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                            path, {capability: True}, force_strict=True
                        )
                        self.assertFalse(passed, issues)
                        self.assertTrue(any("bool_true" in item for item in issues), issues)

    def test_false_or_invalid_boolean_main_evidence_rejects_true_summary(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            for capability in ("requires_convergence_diagnostic", "requires_leakage_check"):
                for value in (False, 0, None, "", "unknown", 2):
                    with self.subTest(capability=capability, value=value):
                        self.make_boolean_book(path, capability, value)
                        passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                            path, {capability: True}, force_strict=True
                        )
                        self.assertFalse(passed, issues)

    def test_true_boolean_main_evidence_requires_matching_quality_summary(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            for capability in ("requires_convergence_diagnostic", "requires_leakage_check"):
                for declared in (True, False):
                    with self.subTest(capability=capability, declared=declared):
                        self.make_boolean_book(path, capability, True, declared=declared)
                        passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                            path, {capability: True}, force_strict=True
                        )
                        self.assertEqual(passed, declared, issues)

    def test_unmarked_failed_convergence_history_does_not_block_main_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_boolean_book(path, "requires_convergence_diagnostic", True)
            book = openpyxl.load_workbook(path)
            try:
                book["收敛诊断"].append([1, "residual", 1.0, False, False])
                book.save(path)
            finally:
                book.close()
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_convergence_diagnostic": True}, force_strict=True
            )
            self.assertTrue(passed, issues)

    def test_inactive_boolean_capability_does_not_constrain_numeric_quality_relation(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_boolean_book(path, "requires_convergence_diagnostic", False, relation="<=", actual=0)
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_convergence_diagnostic": False}, force_strict=True
            )
            self.assertTrue(passed, issues)

    def test_numeric_residual_keeps_legal_comparison_relations(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            for relation in ("<=", ">=", "abs<=", "=="):
                with self.subTest(relation=relation):
                    self.make_book(
                        path,
                        ["PQ-Q1-01", "守恒", True, "rows", relation, 0.0, 0.0, "守恒残差", "locked_model_tolerance"],
                        "守恒残差", ["守恒量", "残差", "容差", "是否满足"],
                        ["质量", 0.0, 1e-6, True],
                    )
                    passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                        path, {"requires_conservation_residual": True}, force_strict=True
                    )
                    self.assertTrue(passed, issues)

    def test_strict_quality_gate_cannot_be_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            book = openpyxl.Workbook()
            quality = book.active
            quality.title = "主结果质量门"
            quality.append(QUALITY_COLUMNS)
            book.save(path)
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {}, force_strict=True
            )
            self.assertFalse(passed)
            self.assertTrue(any("至少需要一行严格Verification证据" in item for item in issues), issues)

    def test_missing_evidence_sheet_breaks_strict_trace(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            book = openpyxl.Workbook()
            quality = book.active
            quality.title = "主结果质量门"
            quality.append(QUALITY_COLUMNS)
            quality.append([
                "PQ-Q1-01", "可行性", True, "rows", "<=", 1e-6, 0.0,
                "约束违反检查", "solver_tolerance",
            ])
            book.save(path)
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_feasibility_check": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("不存在" in item or "需要工作表" in item for item in issues))

    def test_invalid_verification_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-X", "离散精度", True, "rows", "<=", 1e-3, 5e-4, "离散精度", "numerical_method_accuracy_target"],
                "离散精度",
                ["离散参数", "取值", "目标指标", "相对变化", "用于主判定"],
                ["dt", 0.01, "J", 5e-4, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_discretization_check": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("PQS格式" in item for item in issues))

    def test_unregistered_threshold_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "离散精度", True, "rows", "<=", 1e-3, 5e-4, "离散精度", "looks_good_after_run"],
                "离散精度",
                ["离散参数", "取值", "目标指标", "相对变化", "用于主判定"],
                ["dt", 0.01, "J", 5e-4, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_discretization_check": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("未登记阈值来源" in item for item in issues))

    def test_negative_abs_tolerance_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "问题一求解结果.xlsx"
            self.make_book(
                path,
                ["PQ-Q1-01", "离散精度", True, "rows", "abs<=", -1e-3, 5e-4, "离散精度", "numerical_method_accuracy_target"],
                "离散精度",
                ["离散参数", "取值", "目标指标", "相对变化", "用于主判定"],
                ["dt", 0.01, "J", 5e-4, True],
            )
            passed, issues, _ = NUMERICAL.validate_primary_numerical_evidence(
                path, {"requires_discretization_check": True}
            )
            self.assertFalse(passed)
            self.assertTrue(any("不得为负数" in item for item in issues), issues)

    def test_boolean_only_gate_requires_current_quality_trace(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy.xlsx"
            book = openpyxl.Workbook()
            quality = book.active
            quality.title = "主结果质量门"
            quality.append(["检查项", "是否通过", "证据"])
            quality.append(["完整运行", True, "legacy"])
            book.save(path)
            passed, issues, report = NUMERICAL.validate_primary_numerical_evidence(path, {})
            self.assertFalse(passed)
            self.assertTrue(any("Verification ID" in issue for issue in issues), issues)
            self.assertEqual(report["mode"], "quality_trace")

    def test_missing_or_partial_quality_trace_is_rejected(self):
        for name, include_column, marker, binding, strict in (
            ("absent column", False, None, None, False),
            ("empty cell", True, None, None, False),
            ("whitespace", True, " \t ", None, False),
            ("real ID", True, "PQ-Q1-01", None, True),
            ("bound protocol", True, None, True, True),
            ("explicit false cannot mask an ID", True, "PQ-Q1-01", False, True),
            ("malformed numeric ID", True, 0, None, True),
            ("malformed Boolean ID", True, False, None, True),
        ):
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "legacy.xlsx"
                book = openpyxl.Workbook()
                sheet = book.active
                sheet.title = "主结果质量门"
                sheet.append(["检查项", "是否通过", "证据"] + (["Verification ID"] if include_column else []))
                sheet.append(["完整运行", True, "旧工作簿"] + ([marker] if include_column else []))
                book.save(path)
                book.close()
                before = path.read_bytes()
                passed, issues, report = NUMERICAL.validate_primary_numerical_evidence(path, force_strict=binding)
                self.assertTrue(report["strict"], report)
                self.assertEqual(report["mode"], "quality_trace")
                self.assertFalse(passed, issues)
                self.assertTrue(any("缺少字段" in issue for issue in issues), issues)
                self.assertEqual(path.read_bytes(), before)

    def test_verification_formula_requires_a_typed_cached_result(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "quality.xlsx"
            self.make_book(
                path, ['="PQ-Q1-01"', "验算", True, "原始记录", "bool_true", True, True,
                       "验证明细", "solver_tolerance"], "验证明细", ["编码"], [1])
            original = path.read_bytes()
            for label, cell_type, value, mode, passed in (
                ("uncached default numeric", "n", "", "invalid", False),
                ("missing even with string type", "str", None, "invalid", False),
                ("computed empty string", "str", "", "quality_trace", False),
                ("computed whitespace", "str", "  ", "quality_trace", False),
                ("cached ID", "str", "PQ-Q1-01", "quality_trace", True),
                ("cached number zero", "n", "0", "quality_trace", False),
                ("cached Boolean false", "b", "0", "quality_trace", False),
            ):
                with self.subTest(case=label):
                    # Preserve the actual Excel formula while setting its persisted OOXML result.
                    with ZipFile(BytesIO(original)) as src, ZipFile(path, "w") as target:
                        for item in src.infolist():
                            data = src.read(item)
                            if item.filename == "xl/worksheets/sheet1.xml":
                                xml = ET.fromstring(data)
                                cell = xml.find(".//{*}c[@r='A2']")
                                self.assertIsNotNone(cell.find("{*}f"))
                                cell.set("t", cell_type)
                                cache = cell.find("{*}v")
                                if value is None:
                                    cell.remove(cache)
                                else:
                                    cache.text = value
                                data = ET.tostring(xml)
                            target.writestr(item, data)
                    captured = path.read_bytes()
                    for source in (path, captured):
                        ok, issues, report = NUMERICAL.validate_primary_numerical_evidence(source)
                        self.assertEqual((report["mode"], ok), (mode, passed), issues)
                        if mode == "invalid":
                            self.assertTrue(any("主结果质量门!A2" in issue and "缓存" in issue
                                                for issue in issues), issues)
                    self.assertEqual(path.read_bytes(), captured)

    def test_sparse_formula_only_in_id_column_blocks_historical_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy.xlsx"
            book = openpyxl.Workbook()
            gate = book.active
            gate.title = "主结果质量门"
            gate.append(["检查项", "是否通过", "证据", "Verification ID", "非判定列"])
            gate.append(["检查", True, "旧记录", None, "=1+2"])
            book.save(path)
            self.assertFalse(NUMERICAL.validate_primary_numerical_evidence(path)[0])
            gate["D9"] = '=""'
            book.save(path)
            book.close()
            ok, issues, report = NUMERICAL.validate_primary_numerical_evidence(path)
            self.assertFalse(ok)
            self.assertEqual(report["mode"], "invalid")
            self.assertTrue(any("主结果质量门!D9" in issue for issue in issues), issues)

    def test_runtime_and_receipt_integration_are_declared(self):
        bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8"))
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        assurance = yaml.safe_load(
            (ROOT / "core/runtime_assurance_contract.yaml").read_text(encoding="utf-8")
        )
        receipt = (ROOT / "scripts/validate_user_execution.py").read_text(encoding="utf-8")
        self.assertEqual(
            bootstrap["authoritative_sources"]["numerical_verification"],
            "core/numerical_verification_contract.yaml",
        )
        self.assertEqual(
            manifest["contracts"]["numerical_verification"],
            "core/numerical_verification_contract.yaml",
        )
        self.assertIn(
            "numerical_verification",
            assurance["contract_dependency_closure"]["contract_dependencies"]["modules/03_solve_validate.md"],
        )
        self.assertIn("validate_primary_numerical_evidence", receipt)
        self.assertIn("delivered_stage_config", receipt)

    def test_primary_and_analysis_modules_keep_stage_ownership(self):
        solve = (ROOT / "modules/03_solve_validate.md").read_text(encoding="utf-8")
        analysis = (ROOT / "modules/03_result_analysis.md").read_text(encoding="utf-8")
        self.assertIn("core/numerical_verification_contract.yaml", solve)
        approved_quality = next(line for line in solve.splitlines() if "PQS" in line and "批准" in line)
        for criterion in ("ID", "批准身份", "指标", "判据", "阈值", "单位", "证据表"):
            self.assertIn(criterion, approved_quality)
        self.assertIn("验收后的深化分析", solve)
        self.assertIn("core/user_execution_contract.yaml#result_handoff", analysis)
        self.assertIn("required", analysis)
        self.assertIn("result_analysis_requirement_reason", analysis)


if __name__ == "__main__":
    unittest.main()
