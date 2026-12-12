from pathlib import Path

import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class TestV750WritingReasoningArchitecture(unittest.TestCase):

    def test_formula_chain_has_source_derivation_destination_and_internal_trace(self):
        data = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        chain = data["formula_reasoning_chain"]
        self.assertEqual(chain["chain"], ["source", "derivation", "destination"])
        self.assertIn("verified_standard_theorem", chain["source_allowed"])
        self.assertIn("build_constraint", chain["destination_allowed"])
        trace = chain["internal_trace"]
        self.assertEqual(trace["status_values"], ["closed", "gap", "stale"])
        for field in ("formula_id", "question", "source", "derivation", "destination", "status"):
            self.assertIn(field, trace["required_fields"])
        self.assertEqual(chain["formula_role_taxonomy"]["roles"]["supporting_derivation"]["paper_policy"],
                         "compress_only_if_core_derivation_body_closure_remains_recoverable")

    def test_shared_foundation_and_progression_are_conditional(self):
        data = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        shared = data["shared_foundation"]
        progression = data["cross_question_progression"]
        self.assertEqual(shared["default"], "adaptive")
        self.assertEqual(shared["naming"], "dynamic")
        self.assertIn("question_specific_optimum_or_result", shared["forbidden_contents"])
        self.assertEqual(progression["activate_when"], "actual_dependency_exists")
        self.assertEqual(
            progression["paragraph_information_order"],
            [
                "inherited_structure", "new_object_condition_or_requirement",
                "changed_modeling_difficulty", "model_and_solver_increment",
            ],
        )

    def test_structure_precedes_algorithm_and_parameters_require_evidence(self):
        data = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        simplify = data["structure_before_algorithm"]
        params = data["numerical_parameter_evidence"]
        self.assertEqual(simplify["check_order"][-1], "final_solver_selection")
        self.assertIn("problem_structure", simplify["writing_order"])
        self.assertIn("candidate_range", params["chain"])
        self.assertIn("selected_value", params["chain"])
        self.assertIn("optimization", params["evidence_by_family"])

    def test_multi_method_validation_has_numerical_and_structural_levels(self):
        data = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        two = data["multi_method_validation"]["two_levels"]
        self.assertIn("numerical_consistency", two)
        self.assertIn("structural_consistency", two)

    def test_framework_records_project_reasoning_without_copying_manual(self):
        framework = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        self.assertIn("### 共享基础与跨问增量", framework)
        self.assertIn("### 核心公式 Trace", framework)
        self.assertIn("### 数值参数依据", framework)
        self.assertIn("### Citation Evidence", framework)
        self.assertIn("paper_writing_protocol.md#确认本轮写作输入", framework)
        self.assertNotIn("命题准入检查：", framework)

    def test_reasoning_chain_is_registered_in_manifest_and_output_contract(self):
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["contracts"]["writing_reasoning"], "core/writing_reasoning_contract.yaml")
        self.assertIn("formula_reasoning_chain", manifest["artifact_catalog"])
        self.assertIn("formula_reasoning_chain", manifest["modules"]["model_design"]["outputs"])
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
        self.assertIn("formula_reasoning_chain", router["routing"]["new_problem_design"]["terminal_outputs"])
        self.assertEqual(output["writing_reasoning_contract"], "core/writing_reasoning_contract.yaml")
        self.assertEqual(output["writing_policy"]["reasoning_contract"], "core/writing_reasoning_contract.yaml")

    def test_machine_audit_explicitly_rejects_semantic_overclaim(self):
        data = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        boundary = data["machine_audit_boundary"]
        self.assertTrue(boundary["report_only_for_semantic_style_risks"])
        self.assertIn("mathematical_correctness_from_regex", boundary["must_not_claim"])
        self.assertIn("formula_source_semantic_validity_from_keywords_only", boundary["must_not_claim"])
        self.assertIn("citation_semantic_support_from_key_presence_only", boundary["must_not_claim"])


if __name__ == "__main__":
    unittest.main()
