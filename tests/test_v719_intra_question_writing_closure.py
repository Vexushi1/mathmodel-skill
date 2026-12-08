import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class TestV719IntraQuestionWritingClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        cls.module02 = (ROOT / "modules/02_model_design.md").read_text(encoding="utf-8")
        cls.taxonomy = (ROOT / "core/task_taxonomy.yaml").read_text(encoding="utf-8")
        cls.numerical = (ROOT / "core/numerical_verification_contract.yaml").read_text(encoding="utf-8")
        cls.approval = (ROOT / "core/model_approval_contract.yaml").read_text(encoding="utf-8")
        cls.workbook = (ROOT / "core/workbook_schema.yaml").read_text(encoding="utf-8")
        cls.project_state = (ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8")
        cls.router = (ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8")

    def test_new_risks_are_review_only_not_blocking(self):
        audit = self.contract["machine_audit_boundary"]
        new_risks = {
            "subsection_order_breaks_local_dependency",
            "question_subsection_overmerge_risk",
            "question_subsection_fragmentation_risk",
            "top_level_framework_reordered_by_writing_rule",
            "decisive_derivation_overcompressed",
            "routine_content_overexpanded",
            "figure_without_identity_or_local_role",
            "figure_feature_without_question_link",
            "unsupported_figure_cause",
            "detached_figure_summary",
            "local_question_section_not_closed_to_answer",
        }
        self.assertTrue(new_risks <= set(audit["may_review"]))
        self.assertTrue(new_risks.isdisjoint(set(audit["may_block"])))
        self.assertIn("detail_quality_from_word_count_only", audit["must_not_claim"])
        self.assertIn("top_level_reordering_permission_from_local_dependency_only", audit["must_not_claim"])
        self.assertIn("subsection_quality_from_heading_length_only", audit["must_not_claim"])

    def test_no_runtime_or_modeling_gate_schema_expansion(self):
        forbidden_tokens = (
            "within_question_subsection_gate",
            "detail_allocation_gate",
            "figure_result_narrative_gate",
            "requires_intra_question_writing",
        )
        protected = "\n".join(
            [
                self.taxonomy,
                self.numerical,
                self.approval,
                self.workbook,
                self.project_state,
                self.router,
                self.module02,
            ]
        )
        for token in forbidden_tokens:
            self.assertNotIn(token, protected)
        self.assertNotIn("within_question_subsection_architecture:", self.module02)
        self.assertNotIn("detail_allocation_governance:", self.module02)
        self.assertNotIn("figure_result_narrative:", self.module02)
        self.assertIn("core/model_approval_contract.yaml#human_approval", self.module02)


if __name__ == "__main__":
    unittest.main()
