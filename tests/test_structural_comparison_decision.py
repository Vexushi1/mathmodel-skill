"""Trace the per-question structural choice from design to the approved 03B checks."""
from copy import deepcopy
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analysis_comparison as COMPARISON
import analysis_comparison_gate as GATE
import initialize_project
import validate_model_approval as APPROVAL
import validate_model_paper_framework as FRAMEWORK
import validate_project_state as STATE
from tests.test_analysis_comparison import comparison_entry, comparison_framework, comparison_scope, model_identity
from tests.test_project_initialization import specification

HEADING = "#### 03B比较计划与证据\n"
ROW = "- 结构对照：CMP-Q1-01｜MODEL-Q1-01｜MODEL-Q1-02｜同一留出段比较预测值"
ZERO = "- 结构对照：0｜试过分段拟合｜拟合改变原始峰时定义｜排序复核全部并列峰时"


def with_row(scope, row=ROW):
    return comparison_framework(scope).replace(HEADING, HEADING + row + "\n")


def binding(framework, entry, scope):
    return COMPARISON.comparison_commitment(framework, "Q1", entry, scope=scope,
                                            approval=entry["analysis_comparison"]["approval_binding"])


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.scope = comparison_scope()
        self.frame = with_row(self.scope)
        self.entry = comparison_entry(self.scope)
        self.entry["analysis_methods"] = ["model_comparison", "algorithm_comparison"]
        self.entry["primary_execution_status"] = "accepted"
        self.entry["result_quality_status"] = "passed"
        self.entry["comparison_commitment"] = binding(self.frame, self.entry, self.scope)
        self.state = {"project": {"comparison_policy": "one_per_question"}, "subproblems": {"Q1": self.entry}}

    def test_current_approval_covers_same_scope_only(self):
        self.assertEqual(COMPARISON.decision_issues(self.state, "Q1", self.frame), [])
        self.assertEqual(APPROVAL.validate_comparison_approval(ROOT, self.state, self.entry, "Q1", specs=self.frame), [])
        self.entry["analysis_comparison"]["approval_binding"]["statement"] = "Replacement approval"
        errors = APPROVAL.validate_comparison_approval(ROOT, self.state, self.entry, "Q1", specs=self.frame)
        self.assertTrue(any("Q1" in issue and "approval pending or changed" in issue for issue in errors))

    def test_concrete_checks_require_primary_acceptance_and_quality_without_blocking_early_approval(self):
        for key, values in (("primary_execution_status", [None, "pending", "failed", "awaiting_user_execution", "rejected"]),
                            ("result_quality_status", [None, "pending", "failed"])):
            for value in values:
                with self.subTest(key=key, value=value):
                    state = deepcopy(self.state)
                    entry = state["subproblems"]["Q1"]
                    if value is None:
                        del entry[key]
                    else:
                        entry[key] = value
                    errors = APPROVAL.validate_comparison_approval(ROOT, state, entry, "Q1", specs=self.frame)
                    self.assertTrue(any("accepted primary execution" in issue for issue in errors), errors)
                    draft = self.frame.split("<!-- HSK_ANALYSIS_COMPARISON_BEGIN")[0]
                    self.assertEqual(binding(draft, entry, self.scope), entry["comparison_commitment"])
                    del entry["analysis_comparison"], entry["analysis_methods"]
                    self.assertEqual(COMPARISON.decision_issues(state, "Q1", draft), [])

    def test_implementation_or_parameter_changes_do_not_count_but_legacy_scope_is_readable(self):
        for difference in ("solver", "parameter"):
            with self.subTest(difference=difference):
                scope = comparison_scope()
                for model in scope["models"]:
                    model["pure_algorithm_keys"] = []
                candidate = deepcopy(scope["models"][0]["identity"])
                if difference == "solver":
                    candidate["algorithm_semantics"]["solver"] = "SVD"
                else:
                    candidate["parameters"][0]["value"] = 42
                scope["models"][1]["identity"] = candidate
                legacy = comparison_entry(scope)
                frame = with_row(scope)
                self.assertEqual(COMPARISON.inspect_plan(legacy, question="Q1", specs=frame)["issues"], [])
                self.assertEqual(APPROVAL.validate_comparison_approval(
                    ROOT, {"subproblems": {"Q1": legacy}}, legacy, "Q1", specs=frame), [])
                with self.assertRaisesRegex(COMPARISON.ComparisonError, "same mathematical structure"):
                    binding(frame, legacy, scope)
                # A hand-carried approval hash must still be checked against the actual mathematical definitions.
                entry = self.entry | {"analysis_comparison": legacy["analysis_comparison"]}
                entry["comparison_commitment"] = self.entry["comparison_commitment"] | {
                    "approval_sha256": COMPARISON._hash(legacy["analysis_comparison"]["approval_binding"])}
                state = self.state | {"subproblems": {"Q1": entry}}
                errors = APPROVAL.validate_comparison_approval(ROOT, state, entry, "Q1", specs=frame)
                self.assertTrue(any("same mathematical structure" in issue for issue in errors), errors)

    def test_primary_only_keeps_comparison_pending_without_premature_plan(self):
        draft = self.frame.split("<!-- HSK_ANALYSIS_COMPARISON_BEGIN")[0]
        self.entry.pop("analysis_methods")
        self.entry.pop("analysis_comparison")
        self.entry.pop("primary_execution_status")
        self.entry["comparison_commitment"] = COMPARISON.comparison_commitment(draft, "Q1", self.entry)
        self.assertFalse(COMPARISON.enabled(self.entry))
        self.assertEqual(COMPARISON.decision_issues(self.state, "Q1", draft), [])
        self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", draft, require_plan=True))
        self.entry["result_analysis_status"] = "not_required"
        self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", draft))

    def test_omission_of_entire_registry_cannot_silently_disable_approved_question(self):
        draft = self.frame.split("<!-- HSK_ANALYSIS_COMPARISON_BEGIN")[0]
        self.entry.pop("analysis_methods")
        self.entry.pop("analysis_comparison")
        self.entry["result_analysis_status"] = "not_required"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "模型论文框架.md").write_text(draft, encoding="utf-8")
            report = GATE.inspect_gate(root, self.state, "Q1", boundary="plan")
            self.assertTrue(report["enabled"])
            self.assertTrue(any("Q1" in issue and "not_required" in issue for issue in report["issues"]))
        self.entry["result_analysis_status"] = "passed"
        self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", draft))

    def test_invalid_rows_misplaced_or_changed_after_approval(self):
        for row in ("", "- 结构对照：待定", "```md\n" + ROW + "\n```", ROW + "\n" + ROW,
                    ROW.replace("Q1", "Q2"), ROW.replace("02", "01"), ROW + "改口径", ZERO,
                    "## 下一章\n" + HEADING + ROW):
            with self.subTest(row=row):
                self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", with_row(self.scope, row)))

    def test_required_structure_cannot_become_algorithm_exploration_or_unregistered_candidate(self):
        original = self.entry["analysis_comparison"]["checks"][0]
        for mutation in ({"kind": "algorithm_comparison"}, {"requirement": "exploratory"},
                         {"requirement": "retired"}, {"candidate_refs": []}, {"candidate_refs": ["MODEL-Q1-04"]}):
            with self.subTest(mutation=mutation):
                self.entry["analysis_comparison"]["checks"][0] = original | mutation
                self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", self.frame))
        self.entry["analysis_comparison"]["checks"][0] = original
        self.entry["analysis_methods"] = ["algorithm_comparison"]
        self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", self.frame))

    def test_distinctness_and_missing_second_candidate(self):
        scope = self.scope
        candidate = deepcopy(scope["models"][1])
        candidate["id"] = "MODEL-Q1-03"
        candidate["identity"]["algorithm_semantics"]["solver"] = "SVD"
        candidate["identity"]["research_object"] = "renamed candidate"
        candidate["identity"]["parameters"][0]["value"] = 999
        candidate["identity"]["variables"][0]["symbol"] = "renamed_beta"
        scope["models"].append(candidate)
        scope["questions"][0]["candidate_refs"].append(candidate["id"])
        frame = with_row(scope, ROW.replace("02｜", "02,MODEL-Q1-03｜"))
        with self.assertRaisesRegex(COMPARISON.ComparisonError, "renamed identical"):
            binding(frame, comparison_entry(scope), scope)
        candidate["identity"] = model_identity(3)
        frame = with_row(scope, ROW.replace("02｜", "02,MODEL-Q1-03｜"))
        entry = comparison_entry(scope)
        entry.update(required_model_comparators=2, analysis_methods=["model_comparison", "algorithm_comparison"],
                     primary_execution_status="accepted", result_quality_status="passed")
        self.state["subproblems"]["Q1"] = entry
        entry["comparison_commitment"] = binding(frame, entry, scope)
        self.assertEqual(COMPARISON.decision_issues(self.state, "Q1", frame), [])
        entry["analysis_comparison"]["checks"][0]["candidate_refs"].pop()
        self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", frame))
        with self.assertRaisesRegex(COMPARISON.ComparisonError, "required comparator count"):
            binding(self.frame, entry, scope)

    def test_zero_requires_recorded_fallback_and_obeys_problem_minimum(self):
        frame = with_row(self.scope, ZERO).split("<!-- HSK_ANALYSIS_COMPARISON_BEGIN")[0]
        self.entry.pop("analysis_comparison")
        self.entry["analysis_methods"] = ["sensitivity"]
        self.entry["comparison_commitment"] = COMPARISON.comparison_commitment(frame, "Q1", self.entry)
        self.assertEqual(COMPARISON.decision_issues(self.state, "Q1", frame, require_plan=True), [])
        for row in ("- 结构对照：0", "- 结构对照：0｜枚举｜无｜复核", "- 结构对照：0｜基线｜计算失败｜复核"):
            with self.subTest(row=row), self.assertRaises(COMPARISON.ComparisonError):
                COMPARISON.comparison_commitment(frame.replace(ZERO, row), "Q1", self.entry)
        self.entry["required_model_comparators"] = 1
        self.assertTrue(COMPARISON.decision_issues(self.state, "Q1", frame))

    def test_initialized_primary_and_approved_structural_comparison_end_to_end(self):
        """Build the actual project and use the same approved scope before and after primary."""
        from tests import analysis_comparison_smoke as smoke
        from tests.current_receipt_fixture import load_state, save_state
        from tests.test_project_initialization import put_spec
        import json
        import project_solver_backend
        import validate_semantic_governance

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "input.json").write_text(json.dumps(smoke.PAYLOAD), encoding="utf-8")
            spec = specification(1)
            question = spec["questions"]["Q1"]
            question["classification"].update(objective="prediction", structures=["temporal"])
            question["capabilities"] = {name: name == "requires_equilibrium_residual"
                                        for name in question["capabilities"]}
            question["proposed_model"].update(name="二次最小二乘", reason="训练观测二阶差分恒定",
                                               model_text="按二次趋势预测留出点，与线性趋势比较。",
                                               semantic_identity=smoke.model_identity())
            started = initialize_project.initialize_project(root, put_spec(root, spec), write=True)
            self.assertEqual(started["status"], "initialized", started)
            (root / smoke.QUESTION).mkdir()
            project_solver_backend.select_project_backend(root, backend="python", reason="全题用 QR 和 SVD 求解最小二乘",
                                                          expected_generation=started["generation"])
            validated = validate_semantic_governance.validate_project(root, write=True, strict=True, question="Q1")
            self.assertEqual(validated["status"], "passed", validated)
            state = load_state(root)
            state["data"] = {"sources": [{"name": "model", "path": "input.json", "role": "raw input"}],
                             "active_source_mode": "raw"}
            state["project"]["current_phase"] = "solve_validate"
            entry = state["subproblems"]["Q1"]
            scope = smoke.comparison_scope(smoke.model_identity(), "python")
            approval = smoke.synthetic_approval(COMPARISON.scope_sha256(scope))
            paper = root / "模型论文框架.md"
            text = (paper.read_text(encoding="utf-8").replace("- 结构对照：待定", ROW)
                    .replace("Model Challenge：pending", "Model Challenge：passed")
                    .replace("Human Model Approval：pending", "Human Model Approval：approved")
                    .replace("- 两次审查、用户批准原话及来源：",
                             "- 两次审查、用户批准原话及来源：正向核可识别性，反方核留出集隔离。"
                             + approval["statement"] + " " + approval["source_ref"]))
            paper.write_text(text, encoding="utf-8")
            state["paper_framework"]["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            entry.update(model_challenge_status="passed", human_model_approval_status="approved",
                         approved_semantic_revision=entry["semantic_revision"],
                         approved_semantic_identity_hash=entry["semantic_identity_hash"])
            entry["comparison_commitment"] = COMPARISON.comparison_commitment(
                text, "Q1", entry, scope=scope, approval=approval)
            save_state(root, state)
            self.assertNotIn("HSK_ANALYSIS_COMPARISON_BEGIN Q1", text)
            from primary_quality_binding import inspect_gate
            omitted = deepcopy(state)
            del omitted["subproblems"]["Q1"]["comparison_commitment"]
            _, blocked, _ = inspect_gate(root, omitted, "Q1", {}, enforce_current_sib=True)
            self.assertTrue(any("comparison_commitment" in issue for issue in blocked), blocked)
            self.assertEqual(APPROVAL.validate_state(root / "state/project_state.yaml", ["Q1"]), [])
            report = smoke.run_valid_case(root, "python", None, smoke.PAYLOAD, initialized=state)
            self.assertTrue(report["model_comparison_verified"])
            self.assertTrue(report["primary_unchanged"])
            self.assertEqual(APPROVAL.validate_state(root / "state/project_state.yaml", ["Q1"], comparison_scope=True), [])

    def test_legacy_projects_keep_existing_explicit_protocol(self):
        entry = comparison_entry(self.scope)
        state = {"subproblems": {"Q1": entry}}
        self.assertEqual(COMPARISON.decision_issues(state, "Q1", comparison_framework(self.scope)), [])
        self.assertEqual(COMPARISON.inspect_plan(entry, question="Q1", specs=self.scope)["issues"], [])

    def test_new_project_all_questions_checked_even_when_declaration_absent(self):
        spec = specification(3)
        spec["questions"]["Q2"]["required_model_comparators"] = 2
        for mode in ("compact", "full"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                state, frame = initialize_project.build_candidates(spec, mode=mode)
                self.assertEqual(state["subproblems"]["Q2"]["required_model_comparators"], 2)
                self.assertEqual(frame.count("- 结构对照：待定"), 3)
                self.assertEqual(STATE.validate_state_payload(state, project_root=root, framework_text_override=frame), [])
                broken = frame.rsplit("- 结构对照：待定", 1)
                broken = "".join(broken)
                state["paper_framework"]["sha256"] = hashlib.sha256(broken.encode("utf-8")).hexdigest()
                issues = STATE.validate_state_payload(state, project_root=root, framework_text_override=broken)
                self.assertTrue(any("Q3" in e and "结构对照" in e for e in issues), issues)
                self.assertEqual(STATE.validate_state_payload(state, project_root=root, framework_text_override=broken,
                                                             question_scope=["Q1"]), [])
                issues = FRAMEWORK.validate_framework_text(broken, state=state, mode=mode, project_root=root)
                self.assertTrue(any("Q3" in e and "结构对照" in e for e in issues), issues)
                del state["project"]["comparison_policy"]
                self.assertTrue(COMPARISON.decision_issues(state, "Q1", frame))


if __name__ == "__main__":
    unittest.main()
