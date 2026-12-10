"""B2b3c caption-specific precision stays optional and bounded."""
from pathlib import Path
import unittest

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


class FigureCaptionProfileSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = yaml.safe_load((ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8"))
        cls.validator = Draft202012Validator({
            "$ref": "#/$defs/numeric_metric_entry", "$defs": cls.schema["$defs"],
        })

    def test_optional_precision_is_distinct_and_bounded(self):
        self.assertEqual(self.schema["version"], "8.17.0")
        base = {"id": "N1", "metric": "score", "display_form": "decimal", "unit": "ratio",
                "body_decimals": 2, "table_decimals": 4, "status": "current"}
        self.assertTrue(self.validator.is_valid(base))
        for decimals in (0, 3, 30):
            with self.subTest(decimals=decimals):
                self.assertTrue(self.validator.is_valid({**base, "figure_caption_decimals": decimals}))
        for decimals in (-1, 31, 2.5, True, None, "3"):
            with self.subTest(decimals=decimals):
                self.assertFalse(self.validator.is_valid({**base, "figure_caption_decimals": decimals}))
        self.assertEqual(base["body_decimals"], 2)
        self.assertEqual(base["table_decimals"], 4)

    def test_current_caption_gate_keeps_its_own_precision_and_original_scalar_source(self):
        contract = yaml.safe_load((ROOT / "core/claim_consumption_contract.yaml").read_text(encoding="utf-8"))
        self.assertEqual(contract["version"], "2.0.0")
        caption = contract["figure_caption_numeric_audit"]
        self.assertEqual(caption["precision_field"], "paper_framework.numeric_profile[].figure_caption_decimals")
        self.assertEqual(caption["read_only_report"], "figure_caption_numeric_checks")
        self.assertEqual(caption["formal_gate"], "current_caption_numeric_must_match")
        self.assertEqual(caption["source"], "live_B1_original_scalar_evidence_and_current_Numeric_Profile")
        self.assertEqual(caption["precision_fallback"], "none_from_abstract_body_table_or_submission")
        self.assertEqual(caption["unit_and_display_form"], "existing_Numeric_Profile_only")
        self.assertEqual(caption["visual_and_caption_semantics"], "not_assessed")
        formal = contract["formal_selected_paper_gate"]
        self.assertEqual(formal["read_only_entrypoint"], "scripts/claim_consumption.py#formal_paper_gate")
        self.assertEqual(formal["bound_figure_status"],
                         "identity_matched_source_current_approval_freshness_current_caption_numeric_matched")
        self.assertEqual(contract["activation"]["current"]["record_format"], "2.0.0")


if __name__ == "__main__":
    unittest.main()
