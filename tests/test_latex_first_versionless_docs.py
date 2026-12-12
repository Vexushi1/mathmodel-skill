from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parent.parent


class LatexFirstVersionlessDocsTests(unittest.TestCase):
    def test_initial_full_workflow_pauses_before_writing(self):
        router = yaml.safe_load(
            (ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8")
        )
        full = router["routing"]["full_workflow"]
        loaded = list(full.get("load", [])) + list(full.get("then", []))
        self.assertNotIn("modules/05_writing/docx.md", loaded)
        self.assertNotIn("packs/artifact/docx.md", loaded)
        self.assertNotIn("modules/05_writing/latex.md", loaded)
        self.assertIn("modules/03_solve_validate.md", loaded)
        self.assertTrue(full["pause_for_user_execution"])
        self.assertEqual(full["delivery_scope"], "code")

    def test_explicit_latex_and_docx_routes_remain_available(self):
        router = yaml.safe_load(
            (ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8")
        )
        latex = router["routing"]["latex"]
        self.assertEqual(latex["delivery_scope"], "latex")
        self.assertIn("modules/05_writing/latex.md", latex["load"])
        docx = router["routing"]["docx"]
        self.assertEqual(docx["delivery_scope"], "docx")
        self.assertIn("modules/05_writing/docx.md", docx["load"])

    def test_manifest_and_output_contract_are_latex_first(self):
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
        full = router["routing"]["full_workflow"]
        loaded = list(full.get("load", [])) + list(full.get("then", []))
        self.assertNotIn("modules/05_writing/docx.md", loaded)
        self.assertNotIn("modules/05_writing/latex.md", loaded)
        self.assertIn("writing_docx", manifest["modules"])
        self.assertIn("writing_latex", manifest["modules"])
        self.assertNotIn("workflow_profiles", manifest)
        output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        policy = output["writing_policy"]
        self.assertEqual(policy["default_mode"], "latex_first")
        self.assertEqual(policy["docx_mode"], "explicit_only_independent")
        self.assertFalse(policy["docx_is_latex_prerequisite"])

    def test_registered_navigation_uses_published_documents(self):
        bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8"))
        documents = bootstrap["compatibility"]["versionless_active_documents"]
        self.assertCountEqual(documents, ["PROJECT_INSTRUCTIONS.md", "RUNTIME_ROUTER.md",
                                          "SKILL_FILE_INDEX.md", "TEMPLATE_INDEX.md"])
        for relative in documents:
            with self.subTest(relative=relative):
                self.assertTrue((ROOT / relative).is_file())
        self.assertEqual(list(ROOT.glob("*_V622.md")), [])


if __name__ == "__main__":
    unittest.main()
