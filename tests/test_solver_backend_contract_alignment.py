"""Check current contract fields and bind analysis to an executed primary workbook."""
from copy import deepcopy
from pathlib import Path
import re
import sys
import tempfile
import unittest

import jsonschema
import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_code_delivery as code_delivery
import validate_user_execution as execution
from tests.current_receipt_fixture import (
    deliver_stage, file_hash, instantiate_stage, promote_stage, replace_config,
    run_python_stage, save_state,
)
from tests.current_receipt_smoke import prepare_project

EXECUTION = yaml.safe_load((ROOT / "core/user_execution_contract.yaml").read_text(encoding="utf-8"))
OUTPUT = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
SCHEMA = yaml.safe_load((ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8"))
BINDING = EXECUTION["returned_workbook"]["versioned_receipt"]["analysis_primary_binding"]


def required_fields(stage):
    delivery = EXECUTION["code_delivery"]
    protocol = delivery["run_receipt_protocol"]
    returned = EXECUTION["returned_workbook"]
    config_fields = set(delivery["canonical_required_config_fields"])
    config_fields.update(protocol["stage_required_config_fields"].get(stage, []))
    receipt_fields = set(returned["required_items"])
    if stage == BINDING["stage"]:
        receipt_fields.add(BINDING["field"])
    return config_fields, receipt_fields


def analysis_pair(backend="python"):
    values = {
        "stage": "analysis", "problem_name": "问题一", "code_dependencies": [],
        "run_receipt_protocol_version": "2.0.0", "run_receipt_version": "2.0.0", "run_id": "0" * 32,
        "input_roles": [{"role": "model", "kind": "raw", "format": "bytes"}],
        "input_members": [{"role": "model", "kind": "raw", "format": "bytes",
                           "name": "model.json", "byte_sha256": "a" * 64}],
        "data_sha256": "a" * 64, "solver": "analytic_parameter_sweep", "random_seed": 2026,
        "tolerance": 1e-8, "iteration_or_time_limit": 3,
        "expected_workbook": "问题一求解/问题一结果深化分析.xlsx", "solver_backend": backend,
        BINDING["field"]: "c" * 64, "code_sha256": "d" * 64, "code_bundle_sha256": "e" * 64,
        "execution_owner": "user", "execution_profile": "full_fidelity", "solver_version": "fixture",
        "actual_stop_reason": "all_scenarios_completed", "repetitions_or_scenarios": 3,
        "grid_or_time_range": "declared scenarios", "fallback_used": False, "platform": "fixture",
        **{name: False for name in execution.FALSE_FLAGS},
    }
    config_fields, receipt_fields = required_fields("analysis")
    config = {name: values[name] for name in config_fields}
    receipt = {name: values[name] for name in receipt_fields}
    return config, receipt


class SolverBackendContractAlignmentTests(unittest.TestCase):
    def test_advertised_current_implementation_hash_is_an_active_schema_field(self):
        semantics = OUTPUT["project_sync"]["artifact_hash_semantics"]
        validator = jsonschema.Draft202012Validator({"$ref": "#/$defs/artifact_hashes", "$defs": SCHEMA["$defs"]})
        advertised = []
        for description in semantics.values():
            advertised.extend(re.findall(r"subproblem\.artifact_hashes\.([a-z_]+)", description))
        self.assertIn("primary_code", advertised)
        for field in advertised:
            with self.subTest(field=field):
                self.assertEqual(list(validator.iter_errors({field: "a" * 64})), [])
        self.assertTrue(list(validator.iter_errors({"model": "a" * 64})))

    def test_authority_required_analysis_fields_produce_a_valid_binding(self):
        for backend in ("python", "matlab"):
            with self.subTest(backend=backend):
                config, receipt = analysis_pair(backend=backend)
                self.assertEqual(execution.validate_run_receipt_binding(receipt, config), [])

    def test_declared_analysis_upstream_is_required_in_both_interfaces(self):
        field = BINDING["field"]
        for side in ("config", "receipt"):
            for replacement in (None, "", "not-a-hash"):
                with self.subTest(side=side, replacement=replacement):
                    config, receipt = analysis_pair()
                    target = config if side == "config" else receipt
                    if replacement is None:
                        target.pop(field)
                    else:
                        target[field] = replacement
                    issues = execution.validate_run_receipt_binding(receipt, config)
                    self.assertTrue(any(field in issue for issue in issues), issues)

    def test_analysis_binding_rejects_wrong_hash_but_accepts_hex_case(self):
        config, receipt = analysis_pair()
        field = BINDING["field"]
        receipt[field] = "f" * 64
        self.assertTrue(any(field in issue for issue in execution.validate_run_receipt_binding(receipt, config)))
        receipt[field] = config[field].upper()
        self.assertEqual(execution.validate_run_receipt_binding(receipt, config), [])

    def test_retired_or_missing_versions_cannot_skip_the_current_analysis_binding(self):
        for version in (None, "1.0.0", "1.1.0", "1.2.0", "1.3.0", "1.4.0", "9.9.0"):
            with self.subTest(version=version):
                config, receipt = analysis_pair()
                config["run_receipt_protocol_version"] = receipt["run_receipt_version"] = version
                config.pop(BINDING["field"])
                receipt.pop(BINDING["field"])
                issues = execution.validate_run_receipt_binding(receipt, config)
                self.assertTrue(any("run_receipt" in issue and "2.0.0" in issue for issue in issues), issues)
                self.assertTrue(any(BINDING["field"] in issue for issue in issues), issues)

    def analysis_project(self, root):
        root = Path(root).resolve()
        prepare_project(root, "python")
        primary, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.py",
                                          "问题一求解/问题一求解.py")
        deliver_stage(root, primary)
        candidate = run_python_stage(root, primary, {"model": "model.json"})
        issues, workbook, state = promote_stage(root, candidate)
        self.assertEqual(issues, [])
        entry = state["subproblems"]["Q1"]
        entry.update(result_analysis_requirement_reason="Check the supplied coefficient scenarios",
                     analysis_methods=["参数敏感性"])
        save_state(root, state)
        script, config, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_analysis.py",
            "问题一求解/问题一结果深化分析.py", updates={BINDING["field"]: file_hash(workbook)})
        deliver_stage(root, script)
        candidate = run_python_stage(root, script, {"model": "model.json"})
        issues, analysis, state = promote_stage(root, candidate)
        self.assertEqual(issues, [])
        self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")
        book = openpyxl.load_workbook(analysis, read_only=True, data_only=True)
        try:
            receipt = dict(book["运行配置"].iter_rows(min_row=2, values_only=True))
        finally:
            book.close()
        return state, config, receipt, script, workbook

    def test_code_delivery_binds_declared_upstream_to_current_accepted_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state, config, receipt, script, _ = self.analysis_project(root)
            accepted = config[BINDING["field"]]
            before = deepcopy(state)
            for value, valid in ((accepted, True), (accepted.upper(), True), ("f" * 64, False)):
                with self.subTest(value=value):
                    config[BINDING["field"]] = receipt[BINDING["field"]] = value
                    self.assertEqual(execution.validate_run_receipt_binding(receipt, config), [])
                    script.write_text(replace_config(script.read_text(encoding="utf-8"), config),
                                      encoding="utf-8", newline="\n")
                    issues, _ = code_delivery.validate_script(root, script, "analysis")
                    if valid:
                        self.assertEqual(issues, [])
                    else:
                        self.assertTrue(any("accepted主工作簿" in issue for issue in issues), issues)
            after = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
            self.assertEqual(after, before)

    def test_changed_accepted_file_does_not_become_valid_through_matching_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            _, config, receipt, script, workbook = self.analysis_project(root)
            workbook.write_bytes(b"different upstream bytes")
            self.assertEqual(execution.validate_run_receipt_binding(receipt, config), [])
            issues, _ = code_delivery.validate_script(root, script, "analysis")
            self.assertTrue(any("主工作簿" in issue and "哈希" in issue for issue in issues), issues)


if __name__ == "__main__":
    unittest.main()
