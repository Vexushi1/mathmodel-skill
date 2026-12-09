"""Actual auxiliary-role identities, input drift and downstream closure."""
from __future__ import annotations

from copy import deepcopy
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import yaml
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import execution_protocol as protocol
import stage_code
import stage_inputs
import sync_project
import runtime_assurance
import validate_user_execution as receipts
from artifact_fingerprint import combined_hash, sha256_file
from tests.v11_web_app_packet import CATALOG, material_files
from tests.audit_auxiliary_smoke import prepare_project, deliver_stage, run_smoke
from tests.test_audit_closure_regressions import project_bytes
from tests.test_solver_backend_end_to_end import save_state, file_hash
from tests.test_audit_package_completeness import archive, VALIDATOR
from tests.current_receipt_fixture import run_python_stage, promote_stage
from project_transaction import ReadSetConflictError
from submission_requirements import reproducibility_requirements


class AuxiliaryInputProtocolTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.state = prepare_project(self.root, "python")
        self.state, self.code, self.config, _ = deliver_stage(self.root, "python", "primary", self.state)

    def observation(self, config=None, state=None):
        state = state or self.state
        observed = stage_inputs.observe_inputs(self.root, config or self.config, state)
        observed["issues"].extend(stage_inputs.auxiliary_identity_issues(
            observed, state["subproblems"]["Q1"]["solver_execution"]["primary"]))
        return observed

    def locator_state(self, paths):
        state = deepcopy(self.state)
        sources = [row for row in state["data"]["sources"] if row["name"] != "constraints"]
        sources.extend({"name": name, "path": path} for name, path in paths.items())
        state["data"]["sources"] = sources
        return state

    def test_base_identity_is_unchanged_and_all_input_paths_are_visible(self):
        row = self.observation()
        self.assertEqual(row["issues"], [])
        member, = [item for item in row["trusted_members"] if item["kind"] == "preprocessing_workbook"]
        self.assertEqual(member["byte_sha256"], self.state["preprocessing"]["workbook_sha256"])
        self.assertEqual(set(row["paths"]), {self.state["preprocessing"]["workbook"], "constraints.json"})

    def test_writer_rejects_auxiliary_wrong_stage_or_version_without_mutation(self):
        import validate_code_delivery
        for updates in ({"stage": "preprocessing"}, {"run_receipt_protocol_version": "1.1.0"}):
            with self.subTest(updates=updates):
                before = project_bytes(self.root)
                with self.assertRaises(ValueError):
                    validate_code_delivery.update_state(self.root, {**self.config, **updates}, self.code)
                self.assertEqual(project_bytes(self.root), before)

    def test_no_auxiliary_declaration_keeps_accepted_xlsx_identity(self):
        config = deepcopy(self.config)
        config["input_roles"] = [row for row in config["input_roles"] if row["kind"] != "auxiliary"]
        observed = stage_inputs.observe_inputs(self.root, config, self.state)
        self.assertEqual(observed["issues"], [])
        self.assertEqual(observed["paths"], [self.state["preprocessing"]["workbook"]])
        self.assertNotIn("auxiliary_data_sha256", observed)

    def test_unsupported_version_or_partial_fields_fail_closed(self):
        cases = [{**self.config, "run_receipt_protocol_version": value} for value in ("1.0.0", "1.1.0", "1.3.0", "1.4.0", "3.0.0", None)]
        cases += [{**self.config, "input_roles": value} for value in ([], None, "constraints", [{}])]
        cases += [{**self.config, "stage": "preprocessing"}, {**self.config, "data_identity_mode": "combined"}]
        for config in cases:
            with self.subTest(config=config), self.assertRaises((ValueError, TypeError)):
                self.observation(config)

    def test_auxiliary_mutation_and_deletion_are_not_silently_ignored(self):
        path = self.root / "constraints.json"
        path.write_text("{}", encoding="utf-8")
        self.assertTrue(self.observation()["issues"])
        path.unlink()
        with self.assertRaises(ValueError):
            self.observation()

    def test_missing_or_changed_preprocessing_is_also_rejected(self):
        path = self.root / self.state["preprocessing"]["workbook"]
        book = load_workbook(path)
        book.properties.description = "changed accepted bytes"
        book.save(path)
        book.close()
        self.assertTrue(self.observation()["issues"])
        path.unlink()
        with self.assertRaises(ValueError):
            self.observation()

    def test_bad_paths_duplicate_base_and_covered_raw_sources_are_rejected(self):
        for path in ("../outside.json", "/tmp/x", "C:/x", "./constraints.json", "CONSTRAINTS.json",
                     self.state["preprocessing"]["workbook"], "data/raw.csv"):
            with self.subTest(path=path):
                state = self.locator_state({"constraints": path})
                try:
                    observed = self.observation(state=state)
                except ValueError:
                    continue
                self.assertTrue(observed["issues"], observed)
        config = deepcopy(self.config)
        config["input_roles"].append(deepcopy(config["input_roles"][-1]))
        with self.assertRaises(ValueError):
            self.observation(config)

    def test_hardlink_alias_is_not_a_second_input(self):
        alias = self.root / "alias.json"
        os.link(self.root / "constraints.json", alias)
        config = deepcopy(self.config)
        config["input_roles"].append({"role": "alias", "kind": "auxiliary", "format": "bytes"})
        state = self.locator_state({"constraints": "constraints.json", "alias": "alias.json"})
        with self.assertRaises(ValueError):
            self.observation(config, state)
        alias.unlink()
        os.link(self.root / self.state["preprocessing"]["workbook"], alias)
        with self.assertRaises(ValueError):
            self.observation(state=self.locator_state({"constraints": "alias.json"}))

    def test_symbolic_alias_is_rejected_before_reading(self):
        alias = self.root / "alias.json"
        try:
            alias.symlink_to(self.root / "constraints.json")
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows runner does not grant symlink creation")
            raise
        with self.assertRaises(ValueError):
            self.observation(state=self.locator_state({"constraints": "alias.json"}))

    def test_multiple_auxiliaries_keep_digest_when_locators_are_reordered(self):
        (self.root / "second.json").write_text('{"right_hand_side_offset":1}', encoding="utf-8")
        config = deepcopy(self.config)
        config["input_roles"].append({"role": "second", "kind": "auxiliary", "format": "bytes"})
        state = self.locator_state({"constraints": "constraints.json", "second": "second.json"})
        first = stage_inputs.observe_inputs(self.root, config, state)
        state["data"]["sources"].reverse()
        second = stage_inputs.observe_inputs(self.root, config, state)
        self.assertEqual(first["issues"], [])
        self.assertEqual(first["auxiliary_data_sha256"], second["auxiliary_data_sha256"])
        self.assertEqual(first["semantic_auxiliary_data_sha256"], second["semantic_auxiliary_data_sha256"])

    def test_receipt_role_binding_and_version_downgrade(self):
        observed = self.observation()
        metadata = {field: self.config[field] for field in receipts.RUN_RECEIPT_ECHO_FIELDS}
        metadata.update(run_receipt_version="2.0.0", solver_backend="python", code_bundle_sha256="a"*64,
                        input_members=json.dumps(observed["input_members"]), data_sha256=observed["data_sha256"],
                        auxiliary_data_sha256=observed["auxiliary_data_sha256"])
        self.assertEqual(receipts.validate_run_receipt_binding(metadata, self.config), [])
        self.assertEqual(protocol.role_receipt_issues(metadata, observed), [])
        for field, value in (("input_members", "not json"), ("input_members", '"constraints.json"'),
                             ("input_members", "[]"), ("auxiliary_data_sha256", "0"*64)):
            with self.subTest(field=field, value=value):
                self.assertTrue(protocol.role_receipt_issues({**metadata, field: value}, observed))
        for version in ("1.1.0", "1.2.0", None):
            self.assertTrue(receipts.validate_run_receipt_binding({**metadata, "run_receipt_version": version}, self.config))
        for field in ("input_members", "auxiliary_data_sha256"):
            self.assertTrue(protocol.role_receipt_issues({k:v for k,v in metadata.items() if k != field}, observed))

    def test_current_config_mutation_is_subject_to_parser_guards(self):
        self.code.write_text(self.code.read_text(encoding="utf-8") + "\nRUN_CONFIG['tolerance'] = 1\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            stage_code.parse_stage_config(self.code)

    def test_read_only_input_observation_never_refreshes_expected_hashes(self):
        (self.root / "constraints.json").write_text("{}", encoding="utf-8")
        before = project_bytes(self.root)
        self.assertTrue(self.observation()["issues"])
        self.assertEqual(project_bytes(self.root), before)

    def test_matlab_current_instantiation_static_checks_and_bundle_work(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = prepare_project(root, "matlab")
            state, code, config, native = deliver_stage(root, "matlab", "primary", state)
            self.assertEqual(config["run_receipt_protocol_version"], "2.0.0")
            self.assertEqual(stage_code.validate_stage_binding(root, state["subproblems"]["Q1"], "primary", project_backend="matlab"), [])
            self.assertNotEqual(native.get("status"), "passed")

    def _run_drift(self, insertion, expected):
        marker = '    return run.write(tables)'
        text = self.code.read_text(encoding="utf-8")
        self.assertEqual(text.count(marker), 1)
        self.code.write_text(text.replace(marker, insertion + "\n" + marker), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(self.code), "--input",
            f"model={self.root / self.state['preprocessing']['workbook']}", "--input",
            f"constraints={self.root / 'constraints.json'}"], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("SyntaxError", result.stderr)
        self.assertIn(expected, result.stderr)
        self.assertFalse(list((self.root / "_candidates").glob("*/问题一求解结果.xlsx")))

    def test_native_python_detects_input_change_before_receipt(self):
        self._run_drift('    (run.root / "constraints.json").write_text("{}", encoding="utf-8")', "changed")

    def test_native_python_detects_source_change_before_receipt(self):
        self._run_drift('    run.code.write_text(run.code.read_text(encoding="utf-8") + "\\n# changed", encoding="utf-8")', "Source bundle changed")


class AuxiliaryDownstreamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.smoke = run_smoke(self.root, "python")
        self.state = yaml.safe_load((self.root / "state/project_state.yaml").read_text(encoding="utf-8"))

    def test_native_python_primary_analysis_and_preprocessing_preservation(self):
        self.assertTrue(self.smoke["auxiliary_changes_answer"])
        self.assertTrue(self.smoke["primary_preserved"])
        self.assertTrue(self.smoke["preprocessing_preserved"])

    def test_runtime_qualifies_current_then_rejects_unsynced_auxiliary_drift(self):
        self.assertIn("validated_results", runtime_assurance.hydrate_project_context(self.root)["verified_artifacts"])
        (self.root / "constraints.json").write_text("{}", encoding="utf-8")
        before = project_bytes(self.root)
        self.assertNotIn("accepted_solution_workbook", runtime_assurance.hydrate_project_context(self.root)["verified_artifacts"])
        self.assertEqual(before, project_bytes(self.root))

    def test_receipt_revalidation_does_not_promote_changed_auxiliary(self):
        entry = self.state["subproblems"]["Q1"]
        old_validated = deepcopy(entry["validated_artifact_hashes"])
        before = deepcopy(self.state)
        (self.root / "constraints.json").unlink()
        issues = receipts.validate_one(self.root, self.root / entry["solution_workbook"], self.state, False)
        self.assertTrue(any("验收资料不完整" in issue or "input" in issue.lower() or "实际输入" in issue for issue in issues), issues)
        self.assertEqual(self.state, before)
        self.assertEqual(entry["validated_artifact_hashes"], old_validated)
        self.assertNotIn("accepted_solution_workbook", runtime_assurance.hydrate_project_context(self.root)["verified_artifacts"])

    def test_snapshot_input_issue_causes_data_stale_without_revoking_model_approval(self):
        entry = self.state["subproblems"]["Q1"]
        entry.update(model_challenge_status="passed", human_model_approval_status="approved")
        snapshot = {"artifact_hashes": deepcopy(entry["validated_artifact_hashes"]),
                    "primary_code_sha256": entry["primary_code_sha256"], "analysis_code_sha256": entry["analysis_code_sha256"],
                    "project_backend": "python", "solver_execution_observed": {}}
        for stage, field in (("primary", "code"), ("analysis", "result_analysis_code")):
            snapshot["solver_execution_observed"][stage] = {"backend": "python", "entrypoint": entry[field],
                "bundle_sha256": entry["solver_execution"][stage]["bundle_sha256"], "inputs": {"issues": []}}
        snapshot["solver_execution_observed"]["primary"]["inputs"]["issues"] = ["actual auxiliary hash changed"]
        events = sync_project._snapshot_transition_events(entry, snapshot)
        self.assertIn("data_changed", events)
        sync_project.STATE_TRANSITIONS.apply_transition(self.state, event="data_changed", source_question="Q1",
                                                       contract=sync_project.STATE_TRANSITION_CONTRACT)
        self.assertIn("solution_workbook", entry["stale_layers"])
        self.assertEqual(entry["human_model_approval_status"], "approved")

    def test_analysis_only_input_event_preserves_primary(self):
        before = deepcopy(self.state["subproblems"]["Q1"])
        sync_project.STATE_TRANSITIONS.apply_transition(self.state, event="analysis_inputs_changed", source_question="Q1",
                                                       contract=sync_project.STATE_TRANSITION_CONTRACT)
        after = self.state["subproblems"]["Q1"]
        self.assertEqual(after["primary_execution_status"], before["primary_execution_status"])
        self.assertEqual(after["data_hash"], before["data_hash"])
        self.assertNotIn("solution_workbook", after["stale_layers"])

    def test_actual_sync_observes_auxiliary_drift_without_washing_accepted_identity(self):
        before = project_bytes(self.root)
        current = sync_project.synchronize(self.root)
        # This fixture exercises numerical provenance, not full model/framework qualification.
        observed = current["questions"]["Q1"]["solver_execution_observed"]
        self.assertEqual(observed["primary"]["inputs"]["issues"], [])
        self.assertIn("constraints.json", observed["primary"]["inputs"]["paths"])
        self.assertEqual(project_bytes(self.root), before)
        (self.root / "constraints.json").write_text("{}", encoding="utf-8")
        before = project_bytes(self.root)
        report = sync_project.synchronize(self.root)
        self.assertTrue(report["questions"]["Q1"]["solver_execution_observed"]["primary"]["inputs"]["issues"])
        self.assertTrue(any(row["event"] == "data_changed" for row in report["state_transitions"]))
        self.assertEqual(project_bytes(self.root), before)

    def test_migration_preview_archives_all_inputs_and_rejects_changed_auxiliary(self):
        import project_solver_backend
        before = project_bytes(self.root)
        report = project_solver_backend.preview_migration(self.root, target_backend="matlab", reason="Synthetic input archive test")
        self.assertEqual(report["status"], "ready_for_review", report["issues"])
        self.assertEqual(report["expected_file_hashes"]["constraints.json"], file_hash(self.root / "constraints.json"))
        for row in report["stages"]:
            if row["active"]:
                self.assertIn("constraints.json", row["inputs"])
        self.assertEqual(project_bytes(self.root), before)
        (self.root / "constraints.json").write_text("{}", encoding="utf-8")
        before = project_bytes(self.root)
        report = project_solver_backend.preview_migration(self.root, target_backend="matlab", reason="Synthetic input archive test")
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(project_bytes(self.root), before)

    def test_input_or_source_changed_during_quality_recheck_cannot_be_accepted(self):
        for stage in ("primary", "analysis"):
            for target_kind in ("input", "source"):
                with self.subTest(stage=stage, target=target_kind):
                    state = deepcopy(self.state)
                    entry = state["subproblems"]["Q1"]
                    old_validated = deepcopy(entry["validated_artifact_hashes"])
                    target = self.root / ("constraints.json" if target_kind == "input" else entry["code" if stage == "primary" else "result_analysis_code"])
                    old_bytes = target.read_bytes()
                    owner = receipts.NUMERICAL_VALIDATION if stage == "primary" else receipts
                    name = "validate_primary_numerical_evidence" if stage == "primary" else "analysis_passed"
                    original = getattr(owner, name)
                    def changed(*args, **kwargs):
                        result = original(*args, **kwargs)
                        target.write_bytes(old_bytes + b"\n# changed during quality read\n")
                        return result
                    try:
                        with patch.object(owner, name, side_effect=changed), self.assertRaises(ReadSetConflictError):
                            receipts.validate_one(self.root, self.root / entry["solution_workbook" if stage == "primary" else "result_analysis_workbook"], state, False)
                        self.assertEqual(entry[f"{stage}_execution_status"], "accepted")
                        self.assertEqual(entry["validated_artifact_hashes"], old_validated)
                    finally:
                        target.write_bytes(old_bytes)

    def test_reproducibility_includes_auxiliary_and_rejects_omission(self):
        from tests.current_package_fixture import attach_package_paper, compile_fixture
        from tests.current_paper_fixture import scalar_approval, scalar_framework, scalar_identity

        entry = self.state["subproblems"]["Q1"]
        original = {entry[field]: (self.root / entry[field]).read_bytes()
                    for field in ("solution_workbook", "result_analysis_workbook")}
        identity = scalar_identity(input_source=self.state["preprocessing"]["workbook"], preprocessing="project_level")
        identity["objective"]["expression"] = "a*x=b+offset"
        identity["parameters"].append({"id": "P3", "symbol": "offset", "unit": "1"})
        identity["data_scope"].append({"id": "D2", "source": "constraints.json", "role": "right-hand-side offset"})
        entry.update(scalar_approval(identity))
        (self.root / "模型论文框架.md").write_text(scalar_framework(identity), encoding="utf-8")
        for holder in (self.state["preprocessing"], *entry["solver_execution"].values()):
            for member in holder["input_members"]:
                member["distributable"] = True
        save_state(self.root, self.state)
        self.state = attach_package_paper(self.root, 1, value="4")
        (self.root / "数据预处理/data_process.m").write_text("% synthetic package only", encoding="utf-8")
        compile_fixture(self.root, self.state)
        self.assertEqual({name: (self.root / name).read_bytes() for name in original}, original)
        required, issues = reproducibility_requirements(self.root, self.state)
        self.assertEqual(issues, [])
        self.assertIn("constraints.json", required)
        good = archive(self.root)
        self.assertEqual(VALIDATOR.validate_package(self.root, good)["status"], "passed")
        bad = archive(self.root, omit=["constraints.json"])
        self.assertNotEqual(VALIDATOR.validate_package(self.root, bad)["status"], "passed")


class InputIdentityBaselineTests(unittest.TestCase):
    """Characterize original attachments and accepted workbooks for the v12 input cutover."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        material = yaml.safe_load(CATALOG.read_bytes())["materials"]["observations"]
        self.raw = self.root / material["path"]
        self.raw.write_bytes(material_files(material)[material["path"]])

    def observe(self, roles, *, state=None, preprocessed=False):
        headers = self.rows(self.raw)[0]
        policy = {"format": "xlsx", "sheet": "校准试验", "keys": [headers[0]],
                  "fields": [{"name": name, "type": "number", "unit": "min" if i == 0 else "L"}
                             for i, name in enumerate(headers)]}
        config = {"stage": "primary", "run_receipt_protocol_version": "2.0.0",
                  "input_roles": [dict(policy, role=name, kind="preprocessing_workbook" if preprocessed else "raw")
                                  for name in sorted(roles)]}
        state = deepcopy(state or {"project": {"evidence_format": "2.0.0"}})
        state["data"] = {"sources": [{"name": name, "path": path.relative_to(self.root).as_posix()}
                                     for name, path in roles.items()]}
        return stage_inputs.observe_inputs(self.root, config, state)

    def variant(self, *, first_litres=60):
        """Repack the frozen workbook with a taller header and an explicitly chosen B2."""
        result = BytesIO()
        with ZipFile(self.raw) as source, ZipFile(result, "w") as target:
            for name in sorted(source.namelist()):
                data = source.read(name)
                if name == "xl/worksheets/sheet1.xml":
                    header = b'<row r="1">'
                    cell = b'<c r="B2" t="n"><v>60</v></c>'
                    self.assertEqual(data.count(header), 1)
                    self.assertEqual(data.count(cell), 1)
                    data = data.replace(header, b'<row r="1" ht="24" customHeight="1">')
                    data = data.replace(cell, f'<c r="B2" t="n"><v>{first_litres}</v></c>'.encode())
                info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                info.create_system = 0
                info.external_attr = 0x20
                target.writestr(info, data)
        return result.getvalue()

    @staticmethod
    def rows(path):
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            return tuple(workbook["校准试验"].values)
        finally:
            workbook.close()

    def test_original_attachment_rename_and_move(self):
        original = self.observe({"calibration": self.raw})
        original_hash = sha256_file(self.raw)
        for new_path in ["附件1 (1).xlsx", "数据/附件1_校准.xlsx"]:
            with self.subTest(new_path=new_path):
                moved = self.root / new_path
                moved.parent.mkdir(exist_ok=True)
                self.raw.rename(moved)
                try:
                    # The table policy is fixed from the same actual header bytes.
                    original_path = self.raw
                    self.raw = moved
                    row = self.observe({"calibration": moved})
                    self.assertEqual(sha256_file(moved), original_hash)
                    self.assertEqual(row["issues"], [])
                    self.assertEqual(row["data_sha256"], original["data_sha256"])
                    self.assertEqual(row["semantic_data_sha256"], original["semantic_data_sha256"])
                finally:
                    self.raw = original_path
                    moved.rename(self.raw)

    def test_original_attachment_resave_and_value_change(self):
        original = self.observe({"calibration": self.raw})
        old_rows = self.rows(self.raw)
        self.assertEqual(len(old_rows), 8)
        self.assertEqual({len(row) for row in old_rows}, {2})
        self.assertEqual(old_rows[1], (0, 60))
        variants = [(60, self.variant()), (600, self.variant(first_litres=600))]
        for litres, content in variants:
            with self.subTest(first_litres=litres):
                self.raw.write_bytes(content)
                self.assertEqual(self.rows(self.raw), (old_rows[0], (0, litres), *old_rows[2:]))
                row = self.observe({"calibration": self.raw})
                self.assertNotEqual(row["data_sha256"], original["data_sha256"])
                self.assertEqual(row["semantic_data_sha256"] == original["semantic_data_sha256"], litres == 60)

    def test_enumeration_and_role_assignment_have_distinct_meanings(self):
        other = self.root / "复核.xlsx"
        other.write_bytes(self.variant(first_litres=600))
        roles = {"calibration": self.raw, "recheck": other}
        original = self.observe(roles)
        cases = (("原顺序", roles, {"calibration": 60, "recheck": 600}, True),
                 ("只改枚举顺序", dict(reversed(roles.items())), {"calibration": 60, "recheck": 600}, True),
                 ("交换实际用途", {"calibration": other, "recheck": self.raw}, {"calibration": 600, "recheck": 60}, False))
        for name, assignment, expected_values, same in cases:
            with self.subTest(name=name):
                self.assertEqual({role: self.rows(path)[1][1] for role, path in assignment.items()}, expected_values)
                row = self.observe(assignment)
                self.assertEqual(row["issues"], [])
                self.assertEqual(row["semantic_data_sha256"] == original["semantic_data_sha256"], same)
                self.assertEqual(row["data_sha256"] == original["data_sha256"], same)

    def test_accepted_preprocessing_workbook_requires_identical_bytes(self):
        relative = "数据预处理/数据预处理结果.xlsx"
        accepted = self.root / relative
        accepted.parent.mkdir()
        accepted.write_bytes(self.raw.read_bytes())
        digest = sha256_file(accepted)
        state = {"project": {"evidence_format": "2.0.0"},
                 "preprocessing": {"decision": "project_level", "status": "accepted",
                                   "quality_status": "passed", "workbook": relative, "workbook_sha256": digest}}
        original = self.observe({"calibration": accepted}, state=state, preprocessed=True)
        self.assertEqual(original["issues"], [])
        accepted.write_bytes(self.variant())
        self.assertEqual(self.rows(accepted), self.rows(self.raw))
        row = self.observe({"calibration": accepted}, state=state, preprocessed=True)
        self.assertNotEqual(row["data_sha256"], original["data_sha256"])
        self.assertTrue(any("preprocessing workbook bytes" in issue for issue in row["issues"]))
        self.assertEqual(state["preprocessing"]["workbook_sha256"], digest)


if __name__ == "__main__":
    unittest.main()
