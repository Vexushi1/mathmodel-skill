from copy import deepcopy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_template_manifest import validate_template_manifest


class TestV803CoreModelSummaryVocabulary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reasoning = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        cls.manifest = yaml.safe_load((ROOT / "templates/latex/cumcm/hsk/template_manifest.yaml").read_text(encoding="utf-8"))

    def test_semantic_and_rendering_modes_are_explicitly_distinct(self):
        summary = self.reasoning["adaptive_core_model_summary"]
        rendering = self.manifest["core_model_summary_rendering"]
        self.assertEqual(summary["semantic_summary_mode"]["field_role"], "mathematical_narrative_need")
        self.assertEqual(summary["semantic_summary_mode"]["values"], ["required", "inline", "not_applicable"])
        self.assertEqual(rendering["rendering_mode"]["field_role"], "cumcm_presentation")
        self.assertEqual(rendering["rendering_mode"]["values"], ["displayed", "inline", "omitted"])

    def test_template_maps_each_model_summary_to_its_current_presentation(self):
        summary = self.reasoning["adaptive_core_model_summary"]
        rendering = self.manifest["core_model_summary_rendering"]
        self.assertEqual(summary["presentation"],
                         "templates/latex/cumcm/hsk/template_manifest.yaml#core_model_summary_rendering")
        self.assertEqual(rendering["semantic_to_rendering_mode"],
                         {"required": "displayed", "inline": "inline", "not_applicable": "omitted"})

    def test_current_summary_fields_replace_retired_aliases(self):
        summary = self.reasoning["adaptive_core_model_summary"]
        rendering = self.manifest["core_model_summary_rendering"]
        for current in (summary, rendering):
            self.assertNotIn("modes", current)
            self.assertNotIn("legacy_modes_field", current)

    def test_missing_current_mapping_cannot_fall_back_to_old_modes(self):
        with tempfile.TemporaryDirectory() as temporary:
            template = Path(temporary) / "template"
            shutil.copytree(ROOT / "templates/latex/cumcm/hsk", template)
            path = template / "template_manifest.yaml"
            self.assertEqual(validate_template_manifest(path), [])
            for missing in ("rendering_mode", "semantic_to_rendering_mode"):
                for old_modes in (False, True):
                    with self.subTest(missing=missing, old_modes=old_modes):
                        manifest = deepcopy(self.manifest)
                        rendering = manifest["core_model_summary_rendering"]
                        del rendering[missing]
                        if old_modes:
                            rendering["modes"] = ["displayed", "inline", "omitted"]
                        path.write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
                        self.assertEqual(validate_template_manifest(path), [
                            "core_model_summary_rendering must map each semantic mode to a declared rendering mode",
                        ])

    def test_rendering_behavior_and_simple_problem_boundary_are_unchanged(self):
        rendering = self.manifest["core_model_summary_rendering"]
        self.assertFalse(rendering["independent_named_subsection_default"])
        self.assertTrue(rendering["simple_problem_anti_bloat"])
        question = (ROOT / "templates/latex/cumcm/hsk/sections/06_question1.tex").read_text(encoding="utf-8")
        self.assertNotIn(r"\subsection{核心模型汇总}", question)


if __name__ == "__main__":
    unittest.main()
