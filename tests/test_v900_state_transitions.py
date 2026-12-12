from __future__ import annotations

import importlib.util
import sys
import unittest
from copy import deepcopy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = str(ROOT / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)


def load_module(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


TRANSITIONS = load_module("v900_state_transitions", "scripts/state_transitions.py")
CODE_DELIVERY = load_module("v900_code_delivery_transition_contract", "scripts/validate_code_delivery.py")
CONTRACT = yaml.safe_load((ROOT / "core/state_transition_contract.yaml").read_text(encoding="utf-8"))


def entry(*, depends_on=None) -> dict:
    return {
        "status": "validated",
        "depends_on": list(depends_on or []),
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


def state_with_dependency(kind: str | None) -> dict:
    dependency = "Q1" if kind is None else {"question": "Q1", "kind": kind}
    return {
        "subproblems": {
            "Q1": entry(),
            "Q2": entry(depends_on=[dependency]),
        }
    }


def rejection_state(kind: str | None = "result") -> dict:
    state = state_with_dependency(kind)
    state["project"] = {"current_phase": "writing_latex"}
    state["next_gate"] = {"module": "writing_latex", "condition": "downstream"}
    for row in state["subproblems"].values():
        row["proposition_refs"] = ["P1"]
        row["semantic_closure_status"] = "passed"
    return state


class CodeDeliveryTransitionContractTests(unittest.TestCase):
    def test_missing_project_state_rejects_current_delivery_without_creating_state(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "问题一求解/问题一求解.py"
            script.parent.mkdir()
            script.write_text("print('placeholder')\n", encoding="utf-8")
            before = {path.relative_to(root).as_posix(): path.read_bytes()
                      for path in root.rglob("*") if path.is_file()}
            with self.assertRaisesRegex(CODE_DELIVERY.PROJECT_TX.ProjectFormatError, "缺少当前项目 State"):
                CODE_DELIVERY.update_state(
                    root,
                    {"stage": "primary", "problem": "问题一"},
                    script,
                )
            self.assertFalse((root / "state/project_state.yaml").exists())
            self.assertEqual(before, {path.relative_to(root).as_posix(): path.read_bytes()
                                      for path in root.rglob("*") if path.is_file()})


class StateTransitionAuthorityTests(unittest.TestCase):
    def test_contract_owns_phase_d_rules(self):
        self.assertEqual(CONTRACT["version"], "2.0.0")
        self.assertIn("semantic_identity_changed", CONTRACT["transition_events"])
        self.assertEqual(
            set(CONTRACT["dependency_rules"]),
            {"model", "result", "parameter", "data"},
        )
        self.assertNotIn("compatibility", CONTRACT)
        self.assertIn("question_dependencies", CONTRACT["state_shape"])

    def test_engine_has_no_project_file_io(self):
        text = (ROOT / "scripts/state_transitions.py").read_text(encoding="utf-8")
        self.assertNotIn("write_text(", text)
        self.assertNotIn("read_text(", text)
        self.assertNotIn("yaml.safe_load", text)


class TypedPropagationTests(unittest.TestCase):
    EVENT_EXPECTATIONS = {
        "semantic_identity_changed": {"model", "result", "parameter", "data"},
        "primary_code_changed": {"result"},
        "analysis_code_changed": set(),
        "data_changed": {"data", "parameter", "result"},
        "solution_workbook_changed": {"result"},
        "analysis_workbook_changed": set(),
        "matlab_script_changed": set(),
        "figure_bundle_changed": set(),
    }

    def test_eight_events_x_four_dependency_kinds(self):
        for event, expected_kinds in self.EVENT_EXPECTATIONS.items():
            for kind in ("data", "parameter", "model", "result"):
                with self.subTest(event=event, kind=kind):
                    state = state_with_dependency(kind)
                    context = (
                        {"semantic_change_categories": ["parameter", "data_scope"]}
                        if event == "semantic_identity_changed"
                        else {}
                    )
                    report = TRANSITIONS.apply_transition(
                        state,
                        event=event,
                        source_question="Q1",
                        contract=CONTRACT,
                        context=context,
                    )
                    downstream = [
                        row for row in report["transitions"]
                        if row["scope"] == "downstream" and row["question"] == "Q2"
                    ]
                    self.assertEqual(bool(downstream), kind in expected_kinds)
                    if kind in expected_kinds:
                        self.assertIn("Q2", report["affected_questions"])
                    else:
                        self.assertNotIn("Q2", report["affected_questions"])

    def test_model_dependency_invalidates_approval_but_result_dependency_preserves_it(self):
        model_state = state_with_dependency("model")
        TRANSITIONS.apply_transition(
            model_state,
            event="semantic_identity_changed",
            source_question="Q1",
            contract=CONTRACT,
        )
        self.assertEqual(model_state["subproblems"]["Q2"]["model_challenge_status"], "stale")
        self.assertEqual(model_state["subproblems"]["Q2"]["human_model_approval_status"], "stale")

        result_state = state_with_dependency("result")
        TRANSITIONS.apply_transition(
            result_state,
            event="semantic_identity_changed",
            source_question="Q1",
            contract=CONTRACT,
        )
        self.assertEqual(result_state["subproblems"]["Q2"]["model_challenge_status"], "passed")
        self.assertEqual(result_state["subproblems"]["Q2"]["human_model_approval_status"], "approved")
        self.assertEqual(result_state["subproblems"]["Q2"]["primary_execution_status"], "pending")
        self.assertEqual(result_state["subproblems"]["Q2"]["result_quality_status"], "pending")

    def test_parameter_dependency_requires_parameter_impact(self):
        unchanged = state_with_dependency("parameter")
        report = TRANSITIONS.apply_transition(
            unchanged,
            event="semantic_identity_changed",
            source_question="Q1",
            contract=CONTRACT,
            context={"semantic_change_categories": ["objective"]},
        )
        self.assertEqual(report["affected_questions"], ["Q1"])

        changed = state_with_dependency("parameter")
        report = TRANSITIONS.apply_transition(
            changed,
            event="semantic_identity_changed",
            source_question="Q1",
            contract=CONTRACT,
            context={"semantic_change_categories": ["parameter"]},
        )
        self.assertEqual(report["affected_questions"], ["Q1", "Q2"])
        self.assertEqual(changed["subproblems"]["Q2"]["model_challenge_status"], "passed")

    def test_data_dependency_ignores_figure_only_change(self):
        state = state_with_dependency("data")
        report = TRANSITIONS.apply_transition(
            state,
            event="figure_bundle_changed",
            source_question="Q1",
            contract=CONTRACT,
        )
        self.assertEqual(report["affected_questions"], ["Q1"])
        self.assertFalse(state["subproblems"]["Q2"]["artifacts_stale"])

    def test_whole_raw_dependency_graph_is_validated_before_local_mutation(self):
        for declarations in (None, 7, "Q1", ["Q1"], [None],
                             [{"question": "Q1"}], [{"question": "Q1", "kind": "legacy_untyped"}],
                             [{"question": "Q1", "kind": "other"}],
                             [{"question": "Q0", "kind": "model"}],
                             [{"question": "Q1", "kind": "model", "note": None}],
                             [{"question": "Q1", "kind": "model", "extra": 1}]):
            with self.subTest(declarations=declarations):
                state = state_with_dependency("result")
                state["subproblems"]["Q2"]["depends_on"] = declarations
                before = deepcopy(state)
                with self.assertRaises(TRANSITIONS.DependencyShapeError) as caught:
                    TRANSITIONS.apply_transition(state, event="analysis_code_changed",
                                                 source_question="Q1", contract=CONTRACT)
                self.assertTrue(caught.exception.field.startswith("subproblems.Q2.depends_on"))
                self.assertEqual(state, before)
        for graph in (None, [], {"Q1": None}, {"Q0": entry()}):
            with self.subTest(graph=graph):
                state = {"subproblems": graph}
                before = deepcopy(state)
                with self.assertRaises(TRANSITIONS.DependencyShapeError):
                    TRANSITIONS.apply_transition(state, event="analysis_code_changed",
                                                 source_question="Q1", contract=CONTRACT)
                self.assertEqual(state, before)

    def test_typed_edges_retain_declared_kind_without_upstream_qualification(self):
        for kind in ("data", "parameter", "model", "result"):
            edges = TRANSITIONS.dependency_edges({"Q2": {"depends_on": [{"question": "Q99", "kind": kind}]}})
            self.assertEqual(edges, [{"source": "Q99", "target": "Q2", "kind": kind,
                                      "declared_kind": kind, "legacy": False}])
        self.assertEqual(TRANSITIONS.dependency_edges({"Q1": {}}), [])


class DeterminismTests(unittest.TestCase):
    def test_dependency_cycle_is_reported_deterministically_and_terminates(self):
        state = {
            "subproblems": {
                "Q1": entry(depends_on=[{"question": "Q2", "kind": "result"}]),
                "Q2": entry(depends_on=[{"question": "Q1", "kind": "result"}]),
            }
        }
        report = TRANSITIONS.apply_transition(
            state,
            event="solution_workbook_changed",
            source_question="Q1",
            contract=CONTRACT,
        )
        self.assertEqual(report["dependency_cycles"], ["Q1 -> Q2 -> Q1"])
        self.assertEqual(report["affected_questions"], ["Q1", "Q2"])
        self.assertLessEqual(len(report["transitions"]), 3)

    def test_same_transition_is_state_idempotent(self):
        state = state_with_dependency("result")
        TRANSITIONS.apply_transition(
            state,
            event="primary_code_changed",
            source_question="Q1",
            contract=CONTRACT,
        )
        once = deepcopy(state)
        TRANSITIONS.apply_transition(
            state,
            event="primary_code_changed",
            source_question="Q1",
            contract=CONTRACT,
        )
        self.assertEqual(state, once)

    def test_merge_reports_preserves_edge_provenance(self):
        state = {
            "subproblems": {
                "Q1": entry(),
                "Q2": entry(depends_on=[{"question": "Q1", "kind": "result"}]),
                "Q3": entry(depends_on=[{"question": "Q2", "kind": "result"}]),
            }
        }
        first = TRANSITIONS.apply_transition(
            state,
            event="primary_code_changed",
            source_question="Q1",
            contract=CONTRACT,
        )
        merged = TRANSITIONS.merge_transition_reports([first])
        self.assertEqual(merged["affected_questions"], ["Q1", "Q2", "Q3"])
        self.assertTrue(
            any(
                row["scope"] == "downstream"
                and row["source"] == "Q2"
                and row["question"] == "Q3"
                and row["dependency_kind"] == "result"
                for row in merged["transitions"]
            )
        )


class StructuredRejectionReturnTests(unittest.TestCase):
    def test_core_answer_rewinds_result_dependency_and_keeps_model_approval(self):
        state = rejection_state("result")
        report = TRANSITIONS.apply_transition(
            state, event="core_answer_rejected", source_question="Q1", contract=CONTRACT,
        )
        self.assertEqual(state["project"]["current_phase"], "solve_validate")
        self.assertEqual(state["next_gate"]["module"], "solve_validate")
        self.assertEqual(state["subproblems"]["Q1"]["status"], "designed")
        self.assertEqual(state["subproblems"]["Q2"]["status"], "designed")
        self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "redo_required")
        self.assertEqual(state["subproblems"]["Q2"]["result_analysis_status"], "pending")
        self.assertEqual(state["subproblems"]["Q1"]["human_model_approval_status"], "approved")
        self.assertNotIn("proposition_refs", state["subproblems"]["Q1"])
        self.assertNotIn("proposition_refs", state["subproblems"]["Q2"])
        self.assertEqual(report["project_updates"]["current_phase"], "solve_validate")

    def test_untyped_dependency_cannot_partially_rewind_project_phase(self):
        state = rejection_state(None)
        before = deepcopy(state)
        for event in ("core_answer_rejected", "model_validity_rejected"):
            with self.subTest(event=event), self.assertRaisesRegex(ValueError, r"Q2\.depends_on"):
                TRANSITIONS.apply_transition(state, event=event, source_question="Q1", contract=CONTRACT)
            self.assertEqual(state, before)

    def test_core_answer_does_not_invalidate_model_only_dependency(self):
        state = rejection_state("model")
        report = TRANSITIONS.apply_transition(
            state, event="core_answer_rejected", source_question="Q1", contract=CONTRACT,
        )
        self.assertEqual(state["project"]["current_phase"], "solve_validate")
        self.assertNotIn("Q2", report["affected_questions"])
        self.assertEqual(state["subproblems"]["Q2"]["status"], "validated")

    def test_model_rejection_propagates_all_typed_impacts(self):
        for kind in ("model", "result", "parameter", "data"):
            with self.subTest(kind=kind):
                state = rejection_state(kind)
                report = TRANSITIONS.apply_transition(
                    state, event="model_validity_rejected", source_question="Q1", contract=CONTRACT,
                )
                self.assertIn("Q2", report["affected_questions"])
                self.assertEqual(state["project"]["current_phase"], "model_design")
                expected = "audited" if kind == "model" else "designed"
                self.assertEqual(state["subproblems"]["Q2"]["status"], expected)
                self.assertEqual(state["subproblems"]["Q1"]["semantic_closure_status"], "stale")

    def test_model_design_precedence_is_event_order_independent(self):
        outcomes = []
        for events in (
            ("core_answer_rejected", "model_validity_rejected"),
            ("model_validity_rejected", "core_answer_rejected"),
        ):
            state = rejection_state("result")
            for event in events:
                TRANSITIONS.apply_transition(
                    state, event=event, source_question="Q1", contract=CONTRACT,
                )
            outcomes.append(state)
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[0]["project"]["current_phase"], "model_design")
        self.assertEqual(outcomes[0]["subproblems"]["Q1"]["status"], "audited")

    def test_cycle_cannot_downgrade_redo_required_to_pending(self):
        state = rejection_state("result")
        state["subproblems"]["Q1"]["depends_on"] = [{"question": "Q2", "kind": "result"}]
        TRANSITIONS.apply_transition(
            state, event="core_answer_rejected", source_question="Q1", contract=CONTRACT,
        )
        self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "redo_required")
        self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "redo_required")

    def test_local_api_rejects_project_level_event_without_partial_mutation(self):
        row = entry()
        before = deepcopy(row)
        with self.assertRaisesRegex(ValueError, "requires apply_transition"):
            TRANSITIONS.apply_local_event(row, "core_answer_rejected", CONTRACT)
        self.assertEqual(row, before)


if __name__ == "__main__":
    unittest.main()
