"""Question-fragment closure, shared consumers and distinct claim semantics."""
from __future__ import annotations

from copy import deepcopy
import inspect
import re
import random
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_project as SYNC
import validate_semantic_governance as SEMANTIC
import state_transitions as TRANSITIONS
import project_solver_backend as BACKEND


def fragment(fid: str, scope: str = "global", deps: Any = None,
             status: str = "current") -> dict[str, Any]:
    return {
        "id": fid, "kind": "paper_section", "scope": scope,
        "depends_on": [] if deps is None else deps, "anchor": fid,
        "status": status,
    }


def observation(fn: Any, fragments: Any, questions: set[str]) -> dict[str, Any]:
    payload = {
        "paper_fragments": deepcopy(fragments),
        "unrelated": {"locked_model_hash": "not_a_result_or_approval"},
    }
    before = deepcopy(payload["unrelated"])
    try:
        value = fn(payload, set(questions))
        result: dict[str, Any] = {
            "ok": True, "returned_ids": value, "error": None,
        }
    except Exception as exc:  # noqa: BLE001 - preserve the helper's failure observation.
        result = {
            "ok": False, "returned_ids": None,
            "error": (type(exc).__name__, str(exc)),
        }
    result["framework"] = payload
    result["unrelated_untouched"] = payload["unrelated"] == before
    return result


class QuestionFragmentClosureTests(unittest.TestCase):
    def assert_closure(self, label: str, fragments: Any, questions: set[str],
                       expected: list[str]) -> None:
        before = deepcopy(fragments)
        actual = observation(TRANSITIONS.mark_paper_fragments_stale, fragments, questions)
        self.assertEqual(fragments, before, msg=f"probe mutated its inputs: {label}")
        self.assertTrue(actual["unrelated_untouched"])
        self.assertTrue(actual["ok"], msg=f"unexpected error: {actual['error']}")
        self.assertEqual(actual["returned_ids"], expected, msg=label)

    def test_exact_question_tokens_and_prefix_boundary(self):
        deps = [
            fragment("paper.q1.scope", "Q1"),
            fragment("paper.q10.scope", "Q10"),
            fragment("paper.q1.dot", deps=["Q1.model"]),
            fragment("paper.q1.colon", deps=["Q1:result"]),
            fragment("paper.q1.exact", deps=["Q1"]),
            fragment("paper.other", deps=["Q10.parameter"]),
        ]
        self.assert_closure(
            "no Q1 -> Q10 collision", deps, {"Q1"},
            ["paper.q1.colon", "paper.q1.dot", "paper.q1.exact", "paper.q1.scope"],
        )
        for token, expected in [
            ("Q1", True), ("Q1.model", True), ("Q1:result", True),
            ("Q10", False), ("Q1x", False), ("Q1_model", False),
        ]:
            with self.subTest(token=token):
                self.assert_closure(token, [fragment("paper.token", deps=[token])], {"Q1"},
                                    ["paper.token"] if expected else [])

    def test_transitive_cross_question_and_cycle_boundaries(self):
        cases = [
            ("transitive", [
                fragment("paper.q2.result", "Q2"),
                fragment("paper.abstract", deps=["paper.q2.result"]),
                fragment("paper.title", deps=["paper.abstract"]),
                fragment("paper.q1", "Q1"),
            ], {"Q2"}, ["paper.abstract", "paper.q2.result", "paper.title"]),
            ("seeded_cycle", [
                fragment("paper.a", "Q1", ["paper.b"]),
                fragment("paper.b", "global", ["paper.a"]),
            ], {"Q1"}, ["paper.a", "paper.b"]),
            ("unseeded_cycle", [
                fragment("paper.a", "global", ["paper.b"]),
                fragment("paper.b", "global", ["paper.a"]),
            ], {"Q2"}, []),
            ("multiple_questions", [
                fragment("paper.a", "Q1"),
                fragment("paper.b", "Q2"),
                fragment("paper.c", "global", ["paper.a", "paper.b"]),
                fragment("paper.d", "Q3"),
            ], {"Q1", "Q2"}, ["paper.a", "paper.b", "paper.c"]),
            ("claim_is_not_question", [
                fragment("paper.a", "global", ["claim:aux_analysis"]),
                fragment("paper.b", "global", ["paper.a"]),
            ], {"Q1"}, []),
            ("unknown_paper_reference_without_seed", [
                fragment("paper.a", "global", ["paper.unknown"]),
            ], {"Q1"}, []),
            ("already_stale", [
                fragment("paper.a", "Q1", status="stale"),
                fragment("paper.b", "global", ["paper.a"], status="not_applicable"),
            ], {"Q1"}, ["paper.a", "paper.b"]),
            ("empty_affected", [
                fragment("paper.a", "Q1"),
            ], set(), []),
        ]
        for label, fragments, questions, expected in cases:
            with self.subTest(case=label):
                self.assert_closure(label, fragments, questions, expected)

    def test_helper_input_shapes_keep_their_existing_outcomes(self):
        cases = [
            ("absent_fragments", None, []),
            ("not_list", {"unexpected": "mapping"}, []),
            ("non_mapping_items", ["not-a-dict", None, 3], []),
            ("duplicate_id_last_wins", [fragment("paper.same", "Q1"), fragment("paper.same", "Q2")], []),
            ("dependency_object_string_cast", [fragment("paper.a", "Q1", [{"suspicious": "dependency"}])], ["paper.a"]),
            ("missing_id", [{"scope": "Q1", "depends_on": ["Q1"], "status": "current"}], []),
        ]
        for label, value, expected in cases:
            with self.subTest(case=label):
                self.assert_closure(label, value, {"Q1"}, expected)
        fragments = [fragment("paper.a", "Q1", 42)]
        failed = observation(TRANSITIONS.mark_paper_fragments_stale, fragments, {"Q1"})
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"][0], "TypeError")
        self.assertEqual(failed["framework"]["paper_fragments"], fragments)
        self.assertTrue(failed["unrelated_untouched"])

    def test_unaffected_fragment_status_and_metadata_are_preserved(self):
        fragments = [
            fragment("paper.q1", "Q1", status="current"),
            fragment("paper.q2", "Q2", status="not_applicable"),
            fragment("paper.q3", "Q3", status="stale"),
        ]
        output = observation(TRANSITIONS.mark_paper_fragments_stale, fragments, {"Q1"})
        self.assertEqual(output["returned_ids"], ["paper.q1"])
        self.assertEqual([f["status"] for f in output["framework"]["paper_fragments"]],
                         ["stale", "not_applicable", "stale"])
        self.assertTrue(output["unrelated_untouched"])

    def test_seeded_graph_matrix_matches_independent_reachability(self):
        rng = random.Random(20261113)
        for trial in range(35):
            nodes = []
            for index in range(15):
                fid = f"paper.g{index}"
                candidate = [f"paper.g{j}" for j in range(15) if j != index]
                dependencies = rng.sample(candidate, k=rng.randrange(0, 4))
                if rng.randrange(4) == 0:
                    dependencies.append(f"Q{rng.randrange(1, 5)}.result")
                nodes.append(fragment(
                    fid, f"Q{rng.randrange(1, 5)}" if rng.randrange(4) == 0 else "global",
                    dependencies, rng.choice(["current", "stale", "not_applicable"]),
                ))
            selected = {f"Q{rng.randrange(1, 5)}"}
            reached = {node["id"] for node in nodes if node["scope"] in selected or any(
                re.split(r"[.:]", token, maxsplit=1)[0] in selected for token in node["depends_on"])}
            adjacency = {node["id"]: {other["id"] for other in nodes if node["id"] in other["depends_on"]}
                         for node in nodes}
            queue = list(reached)
            while queue:
                unseen = adjacency[queue.pop()] - reached
                reached.update(unseen)
                queue.extend(unseen)
            self.assert_closure(f"graph_trial_{trial}", nodes, selected, sorted(reached))

    def test_claim_closure_is_not_interchangeable_with_question_stale(self):
        fragments = [fragment("paper.a", "Q1", ["Q1.result", "paper.unknown"])]
        self.assert_closure("question_tokens", fragments, {"Q1"}, ["paper.a"])
        with self.assertRaisesRegex(ValueError, "unknown paper fragment"):
            TRANSITIONS.claim_fragment_stale_closure(fragments, {"X"})

    def test_sync_semantic_and_backend_consumers_use_the_shared_entrypoint(self):
        self.assertIs(SEMANTIC.STATE_TRANSITIONS, TRANSITIONS)
        shared = TRANSITIONS.mark_paper_fragments_stale
        for module in (SYNC, SEMANTIC):
            consumer = module.STATE_TRANSITIONS.mark_paper_fragments_stale
            self.assertEqual(Path(inspect.getsourcefile(consumer)).resolve(),
                             Path(inspect.getsourcefile(shared)).resolve())
            self.assertEqual(consumer.__code__.co_firstlineno, shared.__code__.co_firstlineno)
            self.assertEqual(inspect.getsource(consumer), inspect.getsource(shared))
            fragments = [fragment("paper.q1", "Q1"),
                         fragment("paper.abstract", deps=["paper.q1"]),
                         fragment("paper.q10", "Q10")]
            self.assertEqual(observation(consumer, fragments, {"Q1"}),
                             observation(shared, fragments, {"Q1"}))
            self.assertFalse(hasattr(module, "_mark_paper_fragments_stale"))
            self.assertIn("STATE_TRANSITIONS.mark_paper_fragments_stale(", inspect.getsource(module))
        source = inspect.getsource(BACKEND._retirement_candidate)
        self.assertIn("transitions.mark_paper_fragments_stale(", source)
        self.assertNotIn("from sync_project import", source)
        self.assert_closure("backend shared surface", [fragment("paper.q1", "Q1")], {"Q1"}, ["paper.q1"])


if __name__ == "__main__":
    unittest.main()
