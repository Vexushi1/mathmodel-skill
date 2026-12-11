from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class TestWritingExpressionProtocol(unittest.TestCase):
    def test_word_and_latex_adapters_point_to_the_common_writing_guide(self):
        for carrier in ("latex", "docx"):
            with self.subTest(carrier=carrier):
                text = (ROOT / f"modules/05_writing/{carrier}.md").read_text(encoding="utf-8")
                self.assertIn("paper_writing_protocol.md", text)

    def test_output_contract_points_to_shared_authorities(self):
        policy = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))["writing_policy"]
        self.assertEqual(policy["expression_authority"], "modules/05_writing/paper_writing_protocol.md")
        self.assertEqual(policy["template_authority"], "templates/latex/cumcm/hsk/template_manifest.yaml")
        self.assertEqual(policy["latex_adapter"], "modules/05_writing/latex.md")
        self.assertEqual(policy["compact_runtime_contract"], "core/writing_runtime_contract.yaml")
        self.assertEqual(policy["reasoning_contract"], "core/writing_reasoning_contract.yaml")
        self.assertEqual(policy["rule_governance"], "core/writing_reasoning_contract.yaml#rule_governance")
        self.assertEqual(policy["citation_evidence_contract"], "core/writing_reasoning_contract.yaml#citation_evidence")
        self.assertEqual(policy["core_model_summary_contract"],
                         "core/writing_reasoning_contract.yaml#adaptive_core_model_summary")
        self.assertEqual(policy["core_model_summary_rendering_authority"],
                         "templates/latex/cumcm/hsk/template_manifest.yaml#core_model_summary_rendering")

    def test_framework_records_project_specific_writing_choices_only(self):
        framework = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        for token in ("### 当前写作选择", "正文总体结构", "核心模型收束：", "特殊结构例外"):
            self.assertIn(token, framework)
        self.assertIn("只保留当前有效项目事实", framework)
        self.assertNotIn("命题准入检查：", framework)


if __name__ == "__main__":
    unittest.main()
