"""Current primary receipts retain strict traceability and reject retired formats."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import openpyxl

from tests import test_user_execution_contract as execution_fixtures
from tests.current_receipt_fixture import replace_config

RECEIPT = execution_fixtures.RECEIPT
CODE = execution_fixtures.CODE


class V714ReceiptFailClosedTests(unittest.TestCase):
    def prepare(self, root):
        fixture = execution_fixtures.UserExecutionContractTests()
        source = fixture.make_project(root)
        issues, config = CODE.validate_script(root, source, "primary")
        self.assertEqual(issues, [])
        CODE.update_state(root, config, source)
        return fixture, source, fixture.make_primary_workbook(root, source), fixture.read_state(root)

    def test_current_receipt_cannot_downgrade_by_omitting_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, _, candidate, state = self.prepare(root)
            book = openpyxl.load_workbook(candidate)
            sheet = book["运行配置"]
            for row in list(sheet.iter_rows(min_row=2)):
                if row[0].value == "run_receipt_version":
                    sheet.delete_rows(row[0].row)
                    break
            book.save(candidate)
            book.close()
            before = deepcopy(state)
            issues = fixture.accept_workbook(root, candidate, state)
            self.assertTrue(any("run_receipt_version" in item for item in issues), issues)
            self.assertEqual(state, before)

    def test_current_source_cannot_downgrade_via_legacy_result_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            _, _, candidate, state = self.prepare(root)
            legacy = root / "结果数据表/问题一/问题一求解结果.xlsx"
            legacy.parent.mkdir(parents=True)
            legacy.write_bytes(candidate.read_bytes())
            self.assertTrue(any("退役" in item for item in RECEIPT.validate_one(root, legacy, state, False)))

    def test_current_source_and_receipt_require_strict_trace(self):
        for strict in (False, True):
            with self.subTest(strict=strict), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                fixture, _, candidate, state = self.prepare(root)
                if not strict:
                    book = openpyxl.load_workbook(candidate)
                    book["主结果质量门"].delete_cols(1)
                    book.save(candidate)
                    book.close()
                issues = fixture.accept_workbook(root, candidate, state)
                self.assertEqual(not issues, strict, issues)
                if not strict:
                    self.assertTrue(any("Verification ID" in item for item in issues), issues)
                    self.assertNotIn("solution_workbook", state["subproblems"]["Q1"].get("validated_artifact_hashes", {}))

    def test_unversioned_source_is_rejected_without_current_acceptance(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture, source, candidate, state = self.prepare(root)
            config = CODE.STAGE_CODE.parse_stage_config(source)[1]
            config.pop("run_receipt_protocol_version")
            source.write_text(replace_config(source.read_text(encoding="utf-8"), config), encoding="utf-8")
            before = (root / "state/project_state.yaml").read_bytes()
            with self.assertRaisesRegex(ValueError, "run_receipt_protocol_version"):
                fixture.accept_workbook(root, candidate)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
            self.assertNotEqual(state["subproblems"]["Q1"]["primary_execution_status"], "accepted")

    def test_boolean_numerical_failure_cannot_be_accepted(self):
        for evidence_passed in (False, True):
            with self.subTest(evidence_passed=evidence_passed), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                fixture, _, candidate, state = self.prepare(root)
                entry = state["subproblems"]["Q1"]
                entry["capabilities"] = {"requires_leakage_check": True}
                fixture.write_state(root, state)
                book = openpyxl.load_workbook(candidate)
                try:
                    quality = book["主结果质量门"]
                    quality.cell(2, 5).value = "bool_true" if evidence_passed else "<="
                    quality.cell(2, 6).value = 1
                    quality.cell(2, 7).value = evidence_passed if evidence_passed else 0
                    quality.cell(2, 8).value = "泄漏检查"
                    evidence = book.create_sheet("泄漏检查")
                    evidence.append(["检查项", "是否通过", "证据"])
                    evidence.append(["训练验证分离", evidence_passed, "sample keys"])
                    book.save(candidate)
                finally:
                    book.close()
                before = (root / "state/project_state.yaml").read_bytes()
                read_issues = RECEIPT.promote_candidate(root, candidate, write=False)
                self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
                write_issues = fixture.accept_workbook(root, candidate, state)
                self.assertEqual(read_issues, write_issues)
                self.assertEqual(bool(write_issues), not evidence_passed, write_issues)
                self.assertEqual(entry["primary_execution_status"], "accepted" if evidence_passed else "awaiting_user_execution")
                self.assertEqual(entry["result_quality_status"], "passed" if evidence_passed else "pending")
                self.assertEqual(entry["status"], "solved" if evidence_passed else "designed")
                if not evidence_passed:
                    self.assertNotIn("solution_workbook", entry.get("validated_artifact_hashes", {}))


if __name__ == "__main__":
    unittest.main()
