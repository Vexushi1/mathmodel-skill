from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = str(ROOT / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from analysis_comparison import mathematical_projection
from instantiate_model_paper_framework import expand_to_full, instantiate
from sync_project import render_project_backend_memory


def load_module(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


SEMANTIC = load_module("semantic_identity_v900_binding", "scripts/semantic_identity.py")
APPROVAL = load_module("validate_model_approval_v900_binding", "scripts/validate_model_approval.py")
RUNTIME = load_module("runtime_assurance_v900_binding", "scripts/runtime_assurance.py")


def identity() -> dict:
    return {
        "schema_version": "1.0.0",
        "question": "Q1",
        "research_object": "城市配送车辆调度",
        "data_scope": [{"id": "D1", "source": "附件1", "role": "输入"}],
        "variables": [
            {"id": "V1", "symbol": "x_i", "role": "decision", "domain": "binary"},
        ],
        "parameters": [{"id": "P1", "symbol": "c_i", "unit": "CNY"}],
        "assumptions": [{"id": "A1", "statement": "需求在决策周期内保持给定"}],
        "objective": {"sense": "minimize", "expression": "C(x)"},
        "constraints": [{"id": "C1", "expression": "x_i in {0,1}"}],
        "preprocessing_decision": "question_local",
        "algorithm_semantics": {"model_family": "MILP", "solver_role": "exact_or_gap_bounded"},
        "dependencies": [],
    }


def framework(payload: dict, *, prose: str = "当前说明文字。") -> str:
    yaml_text = yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
    return (
        "# 模型论文框架\n\n"
        "### Q1：第一问\n"
        "#### 当前模型口径\n"
        "<!-- HSK_SEMANTIC_IDENTITY_BEGIN Q1 -->\n"
        "```yaml\n"
        f"{yaml_text}"
        "```\n"
        "<!-- HSK_SEMANTIC_IDENTITY_END Q1 -->\n\n"
        f"{prose}\n"
        "#### 结果摘要\n"
        "待求解。\n"
    )


def legacy_framework() -> str:
    return (
        "# 模型论文框架\n\n"
        "### Q1：第一问\n"
        "#### 当前模型口径\n"
        "- 目标：min f(x)\n"
        "- 约束：x >= 0\n"
        "#### 结果摘要\n"
        "历史结果。\n"
    )


def structured_question(payload: dict | None = None) -> dict:
    payload = payload or identity()
    digest = SEMANTIC.semantic_identity_hash(payload)
    inspected = SEMANTIC.inspect_question_semantics(
        SEMANTIC.question_sections(framework(payload))["Q1"], "Q1"
    )
    return {
        "model_challenge_status": "passed",
        "human_model_approval_status": "approved",
        "semantic_revision": 3,
        "approved_semantic_revision": 3,
        "semantic_identity_schema_version": "1.0.0",
        "semantic_identity_hash": digest,
        "validated_semantic_identity_hash": digest,
        "approved_semantic_identity_hash": digest,
        "semantic_text_hash": inspected["semantic_text_hash"],
    }


def write_project(root: Path, *, state_question: dict, framework_text: str) -> None:
    (root / "state").mkdir(parents=True, exist_ok=True)
    state = {
        "project": {"evidence_format": "2.0.0", "competition": "CUMCM", "problem": "A", "current_phase": "solve_validate"},
        "preprocessing": {"decision": "not_needed", "status": "not_applicable"},
        "subproblems": {"Q1": state_question},
    }
    (root / "state" / "project_state.yaml").write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    (root / "模型论文框架.md").write_text(framework_text, encoding="utf-8")


def locked_row(hydration: dict) -> dict:
    return next(
        item
        for item in hydration["artifact_evidence"]
        if item["artifact"] == "locked_model_spec" and item["scope"] == "Q1"
    )


def bound_quality_identity() -> dict:
    payload = identity()
    payload["extensions"] = {
        "primary_quality_specification": {
            "version": "1.0.0",
            "items": [
                {"id": "PQ-Q1-01", "metric": "relative_error", "relation": "<=", "threshold": 0.05,
                 "unit": "1", "threshold_source": "problem_or_official_requirement", "evidence_sheet": "精度"},
                {"id": "PQ-Q1-02", "metric": "feasible", "relation": "bool_true", "threshold": True,
                 "threshold_source": "mathematical_definition", "evidence_sheet": "可行性"},
            ],
        },
    }
    return payload


def station_answer_identity(*, include_station_answers: bool = True) -> dict:
    payload = {
        "schema_version": "1.0.0", "question": "Q1", "research_object": "两站离散时序",
        "data_scope": [{"id": "D_series", "source": "题目观测", "keys": ["station", "time"]}],
        "variables": [
            {"id": "V_total", "symbol": "s_t", "role": "derived", "unit": "m3/s",
             "expression": "sum_i c_it", "granularity": "network,time"},
        ],
        "parameters": [], "assumptions": [], "constraints": [],
        "objective": {"sense": "report", "expression": "s_t"},
        "preprocessing_decision": "not_needed",
        "algorithm_semantics": {"method": "sum_observed_flows"}, "dependencies": [],
    }
    if include_station_answers:
        payload["variables"].extend([
            {"id": "V_peak", "symbol": "p_i", "role": "derived", "unit": "m3/s",
             "expression": "max_t c_it", "granularity": "station"},
            {"id": "V_peak_times", "symbol": "T_i", "role": "derived", "unit": "h",
             "expression": "{t: c_it=p_i}", "granularity": "station,time"},
        ])
        payload["algorithm_semantics"]["peak_time_rule"] = "all_argmax_times"
    return payload


class RequiredAnswerIdentityTests(unittest.TestCase):
    def test_new_per_station_answers_change_identity_and_stale_total_only_approval(self):
        approved = station_answer_identity(include_station_answers=False)
        changed = station_answer_identity()
        self.assertNotEqual(SEMANTIC.semantic_identity_hash(approved), SEMANTIC.semantic_identity_hash(changed))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question=structured_question(approved), framework_text=framework(changed))
            row = locked_row(RUNTIME.hydrate_project_context(root, "Q1"))
        self.assertEqual(row["status"], "stale")

    def test_derived_variable_order_preserves_identity_but_peak_time_rule_does_not(self):
        original = station_answer_identity()
        reordered = deepcopy(original)
        reordered["variables"].reverse()
        self.assertEqual(SEMANTIC.semantic_identity_hash(original), SEMANTIC.semantic_identity_hash(reordered))
        changed = deepcopy(original)
        changed["algorithm_semantics"]["peak_time_rule"] = "first_argmax_time"
        self.assertNotEqual(SEMANTIC.semantic_identity_hash(original), SEMANTIC.semantic_identity_hash(changed))

    def test_answer_location_changes_preserve_model_in_compact_and_full(self):
        payload = station_answer_identity()
        authored = framework(payload)
        start = "<!-- HSK_SEMANTIC_IDENTITY_BEGIN Q1 -->"
        end = "<!-- HSK_SEMANTIC_IDENTITY_END Q1 -->"
        block = authored[authored.index(start):authored.index(end) + len(end)]
        rows = (
            "| Q1-REQ-01 | 问题一求解结果.xlsx | 站点峰值 | 站点=A/B；峰值；m3/s |\n"
            "| Q1-REQ-02 | 问题一求解结果.xlsx | 站点峰值 | 站点=A/B；时刻；h |\n"
            "| Q1-REQ-03 | 问题一求解结果.xlsx | 全网总量 | 时间；总流量；m3/s |\n"
        )
        compact = instantiate("compact").replace("#### 当前模型口径\n", "#### 当前模型口径\n\n" + block + "\n", 1)
        compact = compact.replace("| 求解工作簿 / Q1-REQ-01 |  |  |  |\n", rows, 1)
        self.assertIn(rows, compact)
        for text in (compact, expand_to_full(compact)):
            with self.subTest(mode="compact" if text == compact else "full"):
                renamed = text.replace("站点峰值", "各站极值").replace("；时刻；", "；峰时；")
                old = SEMANTIC.inspect_question_semantics(SEMANTIC.question_sections(text)["Q1"], "Q1")
                new = SEMANTIC.inspect_question_semantics(SEMANTIC.question_sections(renamed)["Q1"], "Q1")
                self.assertEqual(old["semantic_identity_hash"], new["semantic_identity_hash"])
                self.assertEqual(old["semantic_text_hash"], new["semantic_text_hash"])
                self.assertNotEqual(SEMANTIC.sha256_text(text), SEMANTIC.sha256_text(renamed))
                self.assertEqual(new["identity"], payload)


class BoundQualityIdentityTests(unittest.TestCase):
    def test_threshold_and_evidence_locator_are_bound_but_order_and_prose_are_not(self):
        payload = bound_quality_identity()
        original = SEMANTIC.inspect_question_semantics(
            SEMANTIC.question_sections(framework(payload))["Q1"], "Q1"
        )
        reordered = deepcopy(payload)
        items = reordered["extensions"]["primary_quality_specification"]["items"]
        items[0]["threshold"] = "5e-2"
        items[1]["unit"] = ""
        items.reverse()
        same = SEMANTIC.inspect_question_semantics(
            SEMANTIC.question_sections(framework(reordered, prose="调整人类可读说明。"))["Q1"], "Q1"
        )
        self.assertEqual(original["semantic_identity_hash"], same["semantic_identity_hash"])
        self.assertNotEqual(original["semantic_text_hash"], same["semantic_text_hash"])
        for name, value in (("threshold", 0.10), ("relation", ">="), ("unit", "%"),
                            ("evidence_sheet", "其他底层证据")):
            with self.subTest(name=name):
                changed = deepcopy(payload)
                changed["extensions"]["primary_quality_specification"]["items"][0][name] = value
                self.assertNotEqual(original["semantic_identity_hash"], SEMANTIC.semantic_identity_hash(changed))

    def test_malformed_bound_criteria_do_not_create_an_identity(self):
        for field, value in (("id", "PQ-Q2-01"), ("unit", None), ("threshold", "Infinity"),
                             ("threshold", "0.050000000000000001"), ("threshold", True)):
            with self.subTest(field=field, value=value):
                payload = bound_quality_identity()
                items = payload["extensions"]["primary_quality_specification"]["items"]
                items[0][field] = value
                with self.assertRaises(SEMANTIC.SemanticIdentityError):
                    SEMANTIC.semantic_identity_hash(payload)
        payload = bound_quality_identity()
        items = payload["extensions"]["primary_quality_specification"]["items"]
        items.append(deepcopy(items[0]))
        with self.assertRaisesRegex(SEMANTIC.SemanticIdentityError, "duplicate PQS id"):
            SEMANTIC.semantic_identity_hash(payload)

    def test_yaml_duplicate_threshold_is_ambiguous_in_bound_form(self):
        duplicate = framework(bound_quality_identity()).replace(
            "      threshold: 0.05\n",
            "      threshold: 0.05\n      threshold: 0.1\n",
        )
        self.assertIn("      threshold: 0.1", duplicate)
        with self.assertRaisesRegex(SEMANTIC.SemanticIdentityError, "unique YAML keys"):
            SEMANTIC.inspect_question_semantics(SEMANTIC.question_sections(duplicate)["Q1"], "Q1")

    def test_compact_expansion_keeps_bound_criteria_and_identity(self):
        payload = bound_quality_identity()
        compact = instantiate("compact")
        start = "<!-- HSK_SEMANTIC_IDENTITY_BEGIN Q1 -->"
        end = "<!-- HSK_SEMANTIC_IDENTITY_END Q1 -->"
        authored = framework(payload)
        block = authored[authored.index(start):authored.index(end) + len(end)]
        compact = compact.replace("#### 当前模型口径\n", "#### 当前模型口径\n\n" + block + "\n", 1)
        full = expand_to_full(compact)
        self.assertIn(block, full)
        self.assertEqual(
            SEMANTIC.inspect_question_semantics(SEMANTIC.question_sections(full)["Q1"], "Q1")["semantic_identity_hash"],
            SEMANTIC.semantic_identity_hash(payload),
        )

    def test_quality_only_change_cannot_make_an_alternative_mathematical_model(self):
        bare = identity()
        bound = bound_quality_identity()
        self.assertNotEqual(SEMANTIC.semantic_identity_hash(bare), SEMANTIC.semantic_identity_hash(bound))
        self.assertEqual(mathematical_projection(bare), mathematical_projection(bound))
        bare["extensions"] = {}
        self.assertEqual(mathematical_projection(bare), mathematical_projection(bound))
        bound["extensions"]["typed_mathematical_term"] = {"value": 3}
        self.assertNotEqual(mathematical_projection(bare), mathematical_projection(bound))


class StructuredApprovalTests(unittest.TestCase):
    def test_current_validated_and_approved_identity_passes(self):
        errors = APPROVAL.validate_question("Q1", structured_question())
        self.assertEqual(errors, [])

    def test_partial_structured_state_never_falls_back_to_legacy(self):
        digest = "a" * 64
        spec = {
            "model_challenge_status": "passed",
            "human_model_approval_status": "approved",
            "semantic_revision": 2,
            "approved_semantic_revision": 2,
            "semantic_identity_hash": digest,
        }
        errors = APPROVAL.validate_question("Q1", spec)
        self.assertTrue(any("semantic_identity_schema_version" in item for item in errors))
        self.assertTrue(any("validated_semantic_identity_hash" in item for item in errors))
        self.assertTrue(any("approved_semantic_identity_hash" in item for item in errors))

    def test_retired_semantic_fields_and_read_only_api_are_rejected(self):
        digest = "b" * 64
        spec = {
            "model_challenge_status": "passed",
            "human_model_approval_status": "approved",
            "semantic_revision": 2,
            "approved_semantic_revision": 2,
            "semantic_hash": digest,
            "approved_semantic_hash": digest,
        }
        errors = APPROVAL.validate_question("Q1", spec)
        self.assertTrue(any("semantic_hash" in item and "已退役" in item for item in errors), errors)
        for field in ("semantic_hash", "validated_semantic_hash", "approved_semantic_hash"):
            for value in (None, "", structured_question()["semantic_identity_hash"]):
                with self.subTest(field=field, value=value):
                    current = structured_question()
                    current[field] = value
                    self.assertTrue(any(field in item and "已退役" in item
                                        for item in APPROVAL.validate_question("Q1", current)))
        for enabled in (False, True):
            with self.assertRaisesRegex(TypeError, "allow_legacy_read_only"):
                APPROVAL.validate_question("Q1", structured_question(), allow_legacy_read_only=enabled)

    def test_direct_question_approval_requires_typed_declared_edges(self):
        for dependencies in (["Q2"], None, [{"question": "Q2"}], [{"question": "Q2", "kind": "unknown"}]):
            with self.subTest(dependencies=dependencies):
                current = structured_question()
                current["depends_on"] = dependencies
                before = deepcopy(current)
                issues = APPROVAL.validate_question("Q1", current)
                self.assertTrue(any("Q1.depends_on" in item for item in issues), issues)
                self.assertEqual(current, before)


class RuntimeIdentityEvidenceTests(unittest.TestCase):
    def test_filled_geometric_criterion_and_approval_survive_expansion_and_backend_sync(self):
        payload = {
            "schema_version": "1.0.0", "question": "Q1",
            "research_object": "运动点进入目标区间的总时长",
            "data_scope": [{"id": "D1", "source": "题面", "role": "轨迹"}],
            "variables": [{"id": "V1", "symbol": "t", "role": "time", "domain": "[0,5]", "unit": "s"}],
            "parameters": [{"id": "P1", "symbol": "r", "value": 0.5, "unit": "m"},
                           {"id": "P2", "symbol": "v", "value": 1, "unit": "m/s"}],
            "assumptions": [{"id": "A1", "statement": "运动点沿同一直线匀速前进"}],
            "objective": {"sense": "report", "expression": "measure(I1 union I2)"},
            "constraints": [{"id": "C1", "expression": "I1={t:abs(v*t-1m)<=r}; I2={t:abs(v*t-4m)<=r}"}],
            "preprocessing_decision": "not_needed",
            "algorithm_semantics": {"stages": ["求各区间端点", "取并集并求长度"]},
            "dependencies": [],
        }
        compact = instantiate("compact")
        criterion = "对象为运动点；两个闭区间分别按 C1 取端点，总时长取并集长度。"
        model = framework(payload, prose=criterion).split("#### 当前模型口径\n", 1)[1].split("#### 结果摘要", 1)[0]
        compact = compact.replace("#### 当前模型口径\n", "#### 当前模型口径\n" + model, 1)
        approval = "用户批准原话与来源：按本问区间并集判据求解（测试消息 1）"
        compact = compact.replace("用户批准原话与来源：", approval, 1)
        state = {"execution": {"solver_backend": "python", "solver_backend_selection_reason": "复用已验区间例程"}}
        expanded = render_project_backend_memory(expand_to_full(compact), state)
        expected = SEMANTIC.semantic_identity_hash(payload)
        for text in (compact, expanded):
            with self.subTest(mode="compact" if text == compact else "full"), tempfile.TemporaryDirectory() as tmp:
                self.assertIn(criterion, text)
                self.assertIn(approval, text)
                root = Path(tmp)
                write_project(root, state_question=structured_question(payload), framework_text=text)
                evidence = locked_row(RUNTIME.hydrate_project_context(root, "Q1"))
                self.assertEqual((evidence["status"], evidence["actual_sha256"]), ("verified", expected))

    def test_duplicate_framework_scope_cannot_verify_the_last_approved_identity(self):
        approved = identity()
        changed = deepcopy(approved)
        changed["objective"]["sense"] = "maximize"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text = framework(changed) + framework(approved)
            write_project(root, state_question=structured_question(approved), framework_text=text)
            before = (root / "state/project_state.yaml").read_bytes()
            hydration = RUNTIME.hydrate_project_context(root, "Q1")
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
        row = locked_row(hydration)
        self.assertEqual(row["status"], "malformed", row)
        self.assertIn("duplicate", row["reason"])
        self.assertNotIn("locked_model_spec", hydration["verified_artifacts"])

    def test_colliding_key_cannot_hide_semantics_behind_the_approved_hash(self):
        approved = identity()
        approved["extensions"] = {"weights": {"1": "approved"}}
        collision = deepcopy(approved)
        collision["extensions"]["weights"] = {1: "hidden", "1": "approved"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question=structured_question(approved), framework_text=framework(collision))
            hydration = RUNTIME.hydrate_project_context(root, "Q1")
        row = locked_row(hydration)
        self.assertEqual(row["status"], "malformed", row)
        self.assertIn("collision", row["reason"])
        self.assertNotIn("locked_model_spec", hydration["verified_artifacts"])

    def test_structured_chain_verifies_current_framework_identity(self):
        payload = identity()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question=structured_question(payload), framework_text=framework(payload))
            hydration = RUNTIME.hydrate_project_context(root, "Q1")
        row = locked_row(hydration)
        expected = SEMANTIC.semantic_identity_hash(payload)
        self.assertEqual(row["status"], "verified")
        self.assertEqual(row["identity_mode"], "semantic_identity_v1")
        self.assertEqual(row["identity_schema_version"], "1.0.0")
        self.assertEqual(row["expected_sha256"], expected)
        self.assertEqual(row["actual_sha256"], expected)
        self.assertIn("locked_model_spec", hydration["verified_artifacts"])

    def test_wording_only_change_does_not_invalidate_structured_lock(self):
        payload = identity()
        first = framework(payload, prose="模型以总成本最小为目标。")
        second = framework(payload, prose="这里换一种说明措辞，但数学身份不变。")
        first_semantics = SEMANTIC.inspect_question_semantics(
            SEMANTIC.question_sections(first)["Q1"], "Q1"
        )
        second_semantics = SEMANTIC.inspect_question_semantics(
            SEMANTIC.question_sections(second)["Q1"], "Q1"
        )
        self.assertEqual(
            first_semantics["semantic_identity_hash"],
            second_semantics["semantic_identity_hash"],
        )
        self.assertNotEqual(
            first_semantics["semantic_text_hash"], second_semantics["semantic_text_hash"]
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question=structured_question(payload), framework_text=second)
            row = locked_row(RUNTIME.hydrate_project_context(root, "Q1"))
        self.assertEqual(row["status"], "verified")

    def test_framework_identity_drift_is_stale_even_when_state_self_matches(self):
        approved = identity()
        changed = deepcopy(approved)
        changed["objective"]["sense"] = "maximize"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question=structured_question(approved), framework_text=framework(changed))
            hydration = RUNTIME.hydrate_project_context(root, "Q1")
        row = locked_row(hydration)
        self.assertEqual(row["status"], "stale")
        self.assertNotEqual(row["expected_sha256"], row["actual_sha256"])
        self.assertNotIn("locked_model_spec", hydration["verified_artifacts"])

    def test_malformed_sib_fails_closed(self):
        malformed = framework(identity()).replace(
            "<!-- HSK_SEMANTIC_IDENTITY_END Q1 -->", "<!-- missing end marker -->"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question=structured_question(), framework_text=malformed)
            hydration = RUNTIME.hydrate_project_context(root, "Q1")
        row = locked_row(hydration)
        self.assertEqual(row["status"], "malformed")
        self.assertNotIn("locked_model_spec", hydration["verified_artifacts"])

    def test_legacy_lock_is_rejected_without_state_changes(self):
        text = legacy_framework()
        section = SEMANTIC.question_sections(text)["Q1"]
        digest = SEMANTIC.inspect_question_semantics(section, "Q1")["semantic_text_hash"]
        legacy = {
            "model_challenge_status": "passed",
            "human_model_approval_status": "approved",
            "semantic_revision": 2,
            "approved_semantic_revision": 2,
            "semantic_hash": digest,
            "approved_semantic_hash": digest,
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question=legacy, framework_text=text)
            before = (root / "state/project_state.yaml").read_bytes()
            hydration = RUNTIME.hydrate_project_context(root, "Q1")
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
        self.assertFalse(hydration["loaded"])
        self.assertTrue(any("semantic_hash" in item and "已退役" in item for item in hydration["conflicts"]), hydration)
        self.assertNotIn("locked_model_spec", hydration["verified_artifacts"])

    def test_pending_current_question_without_sib_is_missing_not_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_project(root, state_question={"status": "pending"}, framework_text=legacy_framework())
            hydration = RUNTIME.hydrate_project_context(root, "Q1")
        self.assertTrue(hydration["loaded"])
        row = locked_row(hydration)
        self.assertEqual((row["status"], row["identity_mode"]), ("missing", "missing"))
        self.assertIsNone(row["expected_sha256"])
        self.assertIsNone(row["actual_sha256"])
        self.assertNotIn("locked_model_spec", hydration["verified_artifacts"])

    def test_snapshot_payload_checks_original_mapping_nodes_before_construction(self):
        bad_states = (
            'subproblems: {Q1: {semantic_hash: old}}\nsubproblems: {Q1: {status: pending}}\n',
            'subproblems: {Q1: {status: pending}}\nsubproblems: {Q1: {semantic_hash: old}}\n',
            'subproblems: {Q1: {semantic_hash: old}, Q1: {status: pending}}\n',
            'subproblems: {Q1: {artifact_hashes: {model: old}, artifact_hashes: {}}}\n',
            'old: &old {semantic_hash: old}\nsubproblems: {Q1: {<<: *old, status: pending}}\n',
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for text in bad_states:
                with self.subTest(text=text):
                    snapshot = RUNTIME.ProjectStateSnapshot(root, text.encode("utf-8"))
                    with self.assertRaises(RUNTIME.ProjectStateShapeError):
                        snapshot.payload()
            raw = '\ufeff"project": null\r\n"subproblems": {"Q1": {"status": pending}}\r\n'.encode("utf-8")
            self.assertEqual(RUNTIME.ProjectStateSnapshot(root, raw).payload()["subproblems"], {"Q1": {"status": "pending"}})


class PhaseCPlanSurfaceTests(unittest.TestCase):
    def test_framework_template_has_inert_sib_slot_not_fake_live_identity(self):
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        self.assertIn("Semantic Identity Block", text)
        self.assertIn("SIB SLOT", text)
        self.assertIn("Approved semantic identity hash", text)
        self.assertNotIn("HSK_SEMANTIC_IDENTITY_BEGIN", text)
        self.assertNotIn("HSK_SEMANTIC_IDENTITY_END", text)

    def test_model_design_documents_current_structured_approval_binding(self):
        text = (ROOT / "modules/02_model_design.md").read_text(encoding="utf-8")
        self.assertIn("core/model_approval_contract.yaml#human_approval", text)
        self.assertIn("SIB", text)
        contract = yaml.safe_load((ROOT / "core/model_approval_contract.yaml").read_text(encoding="utf-8"))
        approval = contract["human_approval"]
        self.assertEqual(approval["binding"]["scope"], "explicit_machine_validation")
        self.assertTrue(approval["binding"]["structured_identity"]["approved_semantic_identity_hash_must_equal_current"])
        self.assertIn("validated SIB first", approval["machine_binding_rule"])
        self.assertEqual(approval["identity_mode_selection"]["principle"], "current_structured_identity")
        self.assertNotIn("dual_read", approval["identity_mode_selection"])


if __name__ == "__main__":
    unittest.main()
