from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestWritingStructureStyle(unittest.TestCase):

    def test_template_maps_every_summary_mode_to_one_display(self):
        import yaml

        template = ROOT / "templates/latex/cumcm/hsk/template_manifest.yaml"
        with template.open(encoding="utf-8") as stream:
            rendering = yaml.safe_load(stream)["core_model_summary_rendering"]
        self.assertEqual(rendering["semantic_to_rendering_mode"],
                         {"required": "displayed", "inline": "inline", "not_applicable": "omitted"})
        self.assertEqual(set(rendering["semantic_to_rendering_mode"].values()),
                         set(rendering["rendering_mode"]["values"]))

    def test_proposition_pack_remains_optional(self):
        import yaml
        text = (ROOT / "packs/artifact/proposition_proof.md").read_text(encoding="utf-8")
        output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        reasoning = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        contract = output["proposition_contract"]
        governance = reasoning["proposition_governance"]

        # Optional use and a hard full-paper limit are independent requirements.
        self.assertIs(contract["optional"], True)
        self.assertEqual(contract["detail_pack"], "packs/artifact/proposition_proof.md")
        self.assertEqual(contract["lazy_load_when"],
                         ["explicit_proof_request", "proposition_count_greater_than_zero"])
        self.assertEqual(contract["authority"],
                         "core/writing_reasoning_contract.yaml#proposition_governance")
        self.assertIn(contract["authority"], text)
        self.assertEqual(contract["default_budget"], [0, 4])
        self.assertEqual(governance["default_budget"], [0, 4])
        self.assertEqual(governance["governance_level"], "hard")
        self.assertEqual(governance["maximum_body_propositions"], 4)
        for rule in (contract, governance):
            self.assertEqual(rule["count_scope"], "full_paper_body")
            self.assertEqual(rule["over_budget_action"], "revise_body_plan_required")
            self.assertIs(rule["automatic_rejection_over_budget"], True)
        self.assertIn("全文正文正式命题最多 4 个，不设超额例外", text)
        self.assertIn("全文计数只统计正文实际保留的正式命题", text)
        self.assertIn("核心证明和关键推导必须保持正文数学闭环", text)
        self.assertNotIn("不是绝对上限", text)
        self.assertNotIn("不自动否决", text)


if __name__ == "__main__":
    unittest.main()
