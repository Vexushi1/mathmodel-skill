from __future__ import annotations

import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class MechanismTemplateCompatibilityHygieneTests(unittest.TestCase):
    def test_mechanism_route_reaches_the_figure_contract_and_framework(self):
        manifest = yaml.safe_load(read("core/module_manifest.yaml"))
        figures = manifest["modules"]["figure_evidence"]
        self.assertEqual(figures["input_profiles"]["mechanism"], ["model_paper_framework", "mechanism_contracts"])
        contract = "templates/figure/mechanism_contract.md"
        self.assertIn(contract, read(figures["path"]))
        self.assertIn(contract, read("packs/artifact/figure.md"))
        fields = {row.split("|")[1].strip() for row in read(contract).splitlines() if row.startswith("|")}
        self.assertTrue({"对应问题", "Model link", "Formula link", "Paper location"} <= fields)
        self.assertIn("模型论文框架.md", read("packs/artifact/figure.md"))

    def test_current_practical_check_remains_an_active_substantive_checklist(self):
        practical = read("templates/figure/mechanism_practical_check.md")
        self.assertIn("图前六问", practical)
        self.assertIn("spec_draft → drawio_generated → structure_checked → preview_rendered → visual_reviewed → approved_for_paper", practical)


if __name__ == "__main__":
    unittest.main()
