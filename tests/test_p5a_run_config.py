from __future__ import annotations

import ast
import hashlib
import subprocess
import sys
import importlib.util
import tempfile
import unittest
from pathlib import Path

import yaml
from tests import test_user_execution_contract as execution_fixtures

ROOT = Path(__file__).resolve().parents[1]
FALSE_FLAGS = (
    "allow_reduced_data", "allow_coarser_grid", "allow_shorter_horizon",
    "allow_fewer_repetitions", "allow_relaxed_tolerance",
    "allow_silent_solver_fallback",
)
POLICY_FIELDS = {"execution_owner", "execution_profile", *FALSE_FLAGS}


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


CODE = load_module("p5a_validate_code_delivery", ROOT / "scripts" / "validate_code_delivery.py")
RECEIPT = load_module("p5a_validate_user_execution", ROOT / "scripts" / "validate_user_execution.py")


class P5aRunConfigTests(unittest.TestCase):
    def run_config(self) -> dict:
        return {
            "stage": "primary",
            "problem_name": "问题一",
            "input_roles": [{"role": "samples", "kind": "raw", "format": "bytes"}],
            "solver": "test-solver",
            "random_seed": 2026,
            "tolerance": 1e-8,
            "iteration_or_time_limit": "full",
            "expected_workbook": "问题一求解/问题一求解结果.xlsx",
            "solver_backend": "python",
            "run_receipt_protocol_version": "2.0.0",
            "code_dependencies": [],
        }

    def write_script(self, root: Path, name: str, config: dict, *, extra: str = "") -> Path:
        (root / "state").mkdir(exist_ok=True)
        (root / "state/project_state.yaml").write_text(yaml.safe_dump({
            "project": {"evidence_format": "2.0.0", "current_phase": "solve_validate"},
            "execution": {"solver_backend": "python", "solver_backend_selection_reason": "全题审视"},
            "preprocessing": {"decision": "not_needed"},
            "subproblems": {"Q1": {"status": "designed"}},
            "data": {"sources": [{"name": "samples", "path": "附件1.xlsx", "role": "raw"}]},
        }, allow_unicode=True), encoding="utf-8")
        folder = root / "问题一求解"
        folder.mkdir(parents=True, exist_ok=True)
        script = folder / "问题一求解.py"
        data = root / "附件1.xlsx"
        data.write_bytes(b"synthetic input identity fixture")
        config = dict(config)
        script.write_text(
            f"{name} = {config!r}\n{extra}\n"
            "def main():\n    return 0\n\n"
            "if __name__ == '__main__':\n    raise SystemExit(main())\n",
            encoding="utf-8",
        )
        return script

    def test_canonical_run_config_omits_inherited_policy_and_solver_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            script = self.write_script(root, "RUN_CONFIG", self.run_config())
            issues, config = CODE.validate_script(root, script, "primary")
            self.assertEqual(issues, [])
            self.assertNotIn("execution_owner", config)
            self.assertNotIn("execution_profile", config)
            self.assertNotIn("solver_version", config)
            for flag in FALSE_FLAGS:
                self.assertNotIn(flag, config)

    def test_canonical_run_config_requires_explicit_input_roles(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            config = self.run_config()
            config.pop("input_roles")
            script = self.write_script(root, "RUN_CONFIG", config)
            issues, _ = CODE.validate_script(root, script, "primary")
            self.assertTrue(any("input_roles" in issue for issue in issues))

    def test_canonical_run_config_rejects_illegal_policy_override(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            config = self.run_config()
            config["allow_reduced_data"] = True
            script = self.write_script(root, "RUN_CONFIG", config)
            issues, _ = CODE.validate_script(root, script, "primary")
            self.assertTrue(any("不得覆盖全局执行政策" in issue for issue in issues))

    def test_canonical_run_config_accepts_matching_redundant_policy_override(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            config = self.run_config()
            config.update({"execution_owner": "user", "execution_profile": "full_fidelity"})
            config.update({flag: False for flag in FALSE_FLAGS})
            config["solver_version"] = "redundant-runtime-hint"
            script = self.write_script(root, "RUN_CONFIG", config)
            issues, _ = CODE.validate_script(root, script, "primary")
            self.assertEqual(issues, [])

    def test_retired_config_names_are_rejected(self):
        for name in ("FULL_FIDELITY_CONFIG", "FULL_RUN_CONFIG"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                script = self.write_script(root, name, self.run_config())
                issues, _ = CODE.validate_script(root, script, "primary")
                self.assertTrue(any(name in issue and "RUN_CONFIG" in issue for issue in issues), issues)

    def test_delivery_rejects_mixed_config_names(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            script = self.write_script(
                root,
                "RUN_CONFIG",
                self.run_config(),
                extra=f"FULL_RUN_CONFIG = {self.run_config()!r}",
            )
            issues, _ = CODE.validate_script(root, script, "primary")
            self.assertTrue(any("FULL_RUN_CONFIG" in issue for issue in issues), issues)

    def test_receipt_static_reader_rejects_mixed_config_names(self):
        text = (
            f"RUN_CONFIG = {self.run_config()!r}\n"
            f"FULL_FIDELITY_CONFIG = {self.run_config()!r}\n"
        )
        with self.assertRaisesRegex(ValueError, "FULL_FIDELITY_CONFIG"):
            RECEIPT._embedded_config(text)

    def test_cli_write_accepts_run_config_and_leaves_retired_projects_untouched(self):
        for name in ("RUN_CONFIG", "FULL_FIDELITY_CONFIG", "FULL_RUN_CONFIG"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                fixture = execution_fixtures.UserExecutionContractTests()
                script = fixture.make_project(root)
                delivery = [sys.executable, str(ROOT / "scripts/validate_code_delivery.py"),
                            str(root), "--script", str(script), "--write", "--strict"]
                result = subprocess.run(delivery, capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                state = fixture.read_state(root)
                self.assertEqual(state["subproblems"]["Q1"]["primary_execution_status"],
                                 "awaiting_user_execution")
                workbook = fixture.make_primary_workbook(root, script)
                if name != "RUN_CONFIG":
                    script.write_text(script.read_text(encoding="utf-8").replace(
                        "RUN_CONFIG =", f"{name} =", 1), encoding="utf-8")
                    digest = hashlib.sha256(script.read_bytes()).hexdigest()
                    entry = state["subproblems"]["Q1"]
                    entry["primary_code_sha256"] = digest
                    entry["artifact_hashes"]["primary_code"] = digest
                    entry["solver_execution"]["primary"]["bundle_sha256"] = (
                        CODE.STAGE_CODE.stage_code_fingerprint(root, script)["bundle_sha256"])
                    fixture.write_state(root, state)
                (root / "state/.project_transaction.lock").unlink(missing_ok=True)
                before = {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                          for p in root.rglob("*")}
                if name != "RUN_CONFIG":
                    rejected = subprocess.run(delivery, capture_output=True, text=True, check=False)
                    self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
                    self.assertIn(name, rejected.stdout)
                    after = {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                             for p in root.rglob("*")}
                    self.assertEqual(after, before)
                returned = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/validate_user_execution.py"), str(root),
                     "--workbook", str(workbook), "--write", "--strict"],
                    capture_output=True, text=True, check=False,
                )
                if name == "RUN_CONFIG":
                    self.assertEqual(returned.returncode, 0, returned.stdout + returned.stderr)
                    self.assertEqual(fixture.read_state(root)["subproblems"]["Q1"]["primary_execution_status"],
                                     "accepted")
                else:
                    self.assertNotEqual(returned.returncode, 0, returned.stdout)
                    self.assertIn(name, returned.stdout)
                    after = {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                             for p in root.rglob("*")}
                    self.assertEqual(after, before)

    def test_analysis_return_rejects_retired_primary_before_transaction_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture = execution_fixtures.UserExecutionContractTests()
            primary = fixture.make_project(root)
            fixture.accept_primary(root, primary)
            fixture.activate_analysis(root)
            analysis = fixture.make_analysis_code(root)
            issues, config = CODE.validate_script(root, analysis, "analysis")
            self.assertEqual(issues, [])
            CODE.update_state(root, config, analysis)
            workbook = fixture.make_analysis_workbook(root, analysis)
            primary.write_text(primary.read_text(encoding="utf-8").replace(
                "RUN_CONFIG =", "FULL_FIDELITY_CONFIG =", 1), encoding="utf-8")
            marker = root / "transaction-marker.txt"
            marker.write_text("original", encoding="utf-8")
            state = fixture.read_state(root)

            def fail_after_prepare(point):
                if point == "after_journal_prepared":
                    raise RuntimeError("prepared")

            with self.assertRaisesRegex(RuntimeError, "prepared"):
                CODE.PROJECT_TX.commit_project_state(
                    root, state, expected_generation=state["project"]["state_generation"],
                    writes_before_state=[(marker.name, "pending")],
                    failure_hook=fail_after_prepare,
                )
            (root / "state/.project_transaction.lock").unlink(missing_ok=True)
            before = {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                      for p in root.rglob("*")}
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/validate_user_execution.py"), str(root),
                 "--workbook", str(workbook), "--write", "--strict"],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("FULL_FIDELITY_CONFIG", result.stdout)
            after = {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                     for p in root.rglob("*")}
            self.assertEqual(after, before)

    def test_contract_separates_canonical_task_fields_from_inherited_policy(self):
        contract = yaml.safe_load(
            (ROOT / "core" / "user_execution_contract.yaml").read_text(encoding="utf-8")
        )
        delivery = contract["code_delivery"]
        self.assertEqual(delivery["canonical_config_name"], "RUN_CONFIG")
        canonical = set(delivery["canonical_required_config_fields"])
        self.assertFalse(canonical & POLICY_FIELDS)
        self.assertNotIn("solver_version", canonical)
        self.assertIn("input_roles", canonical)
        self.assertNotIn("data_sha256", canonical)
        self.assertEqual(CODE.CONFIG_NAMES, (delivery["canonical_config_name"],))

    def test_pipeline_config_does_not_repeat_execution_policy_fields(self):
        tree = ast.parse(
            (ROOT / "templates" / "code" / "hsk_pipeline" / "main_pipeline.py").read_text(encoding="utf-8")
        )
        pipeline = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "PipelineConfig"
        )
        fields = {
            node.target.id
            for node in pipeline.body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }
        self.assertFalse(fields & POLICY_FIELDS)


if __name__ == "__main__":
    unittest.main()
