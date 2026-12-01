from copy import deepcopy
import subprocess
import unittest
from pathlib import Path

from current_reading_behavior import VerifiedCheckout, compare, compare_case
from reading_plan_observer import worker

ROOT = Path(__file__).resolve().parents[1]


class CurrentReadingBehaviorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pin = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        cls.checkout = VerifiedCheckout(ROOT, pin)
        cls.original = worker(ROOT, 0)

    def observe(self, candidate):
        return compare_case(self.original, candidate, self.checkout, self.checkout)

    def test_same_checkout_matches_all_fields(self):
        result = self.observe(self.original)
        self.assertTrue(result["pass"], result)
        self.assertTrue(all(item["delta"] == 0 for item in result["metrics"].values()))

    def test_shared_draft_requires_the_actual_contest_and_no_assumed_edition(self):
        reference = worker(ROOT, 18)
        self.assertEqual(reference["id"], "cumcm_writing")
        for field, value in (("competition", "MCM"), ("edition_rules_verified", True),
                             ("language", "en"), ("entrypoint", "other/main.tex")):
            with self.subTest(field=field):
                candidate = deepcopy(reference)
                candidate["plan"]["paper_template"][field] = value
                result = compare_case(reference, candidate, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertIn(f"paper_template.{field}", result["resolver_differences"])

    def test_extra_gate_and_both_ordered_surfaces_fail(self):
        candidate = deepcopy(self.original)
        plan = candidate["plan"]
        plan["pre_delivery_gates"].append({"name": "unregistered"})
        plan["load_order"].reverse()
        plan["reading_plan"]["conditional"].reverse()
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("pre_delivery_gates.length", result["resolver_differences"])
        self.assertIn("load_order[0]", result["resolver_differences"])
        self.assertIn("conditional[0].path", result["reading_differences"])

        candidate = deepcopy(self.original)
        order = candidate["plan"]["load_order"]
        order.insert(1, order[0])
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("load_order.length", result["resolver_differences"])

    def test_both_fingerprints_must_match_git_and_its_order(self):
        for mutation, expected in (("digest", "differs from Git"), ("order", "membership or order"),
                                   ("duplicate", "membership or order")):
            with self.subTest(mutation=mutation):
                candidate = deepcopy(self.original)
                plan = candidate["plan"]
                for projection in (plan["assurance"], plan["reading_plan"]):
                    rows = projection["authority_fingerprint"]["sources"]
                    if mutation == "digest":
                        rows[0]["sha256"] = "0" * 64
                    elif mutation == "order":
                        rows.reverse()
                    else:
                        rows.insert(1, deepcopy(rows[0]))
                result = self.observe(candidate)
                self.assertFalse(result["pass"], result)
                self.assertIn(expected, result["invalid_observation"])

    def test_shorter_selected_read_fails_even_with_honest_byte_counts(self):
        candidate = deepcopy(self.original)
        reading = candidate["plan"]["reading_plan"]
        row = next(item for item in reading["read_now"] if "yaml_paths" in item["selectors"] and item["origin"] == "skill")
        lines = self.checkout.source(row["path"]).decode("utf-8").splitlines(keepends=True)
        interval = next(pair for pair in row["ranges"] if pair[0] < pair[1])
        omitted = len(lines[interval[1] - 1].encode("utf-8"))
        interval[1] -= 1
        row["planned_bytes"] -= omitted
        reading["metrics"]["planned_skill_read_bytes"] -= omitted
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("incomplete YAML selector subtree", result["invalid_observation"])

    def test_forged_metric_and_changed_project_evidence_fail(self):
        candidate = deepcopy(self.original)
        reading = candidate["plan"]["reading_plan"]
        reading["metrics"]["planned_project_read_bytes"] += 1
        result = self.observe(candidate)
        self.assertIn("planned_project_read_bytes", result["invalid_observation"])
        reading["metrics"]["planned_project_read_bytes"] -= 1
        reading["project_sources"][0]["status"] = "unverified"
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("project_sources[0].status", result["reading_differences"])

    def test_missing_case_fails_as_incomplete(self):
        with self.assertRaisesRegex(ValueError, "P2 case IDs"):
            compare([self.original], [self.original], self.checkout, self.checkout)
