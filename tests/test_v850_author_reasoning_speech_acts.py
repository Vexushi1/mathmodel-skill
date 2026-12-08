"""v8.5 Author Reasoning Voice contracts and fixed evidence boundaries.

These tests protect routing, semantic invariants and fixed trial facts. They are
not prose-quality scores, pronoun quotas, authorship detectors or mathematical
validity judges.
"""
from pathlib import Path

from module06_sources import review_text
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "modules/05_writing/paper_writing_protocol.md"
CONTRACT = ROOT / "core/writing_reasoning_contract.yaml"
EXAMPLES = ROOT / "modules/05_writing/references/model_solution_reasoning_examples.md"
CLEANUP = ROOT / "modules/05_writing/ai_cleanup.md"
FIXTURE = ROOT / "tests/fixtures/writing_reasoning_voice_cases.yaml"
AUTHORITY = "modules/05_writing/paper_writing_protocol.md#统一术语并规范引用和行文"


def read(path):
    return path.read_text(encoding="utf-8")


class AuthorReasoningContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reasoning = yaml.safe_load(read(CONTRACT))
        cls.protocol = read(PROTOCOL)
        cls.examples = read(EXAMPLES)
        cls.cleanup = read(CLEANUP)
        cls.review = review_text(ROOT)
        cls.trace = cls.reasoning["prose_style"]["human_reasoning_trace"]

    def test_schema_and_single_prose_authority(self):
        self.assertEqual(self.reasoning["schema_version"], "1.11.0")
        self.assertEqual(self.trace["prose_authority"], AUTHORITY)
        self.assertEqual(self.protocol.splitlines().count("## 统一术语并规范引用和行文"), 1)
        self.assertIn("../paper_writing_protocol.md#统一术语并规范引用和行文", self.examples)

    def test_speech_act_taxonomy_is_complete_without_pronoun_quota(self):
        expected = {
            "observation", "open_question", "inquiry", "judgment", "choice",
            "reduction", "introduction", "derivation", "interpretation",
            "validation", "qualification",
        }
        self.assertEqual(set(self.trace["speech_acts"]), expected)
        roles = self.trace["subject_roles"]
        self.assertEqual(roles["quota"], "none")
        self.assertIn("pronoun_frequency_target", self.trace["prohibit"])
        self.assertIn("authorship_inference_from_voice", self.trace["prohibit"])

    def test_question_closure_and_claim_strength_are_evidence_bound(self):
        closure = self.trace["question_closure"]
        self.assertEqual(
            set(closure["allowed_outcomes"]),
            {
                "answered_by_downstream_operation",
                "explicitly_deferred_to_named_validation",
                "retained_as_unverified_hypothesis",
            },
        )
        self.assertIn(
            "rhetorical_question_without_mathematical_destination",
            closure["prohibition"],
        )
        self.assertEqual(
            self.trace["claim_strength_alignment"]["rule"],
            "prose_claim_strength_must_not_exceed_evidence_strength",
        )

    def test_author_expression_uses_general_paragraph_necessity(self):
        self.assertNotIn("necessity_tests", self.trace)
        self.assertNotIn("necessity_rule", self.trace)
        section = self.protocol.split("## 统一术语并规范引用和行文\n", 1)[1].split("\n## ", 1)[0]
        for phrase in ("对象或变量作主语", "我们", "本文", "推导或已有检验回答", "哪一步尚待验证"):
            self.assertIn(phrase, section)
        for removed in ("Reasoning Necessity", "Problem-Specificity"):
            self.assertNotIn(removed, section)
            self.assertNotIn(removed, self.review)

    def test_cleanup_and_review_consume_authority_and_explicitly_reject_voice_scoring(self):
        for text in (self.cleanup, self.review):
            self.assertIn("paper_writing_protocol.md#统一术语并规范引用和行文", text)
            # These strings are present only to make the prohibited diagnostics explicit;
            # their presence is not an implementation of a score.
            self.assertIn("first_person_ratio", text)
            self.assertIn("human_like_score", text)
            self.assertIn("AI_like_score", text)
            self.assertIn("不得", text)
        self.assertIn("Keep / Compress / Re-subject / Delete", self.cleanup)
        # General paragraph necessity remains; no first-person-specific test.
        self.assertNotIn("Problem-Specificity", self.protocol)
        self.assertIn("Paragraph Necessity、Model Rationale 与 Detail Allocation", self.cleanup)
        self.assertNotIn("Problem-Specificity", self.cleanup)
        for phrase in ("Author Reasoning Semantic Review", "结论强度是否符合证据"):
            self.assertIn(phrase, self.review)

    def test_machine_boundary_denies_pronoun_or_authorship_inference(self):
        boundary = set(self.reasoning["machine_audit_boundary"]["must_not_claim"])
        self.assertIn("author_reasoning_quality_from_pronoun_frequency_or_question_marks", boundary)
        self.assertIn("authorship_or_ai_usage_from_author_voice_style", boundary)
        self.assertIn("question_closure_from_surface_phrase_presence_only", boundary)
        self.assertIn("problem_specificity_from_object_name_overlap_only", boundary)

    def test_examples_include_positive_negative_and_no_change_cases(self):
        for phrase in ("严格递增", "若只做了启发式筛选", "相应的界或证明", "因果解释", "原句已准确时直接保留",
                       "只有单次结果时", "平均绝对误差为 $1$", "最大绝对误差为 $3$"):
            self.assertIn(phrase, self.examples)


class FixedVoiceCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = yaml.safe_load(read(FIXTURE))
        cls.cases = {case["id"]: case for case in data["cases"]}

    def test_fixture_has_eight_non_template_cases(self):
        self.assertEqual(len(self.cases), 8)
        self.assertEqual(len(set(self.cases)), 8)

    def test_prediction_facts_preserve_local_error(self):
        f = self.cases["local_prediction_error"]["facts"]
        residual = [y - p for y, p in zip(f["test_observation"], f["test_prediction"])]
        self.assertEqual(residual, f["residual"])
        self.assertEqual(sum(abs(x) for x in residual) / len(residual), f["mae"])
        self.assertEqual(max(abs(x) for x in residual), f["max_absolute_error"])

    def test_supply_case_really_needs_period_constraints(self):
        f = self.cases["period_specific_supply"]["facts"]
        self.assertFalse(f["interperiod_transfer_allowed"])
        self.assertTrue(all(f["batch_size"] < demand for demand in f["demands"]))
        self.assertGreaterEqual(2 * f["batch_size"], max(f["demands"]))

    def test_heuristic_case_has_no_global_certificate(self):
        f = self.cases["heuristic_best_found"]["facts"]
        self.assertEqual(f["evidence_level"], "HEURISTIC")
        self.assertTrue(f["multistart_checked"])
        self.assertFalse(f["global_certificate"])

    def test_direct_case_protects_anti_bloat(self):
        f = self.cases["direct_heat_balance"]["facts"]
        self.assertTrue(f["direct_relation_sufficient"])
        self.assertFalse(f["solver_needed"])
        self.assertFalse(f["extra_validation_needed"])


if __name__ == "__main__":
    unittest.main()
