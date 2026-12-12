from __future__ import annotations

import copy
import hashlib
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = str(ROOT / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import artifact_identity as ARTIFACT_IDENTITY
from tests import test_user_execution_contract as user_execution_fixture


def load_module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


SYNC = load_module("v900_phase_e_sync", "scripts/sync_project.py")
STATE_VALIDATION = load_module("v900_phase_e_state_validation", "scripts/validate_project_state.py")
RUNTIME = load_module("v900_phase_e_runtime", "scripts/runtime_assurance.py")
CODE = load_module("v900_phase_e_code_delivery", "scripts/validate_code_delivery.py")
TRANSITIONS = load_module("v900_phase_e_transitions", "scripts/state_transitions.py")
CONTRACT = yaml.safe_load((ROOT / "core/state_transition_contract.yaml").read_text(encoding="utf-8"))


class CurrentIdentityContainerTests(unittest.TestCase):
    def test_invalid_hash_container_shapes_raise_artifact_identity_error(self):
        for value in (True, False, "broken", 0, "", [], [("primary_code", "a" * 64)]):
            with self.subTest(value=value), self.assertRaisesRegex(ARTIFACT_IDENTITY.ArtifactIdentityError, "mapping"):
                ARTIFACT_IDENTITY.normalize_artifact_hashes(value)
        self.assertEqual(ARTIFACT_IDENTITY.normalize_artifact_hashes(None), {})
        self.assertEqual(ARTIFACT_IDENTITY.normalize_artifact_hashes({}), {})

    def test_invalid_stale_containers_and_members_are_not_coerced(self):
        for value in (True, False, "primary_code", 0, "", {}, [True], [1]):
            with self.subTest(value=value), self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError):
                ARTIFACT_IDENTITY.normalize_stale_layers(value)
        for value in (None, [], (), set()):
            with self.subTest(value=value):
                self.assertEqual(ARTIFACT_IDENTITY.normalize_stale_layers(value), [])
        self.assertEqual(ARTIFACT_IDENTITY.normalize_stale_layers({"primary_code", "framework"}),
                         ["framework", "primary_code"])

    def test_retired_hash_key_rejects_presence_even_when_empty_or_equal(self):
        for value in (None, "", "a" * 64, "b" * 64):
            with self.subTest(value=value), self.assertRaisesRegex(ARTIFACT_IDENTITY.ArtifactIdentityError, "model"):
                ARTIFACT_IDENTITY.normalize_artifact_hashes({"model": value, "primary_code": "a" * 64})

    def test_current_hashes_preserve_values_without_an_alias(self):
        values = {"primary_code": "A" * 64, "analysis_code": None}
        self.assertEqual(ARTIFACT_IDENTITY.normalize_artifact_hashes(values), values)
        self.assertIsNot(ARTIFACT_IDENTITY.normalize_artifact_hashes(values), values)

    def test_removed_fallback_keyword_is_not_a_current_api(self):
        for value in (None, "", "a" * 64):
            with self.subTest(value=value), self.assertRaises(TypeError):
                ARTIFACT_IDENTITY.normalize_artifact_hashes({}, legacy_primary_fallback=value)

    def test_state_validator_reports_retired_hashes_without_using_a_fallback(self):
        current, validated, issues = STATE_VALIDATION._normalized_hashes(
            {"model_hash": "c" * 64, "validated_model_hash": "c" * 64}
        )
        self.assertTrue(any("model_hash" in issue for issue in issues), issues)
        self.assertEqual(current, {})
        self.assertEqual(validated, {})

    def test_stale_model_layer_is_rejected(self):
        with self.assertRaisesRegex(ARTIFACT_IDENTITY.ArtifactIdentityError, "model"):
            ARTIFACT_IDENTITY.normalize_stale_layers(["model", "framework"])


class StageArtifactNameTests(unittest.TestCase):
    def test_retired_analysis_identity_rejects_presence_in_each_container(self):
        current = "问题一求解/问题一结果深化分析.xlsx"
        variants = [
            {"robustness_workbook": value, "result_analysis_workbook": current}
            for value in (None, "", current, "different.xlsx")
        ]
        for container in ("artifact_hashes", "validated_artifact_hashes"):
            variants.extend({container: {"robustness_workbook": value,
                                         "result_analysis_workbook": "a" * 64}}
                            for value in (None, "", "a" * 64, "b" * 64))
        variants.append({"stale_layers": ["robustness_workbook"]})
        for entry in variants:
            with self.subTest(entry=entry):
                entry["result_analysis_status"] = "not_required"
                state = {"subproblems": {"Q1": entry}}
                before = copy.deepcopy(state)
                with self.assertRaisesRegex(ARTIFACT_IDENTITY.ArtifactIdentityError, "robustness_workbook"):
                    ARTIFACT_IDENTITY.validate_project_artifact_names(state)
                with self.assertRaisesRegex(RUNTIME.ProjectStateShapeError, "robustness_workbook"):
                    RUNTIME.validate_consumed_state_shapes(state)
                self.assertTrue(ARTIFACT_IDENTITY.entry_issues(entry))
                self.assertEqual(state, before)

    def test_direct_hash_and_stale_readers_reject_retired_analysis_key(self):
        for digest in (None, "", "a" * 64):
            with self.subTest(digest=digest), self.assertRaisesRegex(
                    ARTIFACT_IDENTITY.ArtifactIdentityError, "robustness_workbook"):
                ARTIFACT_IDENTITY.normalize_artifact_hashes({"robustness_workbook": digest})
        with self.assertRaisesRegex(ARTIFACT_IDENTITY.ArtifactIdentityError, "robustness_workbook"):
            ARTIFACT_IDENTITY.normalize_stale_layers(["robustness_workbook"])

    def test_retired_stage_paths_are_rejected_without_changing_the_entry(self):
        for field, path in (
            ("code", "问题一求解.py"),
            ("result_analysis_code", "问题一结果深化分析.py"),
            ("solution_workbook", "结果数据表/问题一/问题一求解结果.xlsx"),
            ("result_analysis_workbook", "问题一求解/问题一敏感性与鲁棒性结果.xlsx"),
            ("matlab_script", "结果数据表/问题一/q1_plot.m"),
            ("plot_script", "结果数据表/问题一/q1_plot.py"),
            ("result_analysis_report", "结果数据表/问题一/问题一结果深化分析.md"),
            ("result_analysis_workbook", "附件/../结果数据表/问题一/问题一结果深化分析.xlsx"),
            ("solution_workbook", "结果数据表/../问题一求解/问题一求解结果.xlsx"),
            ("code", "附件/../问题一求解.py"),
        ):
            with self.subTest(field=field):
                entry = {field: path}
                with self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError) as caught:
                    ARTIFACT_IDENTITY.validate_artifact_names(entry, scope="Q1")
                self.assertEqual(caught.exception.field, f"Q1.{field}")
                self.assertEqual(entry, {field: path})
                self.assertTrue(ARTIFACT_IDENTITY.entry_issues(entry))

    def test_current_outputs_and_independently_named_inputs_remain_usable(self):
        state = {"project": {"evidence_format": "not_checked_here"}, "subproblems": {"Q1": {
            "code": "问题一求解/问题一求解.py",
            "result_analysis_code": "问题一求解/问题一结果深化分析.py",
            "solution_workbook": "问题一求解/问题一求解结果.xlsx",
            "result_analysis_workbook": "问题一求解/问题一结果深化分析.xlsx",
            "artifact_hashes": {"result_analysis_workbook": "a" * 64},
            "stale_layers": ["result_analysis_workbook"],
            "input_roles": [{"role": "robustness_workbook", "path": "附件/问题一敏感性与鲁棒性结果.xlsx"}],
            "data_paths": ["结果数据表/问题一/输入.xlsx"],
            "code_dependencies": [{"path": "附件/问题一求解.py", "sha256": "b" * 64}],
        }}}
        before = copy.deepcopy(state)
        ARTIFACT_IDENTITY.validate_project_artifact_names(state)
        RUNTIME.validate_consumed_state_shapes(state)
        self.assertEqual(state, before)
        ARTIFACT_IDENTITY.validate_project_artifact_names({})

    def test_absolute_stage_names_use_the_project_root_without_scanning_its_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "结果数据表"
            for field, relative in (("code", "问题一求解.py"),
                                    ("result_analysis_workbook", "结果数据表/问题一/问题一结果深化分析.xlsx")):
                with self.subTest(field=field):
                    state = {"subproblems": {"Q1": {field: str(root / relative)}}}
                    before = copy.deepcopy(state)
                    with self.assertRaisesRegex(ARTIFACT_IDENTITY.ArtifactIdentityError, "已退役"):
                        ARTIFACT_IDENTITY.validate_project_artifact_names(state, project_root=root)
                    with self.assertRaisesRegex(RUNTIME.ProjectStateShapeError, "已退役"):
                        RUNTIME.validate_consumed_state_shapes(state, project_root=root)
                    self.assertEqual(state, before)
            state = {"subproblems": {"Q1": {
                "code": str(root / "问题一求解/问题一求解.py"),
                "result_analysis_workbook": str(root / "问题一求解/问题一结果深化分析.xlsx"),
            }}}
            ARTIFACT_IDENTITY.validate_project_artifact_names(state, project_root=root)
            RUNTIME.validate_consumed_state_shapes(state, project_root=root)


class ActiveAliasRetirementTests(unittest.TestCase):
    def test_active_invalid_containers_fail_without_partial_mutation(self):
        for field in ("artifact_hashes", "validated_artifact_hashes", "stale_layers"):
            with self.subTest(field=field):
                entry = {field: True}
                before = copy.deepcopy(entry)
                with self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError):
                    ARTIFACT_IDENTITY.canonicalize_entry_hashes(entry)
                self.assertEqual(entry, before)

    def test_active_canonicalization_rejects_legacy_model_alias_even_when_equal(self):
        digest = "a" * 64
        entry = {
            "artifact_hashes": {"model": digest, "primary_code": digest},
            "validated_artifact_hashes": {"primary_code": digest},
        }
        before = copy.deepcopy(entry)
        with self.assertRaisesRegex(
            ARTIFACT_IDENTITY.ArtifactIdentityError,
            "model.*已退役",
        ):
            ARTIFACT_IDENTITY.canonicalize_entry_hashes(entry)
        self.assertEqual(entry, before)

    def test_active_canonicalization_rejects_legacy_hash_fallbacks(self):
        digest = "b" * 64
        for field in ("model_hash", "validated_model_hash"):
            with self.subTest(field=field):
                entry = {field: digest}
                before = copy.deepcopy(entry)
                with self.assertRaisesRegex(
                    ARTIFACT_IDENTITY.ArtifactIdentityError,
                    "已退役",
                ):
                    ARTIFACT_IDENTITY.canonicalize_entry_hashes(entry)
                self.assertEqual(entry, before)

    def test_active_canonicalization_rejects_legacy_stale_model_layer(self):
        entry = {"stale_layers": ["model", "framework"]}
        before = copy.deepcopy(entry)
        with self.assertRaisesRegex(
            ARTIFACT_IDENTITY.ArtifactIdentityError,
            "已退役层model",
        ):
            ARTIFACT_IDENTITY.canonicalize_entry_hashes(entry)
        self.assertEqual(entry, before)

    def test_active_canonicalization_accepts_already_canonical_state(self):
        digest = "d" * 64
        entry = {
            "artifact_hashes": {"primary_code": digest},
            "validated_artifact_hashes": {"primary_code": digest},
            "stale_layers": ["framework", "primary_code"],
        }
        ARTIFACT_IDENTITY.canonicalize_entry_hashes(entry)
        self.assertEqual(entry["artifact_hashes"], {"primary_code": digest})
        self.assertEqual(entry["validated_artifact_hashes"], {"primary_code": digest})
        self.assertEqual(entry["stale_layers"], ["framework", "primary_code"])

    def test_sync_write_path_rejects_legacy_alias_before_state_mutation(self):
        digest = "a" * 64
        state = {"subproblems": {"Q1": {"artifact_hashes": {"model": digest}}}}
        before = copy.deepcopy(state)
        snapshot = {"key": "Q1", "artifact_hashes": {"primary_code": digest}}
        with self.assertRaisesRegex(
            ARTIFACT_IDENTITY.ArtifactIdentityError,
            "model.*已退役",
        ):
            SYNC._apply_snapshot_to_state(Path("."), state, snapshot)
        self.assertEqual(state, before)

    def test_code_delivery_rejects_legacy_alias_without_rewriting_project_state(self):
        digest = "a" * 64
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = user_execution_fixture.UserExecutionContractTests()
            script = fixture.make_project(root)
            state = fixture.read_state(root)
            state["subproblems"]["Q1"]["artifact_hashes"] = {"model": digest}
            state_path = root / "state" / "project_state.yaml"
            fixture.write_state(root, state)
            before = state_path.read_text(encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "model.*已退役"):
                CODE.update_state(root, fixture.config("primary", "问题一求解结果.xlsx"), script)
            self.assertEqual(state_path.read_text(encoding="utf-8"), before)


class CanonicalWriteTests(unittest.TestCase):
    def test_sync_snapshot_writes_primary_and_analysis_code_not_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "问题一求解"
            folder.mkdir(parents=True)
            primary = folder / "问题一求解.py"
            analysis = folder / "问题一结果深化分析.py"
            primary.write_text("print('primary')\n", encoding="utf-8")
            analysis.write_text("print('analysis')\n", encoding="utf-8")
            (root / "模型论文框架.md").write_text("# 模型论文框架\n\n### Q1\n", encoding="utf-8")
            schema = SYNC.load_yaml(SYNC.DEFAULT_SCHEMA_PATH)
            snapshot = SYNC._snapshot_question(
                root,
                "问题一",
                {
                    "status": "designed",
                    "framework_section": "### Q1",
                    "analysis_code_sha256": hashlib.sha256(analysis.read_bytes()).hexdigest(),
                },
                schema,
                None,
                None,
            )
        self.assertEqual(snapshot["artifact_hashes"]["primary_code"], snapshot["primary_code_sha256"])
        self.assertEqual(snapshot["artifact_hashes"]["analysis_code"], snapshot["analysis_code_sha256"])
        self.assertNotIn("model", snapshot["artifact_hashes"])

    def test_code_delivery_primary_write_uses_only_primary_code_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = user_execution_fixture.UserExecutionContractTests()
            script = fixture.make_project(root)
            CODE.update_state(root, fixture.config("primary", "问题一求解结果.xlsx"), script)
            expected_hash = hashlib.sha256(script.read_bytes()).hexdigest()
            updated = yaml.safe_load((root / "state" / "project_state.yaml").read_text(encoding="utf-8"))
        hashes = updated["subproblems"]["Q1"]["artifact_hashes"]
        self.assertEqual(hashes["primary_code"], expected_hash)
        self.assertNotIn("model", hashes)


class CurrentStateNodeTests(unittest.TestCase):
    def test_retired_question_and_framework_fields_reject_by_presence(self):
        for field in ("problem_types", "model_hash", "validated_model_hash", "semantic_hash",
                      "validated_semantic_hash", "approved_semantic_hash", "validation_status"):
            for value in (None, "", [], {}):
                state = {"subproblems": {"Q1": {field: value}}}
                before = copy.deepcopy(state)
                with self.subTest(field=field, value=value), self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError) as caught:
                    ARTIFACT_IDENTITY.validate_project_artifact_names(state)
                self.assertEqual(caught.exception.field, f"subproblems.Q1.{field}")
                self.assertEqual(state, before)
        for field in ("proposition_limit", "proposition_budget_status", "proposition_budget_reason"):
            with self.subTest(field=field), self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError):
                ARTIFACT_IDENTITY.validate_project_artifact_names({"paper_framework": {field: None}})
        for field in ("capabilities", "legacy_task_packs"):
            with self.subTest(field=field), self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError):
                ARTIFACT_IDENTITY.validate_project_artifact_names({"subproblems": {"Q1": {"classification": {field: {}}}}})

    def test_narrow_current_guard_keeps_pending_fields_and_unrelated_metadata(self):
        state = {"project": None, "subproblems": {"Q1": {
            "classification": {"objective": "explanation", "structures": []},
            "capabilities": {}, "artifact_hashes": None, "stale_layers": None,
            "depends_on": [{"question": "Q9", "kind": "model", "note": ""}],
            "model_description": {"model_hash": "ordinary model metadata"},
        }}, "paper_framework": {"version": "v0.8-project-memory", "paper_fragments": [
            {"id": "paper.q1", "depends_on": ["claim:answer", "Q1"]}]}}
        before = copy.deepcopy(state)
        ARTIFACT_IDENTITY.validate_project_artifact_names(state)
        self.assertEqual(state, before)
        for entry in (None, [], "Q1"):
            with self.subTest(entry=entry), self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError):
                ARTIFACT_IDENTITY.validate_project_artifact_names({"subproblems": entry})

    def test_controlled_mapping_duplicates_are_checked_at_each_semantic_path(self):
        samples = (
            ("project: {}\n'project': {}\n", "project"),
            ("subproblems: {Q1: {}, 'Q1': {}}\n", "subproblems.Q1"),
            ("subproblems: {Q1: {model_hash: null, 'model_hash': ''}}\n", "subproblems.Q1.model_hash"),
            ("subproblems: {Q1: {classification: {objective: inference, 'objective': prediction}}}\n", "subproblems.Q1.classification.objective"),
            ("paper_framework: {version: old, 'version': v0.8-project-memory}\n", "paper_framework.version"),
            ("plotting: {backend: matlab, 'backend': python}\n", "plotting.backend"),
            ("subproblems: {Q1: {depends_on: [{question: Q2, kind: data, 'kind': model}]}}\n", "subproblems.Q1.depends_on[0].kind"),
            ("metadata: &entry\n  artifact_hashes: {model: null}\n  'artifact_hashes': {primary_code: null}\nsubproblems:\n  Q1: *entry\n", "subproblems.Q1.artifact_hashes"),
            ("subproblems:\n  Q1:\n    classification: &entry\n      artifact_hashes:\n        primary_code: null\n        'primary_code': abc\n  Q2: *entry\n", "subproblems.Q2.artifact_hashes.primary_code"),
        )
        for text, field in samples:
            with self.subTest(field=field), self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError) as caught:
                ARTIFACT_IDENTITY.validate_state_mapping_nodes(yaml.compose(text, Loader=yaml.SafeLoader))
            self.assertEqual(caught.exception.field, field)

    def test_current_aliases_flow_and_unrelated_merge_are_not_globally_banned(self):
        text = """metadata:
  source: &hashes {primary_code: null}
  words: {model_hash: text}
  <<: {unused: value}
subproblems:
  'Q1':
    artifact_hashes: *hashes
    validated_artifact_hashes: *hashes
    stale_layers: null
    depends_on: [{question: Q2, kind: model}]
  Q2: {}
"""
        ARTIFACT_IDENTITY.validate_state_mapping_nodes(yaml.compose(text, Loader=yaml.SafeLoader))
        ARTIFACT_IDENTITY.validate_project_artifact_names(yaml.safe_load(text))
        for controlled in ("subproblems: {Q1: {<<: {model_hash: null}}}",
                           "subproblems: {Q1: {artifact_hashes: {1: abc}}}"):
            with self.subTest(text=controlled), self.assertRaises(ARTIFACT_IDENTITY.ArtifactIdentityError):
                ARTIFACT_IDENTITY.validate_state_mapping_nodes(yaml.compose(controlled, Loader=yaml.SafeLoader))


class TransitionAndRuntimeTests(unittest.TestCase):
    def _entry(self):
        return {
            "status": "validated",
            "depends_on": [],
            "model_challenge_status": "passed",
            "human_model_approval_status": "approved",
            "primary_execution_status": "accepted",
            "analysis_execution_status": "accepted",
            "result_quality_status": "passed",
            "result_analysis_status": "passed",
            "result_summary_status": "current",
            "artifacts_stale": False,
            "stale_layers": [],
        }

    def test_primary_change_does_not_invalidate_mathematical_approval(self):
        state = {"subproblems": {"Q1": self._entry()}}
        TRANSITIONS.apply_transition(
            state, event="primary_code_changed", source_question="Q1", contract=CONTRACT
        )
        q1 = state["subproblems"]["Q1"]
        self.assertEqual(q1["model_challenge_status"], "passed")
        self.assertEqual(q1["human_model_approval_status"], "approved")
        self.assertIn("primary_code", q1["stale_layers"])

    def test_analysis_change_does_not_stale_primary_result(self):
        state = {"subproblems": {"Q1": self._entry()}}
        TRANSITIONS.apply_transition(
            state, event="analysis_code_changed", source_question="Q1", contract=CONTRACT
        )
        q1 = state["subproblems"]["Q1"]
        self.assertEqual(q1["result_quality_status"], "passed")
        self.assertNotIn("solution_workbook", q1["stale_layers"])
        self.assertIn("analysis_code", q1["stale_layers"])

    def test_runtime_reports_alias_conflict_instead_of_selecting_a_hash(self):
        item = {
            "artifact_hashes": {"model": "a" * 64, "primary_code": "b" * 64},
            "validated_artifact_hashes": {},
        }
        issues = ARTIFACT_IDENTITY.entry_issues(item, scope="Q1")
        self.assertTrue(any("model" in issue and "已退役" in issue for issue in issues))
        self.assertIsNone(RUNTIME._expected_hash(item, "primary_code"))


if __name__ == "__main__":
    unittest.main()
