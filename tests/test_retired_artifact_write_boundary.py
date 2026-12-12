"""Retired stage names must fail before a writer recovers or creates files."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests import test_user_execution_contract as fixtures
import artifact_identity
import project_transaction as tx
import validate_semantic_governance as semantic

ROOT = Path(__file__).resolve().parents[1]


def tree_bytes(root):
    return {p.relative_to(root).as_posix(): ("symlink", p.readlink().as_posix()) if p.is_symlink()
            else p.read_bytes() if p.is_file() else None
            for p in root.rglob("*")}


def run_cli(script, root, *arguments):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), str(root), *map(str, arguments)],
                          capture_output=True, text=True, encoding="utf-8")


def prepare_transaction(root, state):
    marker = root / "transaction_marker.txt"
    marker.write_text("old", encoding="utf-8")

    def interrupt(point):
        if point == "after_journal_prepared":
            raise RuntimeError("prepared transaction")

    try:
        tx.commit_project_state(root, deepcopy(state), expected_generation=tx.state_generation(state),
                                writes_before_state=[(marker.name, "new")], failure_hook=interrupt)
    except RuntimeError as exc:
        if str(exc) != "prepared transaction":
            raise
    else:
        raise AssertionError("transaction did not stop at preparation")
    return marker


class RetiredArtifactWriteBoundaryTests(unittest.TestCase):
    def test_existing_state_is_rejected_before_lock_or_recovery_in_each_writer(self):
        for pending in (False, True):
            for writer in ("loader", "delivery", "semantics"):
                with self.subTest(pending=pending, writer=writer), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary).resolve()
                    fixture = fixtures.UserExecutionContractTests()
                    code = fixture.make_project(root)
                    state_path = root / tx.STATE_RELATIVE_PATH
                    original = state_path.read_bytes()
                    state = fixture.read_state(root)
                    if pending:
                        marker = prepare_transaction(root, state)
                    state["subproblems"]["Q1"]["robustness_workbook"] = ""
                    fixture.write_state(root, state)
                    before = tree_bytes(root)
                    with self.assertRaisesRegex(artifact_identity.ArtifactIdentityError, "robustness_workbook"):
                        if writer == "loader":
                            tx.load_state_for_update(root)
                        elif writer == "delivery":
                            fixtures.CODE.update_state(root, fixture.config("primary", "问题一求解结果.xlsx"), code)
                        else:
                            semantic.validate_project(root, write=True, strict=True)
                    self.assertEqual(tree_bytes(root), before)
                    state_path.write_bytes(original)
                    if pending:
                        _, recovered, generation = tx.load_state_for_update(root)
                        self.assertEqual(generation, tx.state_generation(state) + 1)
                        self.assertNotIn("robustness_workbook", recovered["subproblems"]["Q1"])
                        self.assertEqual(marker.read_text(encoding="utf-8"), "new")
                        self.assertFalse((root / tx.JOURNAL_RELATIVE_PATH).exists())
                    else:
                        fixtures.CODE.update_state(root, fixture.config("primary", "问题一求解结果.xlsx"), code)
                        self.assertEqual(fixture.read_state(root)["subproblems"]["Q1"]["code"],
                                         "问题一求解/问题一求解.py")

    def test_expected_workbook_is_checked_in_arguments_and_actual_source_before_recovery(self):
        for target in ("结果数据表/问题一/问题一求解结果.xlsx", "问题一求解/问题一敏感性与鲁棒性结果.xlsx",
                       "附件/../结果数据表/问题一/问题一求解结果.xlsx", "结果数据表/../问题一求解/问题一求解结果.xlsx"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                fixture = fixtures.UserExecutionContractTests()
                code = fixture.make_project(root)
                config = fixture.config("primary", target)
                config["expected_workbook"] = target
                fixture.write_code(code, config)
                issues, _ = fixtures.CODE.validate_script(root, code, "primary")
                self.assertTrue(any("expected_workbook" in issue for issue in issues), issues)
                prepare_transaction(root, fixture.read_state(root))
                for supplied in (config, fixture.config("primary", "问题一求解结果.xlsx")):
                    with self.subTest(supplied=supplied["expected_workbook"]):
                        before = tree_bytes(root)
                        with self.assertRaisesRegex(ValueError, "expected_workbook|实际阶段源码配置"):
                            fixtures.CODE.update_state(root, supplied, code)
                        self.assertEqual(tree_bytes(root), before)

    def test_dotdot_stage_declaration_does_not_recover_a_prepared_transaction(self):
        for path in ("附件/../结果数据表/问题一/问题一结果深化分析.xlsx",
                     "结果数据表/../问题一求解/问题一结果深化分析.xlsx"):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                fixture = fixtures.UserExecutionContractTests()
                fixture.make_project(root)
                state = fixture.read_state(root)
                prepare_transaction(root, state)
                state["subproblems"]["Q1"]["result_analysis_workbook"] = path
                fixture.write_state(root, state)
                before = tree_bytes(root)
                with self.assertRaisesRegex(artifact_identity.ArtifactIdentityError, "已退役"):
                    tx.load_state_for_update(root)
                self.assertEqual(tree_bytes(root), before)

    def test_absolute_retired_state_does_not_recover_a_prepared_transaction(self):
        for writer in ("loader", "delivery", "receipt"):
            with self.subTest(writer=writer), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                fixture = fixtures.UserExecutionContractTests()
                code = fixture.make_project(root)
                config = fixture.config("primary", "问题一求解结果.xlsx")
                fixtures.CODE.update_state(root, config, code)
                workbook = fixture.make_primary_workbook(root, code)
                retired = root / "结果数据表/问题一/问题一结果深化分析.xlsx"
                retired.parent.mkdir(parents=True)
                retired.write_bytes(workbook.read_bytes())
                state = fixture.read_state(root)
                prepare_transaction(root, state)
                state["subproblems"]["Q1"]["result_analysis_workbook"] = str(retired)
                fixture.write_state(root, state)
                before = tree_bytes(root)
                if writer == "receipt":
                    result = run_cli("validate_user_execution.py", root, "--workbook", workbook, "--strict", "--write")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertTrue(any(message in result.stdout + result.stderr
                                    for message in ("已退役", "recovery_required")), result.stdout + result.stderr)
                else:
                    with self.assertRaisesRegex(artifact_identity.ArtifactIdentityError, "已退役"):
                        if writer == "loader":
                            tx.load_state_for_update(root)
                        else:
                            fixtures.CODE.update_state(root, config, code)
                self.assertEqual(tree_bytes(root), before)

    def test_retired_symlink_arguments_do_not_recover_before_rejection(self):
        for writer in ("delivery", "receipt"):
            with self.subTest(writer=writer), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                fixture = fixtures.UserExecutionContractTests()
                code = fixture.make_project(root)
                config = fixture.config("primary", "问题一求解结果.xlsx")
                fixtures.CODE.update_state(root, config, code)
                current = fixture.make_primary_workbook(root, code)
                retired_code = root / "问题一求解.py"
                retired_workbook = root / "结果数据表/问题一/问题一求解结果.xlsx"
                retired_workbook.parent.mkdir(parents=True)
                try:
                    retired_code.symlink_to(code)
                    retired_workbook.symlink_to(current)
                except OSError as exc:
                    self.skipTest(f"symlink creation is unavailable: {exc}")
                prepare_transaction(root, fixture.read_state(root))
                before = tree_bytes(root)
                if writer == "delivery":
                    issues, _ = fixtures.CODE.validate_script(root, retired_code, "primary")
                    self.assertTrue(any("已退役" in issue for issue in issues), issues)
                    with self.assertRaisesRegex(artifact_identity.ArtifactIdentityError, "已退役"):
                        fixtures.CODE.update_state(root, config, retired_code)
                else:
                    state = fixture.read_state(root)
                    original = deepcopy(state)
                    for write in (False, True):
                        issues = fixtures.RECEIPT.validate_one(root, retired_workbook, state, write)
                        self.assertTrue(any("已退役" in issue for issue in issues), issues)
                        self.assertEqual(state, original)
                    result = run_cli("validate_user_execution.py", root, "--workbook", retired_workbook, "--strict", "--write")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertTrue(any(message in result.stdout + result.stderr
                                    for message in ("已退役", "recovery_required")), result.stdout + result.stderr)
                self.assertEqual(tree_bytes(root), before)

    def test_project_root_named_like_a_stage_does_not_qualify_a_root_script(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "问题一求解"
            root.mkdir()
            fixture = fixtures.UserExecutionContractTests()
            current = fixture.make_project(root)
            retired = root / "问题一求解.py"
            retired.write_bytes(current.read_bytes())
            before = tree_bytes(root)
            issues, _ = fixtures.CODE.validate_script(root, retired, "primary")
            self.assertTrue(any("已退役根目录" in issue for issue in issues), issues)
            with self.assertRaisesRegex(artifact_identity.ArtifactIdentityError, "已退役根目录"):
                fixtures.CODE.update_state(root, fixture.config("primary", "问题一求解结果.xlsx"), retired)
            self.assertEqual(tree_bytes(root), before)
            issues, config = fixtures.CODE.validate_script(root, current, "primary")
            self.assertEqual(issues, [])
            fixtures.CODE.update_state(root, config, current)
            self.assertEqual(fixture.read_state(root)["subproblems"]["Q1"]["code"],
                             "问题一求解/问题一求解.py")

    def test_explicit_retired_workbook_cli_does_not_recover_a_prepared_transaction(self):
        for relative in ("结果数据表/问题一/问题一求解结果.xlsx", "问题一求解/问题一敏感性与鲁棒性结果.xlsx"):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                fixture = fixtures.UserExecutionContractTests()
                code = fixture.make_project(root)
                current = fixture.make_primary_workbook(root, code)
                retired = root / relative
                retired.parent.mkdir(parents=True, exist_ok=True)
                retired.write_bytes(current.read_bytes())
                prepare_transaction(root, fixture.read_state(root))
                before = tree_bytes(root)
                result = run_cli("validate_user_execution.py", root, "--workbook", retired, "--strict", "--write")
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(any(message in result.stdout + result.stderr
                                    for message in ("已退役", "recovery_required")), result.stdout + result.stderr)
                self.assertEqual(tree_bytes(root), before)

    def test_direct_receipt_api_keeps_supplied_old_state_unchanged(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            fixture = fixtures.UserExecutionContractTests()
            code = fixture.make_project(root)
            workbook = fixture.make_primary_workbook(root, code)
            state = fixture.read_state(root)
            state["subproblems"]["Q1"]["validated_artifact_hashes"] = {"robustness_workbook": "a" * 64}
            original, before = deepcopy(state), tree_bytes(root)
            for write in (False, True):
                issues = fixtures.RECEIPT.validate_one(root, workbook, state, write)
                self.assertTrue(any("robustness_workbook" in issue for issue in issues), issues)
                self.assertEqual(state, original)
                self.assertEqual(tree_bytes(root), before)

    def test_pack_refusal_does_not_create_the_output_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            fixture = fixtures.UserExecutionContractTests()
            fixture.make_project(root)
            state = fixture.read_state(root)
            state["subproblems"]["Q1"]["robustness_workbook"] = None
            fixture.write_state(root, state)
            output = root / "new_output/archive.zip"
            before = tree_bytes(root)
            result = run_cli("hsk_pack_submission.py", root, "--mode", "reproducibility", "--output", output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("robustness_workbook", result.stdout + result.stderr)
            self.assertFalse(output.parent.exists())
            self.assertEqual(tree_bytes(root), before)


if __name__ == "__main__":
    unittest.main()
