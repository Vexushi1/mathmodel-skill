"""B2b3a Figure identity declarations: closed shape and claim/fragment references only."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_project_state as state_validator
from tests.claim_fixture import record


def framework():
    return {
        "claim_evidence": record(),
        "claim_consumption_policy": {
            "protocol_version": "2.0.0",
            "paper_source": {"format": "latex", "entrypoint": "final_latex/main.tex"},
            "required_consumptions": [
                {"claim_id": "gain_claim", "fragment_kinds": ["figure_or_table_claim"]},
            ],
            "figure_bindings": [
                {"figure_id": "Q1_F01", "fragment_id": "paper.figure.q1",
                 "carrier_locator": {"kind": "latex_label", "value": "fig:q1-cost"},
                 "image_path": "figures/Q1_F01.png",
                 "source_bindings": [{"source_id": "baseline", "sheet": "measurements",
                                      "required_headers": ["value"]}]},
            ],
        },
        "paper_fragments": [
            {"id": "paper.figure.q1", "kind": "figure_or_table_claim", "scope": "Q1",
             "depends_on": ["claim:gain_claim"], "anchor": "cost",
             "source_file": "final_latex/main.tex", "status": "current"},
        ],
    }


class FigureBindingsSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = yaml.safe_load((ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8"))
        cls.schema = schema
        cls.validator = Draft202012Validator({
            "$ref": "#/$defs/claim_consumption_policy", "$defs": schema["$defs"],
        })

    def test_optional_closed_identity_rows_require_current_policy(self):
        self.assertEqual(self.schema["version"], "8.17.0")
        base = framework()["claim_consumption_policy"]
        self.assertTrue(self.validator.is_valid(base))
        self.assertTrue(self.validator.is_valid({key: value for key, value in base.items()
                                                 if key != "figure_bindings"}))
        self.assertTrue(self.validator.is_valid({**base, "figure_bindings": []}))
        for mode in ("observe", "propagate", "enforce_latex_text", None):
            with self.subTest(mode=mode):
                self.assertFalse(self.validator.is_valid({**base, "mode": mode}))
        self.assertFalse(self.validator.is_valid({**base, "figure_bindings": [
            {**base["figure_bindings"][0], "approved": True}]}))
        self.assertFalse(self.validator.is_valid({**base, "figure_bindings": [
            {"figure_id": "Q1_F01", "fragment_id": "paper.figure.q1", "image_path": "figures/Q1_F01.png"}]}))
        self.assertFalse(self.validator.is_valid({**base, "figure_bindings": base["figure_bindings"] * 129}))

    def test_literal_ids_labels_and_normalized_figure_paths(self):
        base = framework()["claim_consumption_policy"]
        row = base["figure_bindings"][0]
        for key, invalid in (
            ("figure_id", ""), ("figure_id", "  "), ("figure_id", "Q1|F01"),
            ("figure_id", "Q1`F01"), ("figure_id", "Q1\nF01"), ("figure_id", "F" * 129),
            ("fragment_id", "q1.figure"), ("carrier_locator", "fig:{q1}"),
            ("carrier_locator", "\\label{fig:q1}"), ("carrier_locator", "fig:q1 cost"),
            ("image_path", "../figures/Q1_F01.png"),
            ("image_path", "figures/../Q1_F01.png"),
            ("image_path", "问题一求解/./Q1_F01.png"),
            ("image_path", "figures//Q1_F01.png"),
            ("image_path", "/figures/Q1_F01.png"),
            ("image_path", "C:/figures/Q1_F01.png"),
            ("image_path", "figures\\Q1_F01.png"),
            ("image_path", "问题一求解/Q1\x00F01.png"),
            ("image_path", "问题一求解/Q1\x7fF01.png"),
            ("image_path", "figures/Q1_F01.jpg"),
            ("image_path", "figures/Q1_F01.PNG"),
        ):
            with self.subTest(key=key, invalid=invalid):
                changed_row = deepcopy(row)
                if key == "carrier_locator":
                    changed_row[key]["value"] = invalid
                else:
                    changed_row[key] = invalid
                changed = {**base, "figure_bindings": [changed_row]}
                self.assertFalse(self.validator.is_valid(changed))
                if key == "image_path":
                    state = framework()
                    state["claim_consumption_policy"] = changed
                    self.assertTrue(any("normalized project-relative" in issue for issue in
                                        state_validator._validate_claim_consumption_policy(state)))
        for path in ("figures/Q1_F01.pdf", "figures/panels/Q1_F01.svg",
                     "问题一求解/当前图.pdf", "图一.png"):
            policy = {**base, "figure_bindings": [{**row, "image_path": path}]}
            self.assertTrue(self.validator.is_valid(policy))
            state = framework()
            state["claim_consumption_policy"] = policy
            self.assertEqual(state_validator._validate_claim_consumption_policy(state), [])

    def test_bound_fragment_requires_registered_figure_claim_obligation(self):
        good = framework()
        self.assertEqual(state_validator._validate_claim_consumption_policy(good), [])
        cases = (
            (lambda item: item["paper_fragments"][0].update(id="paper.other"), "unknown paper fragment"),
            (lambda item: item["paper_fragments"][0].update(kind="question_result_text"),
             "figure_or_table_claim fragment"),
            (lambda item: item["paper_fragments"][0].update(status="pending"), "current or stale fragment"),
            (lambda item: item["paper_fragments"][0].update(depends_on=[]), "Figure obligation edge"),
            (lambda item: item["paper_fragments"][0].update(depends_on=["claim:unknown"]),
             "Figure obligation edge"),
            (lambda item: item["claim_consumption_policy"]["required_consumptions"][0].update(
                fragment_kinds=["abstract_claim"]), "Figure obligation edge"),
        )
        for change, marker in cases:
            with self.subTest(marker=marker):
                item = deepcopy(good)
                change(item)
                self.assertTrue(any(marker in issue for issue in
                                    state_validator._validate_claim_consumption_policy(item)))

    def test_each_of_four_identity_keys_is_unique_without_file_approval(self):
        base = framework()
        first = base["claim_consumption_policy"]["figure_bindings"][0]
        for key in ("figure_id", "fragment_id", "carrier_locator", "image_path"):
            with self.subTest(key=key):
                item = deepcopy(base)
                second = {**deepcopy(first), "figure_id": "Q1_F02", "fragment_id": "paper.figure.q2",
                          "carrier_locator": {"kind": "latex_label", "value": "fig:q1-alt"},
                          "image_path": "figures/missing_image.svg"}
                second[key] = deepcopy(first[key])
                item["claim_consumption_policy"]["figure_bindings"].append(second)
                self.assertTrue(any(f".{key} duplicates" in issue for issue in
                                    state_validator._validate_claim_consumption_policy(item)))
        # A declaration is valid even before an image exists; approval belongs to the live audit.
        self.assertEqual(state_validator._validate_claim_consumption_policy(base), [])

    def test_missing_policy_and_malformed_opt_in_fail_closed(self):
        state = framework()
        state.pop("claim_consumption_policy")
        self.assertEqual(state_validator._validate_claim_consumption_policy(state), [])
        state = framework()
        state["claim_consumption_policy"]["figure_bindings"] = None
        self.assertTrue(any("must be an array" in issue for issue in
                            state_validator._validate_claim_consumption_policy(state)))
        state["claim_consumption_policy"]["figure_bindings"] = [{"figure_id": "Q1_F01"}]
        self.assertTrue(state_validator._validate_claim_consumption_policy(state))
        self.assertFalse(self.validator.is_valid(state["claim_consumption_policy"]))

    def test_current_project_declares_figure_before_file_exists_and_keeps_repair_binding(self):
        state = yaml.safe_load((ROOT / "state/project_state.example.yaml").read_text(encoding="utf-8"))
        paper = framework()
        policy = paper['claim_consumption_policy']
        binding = policy['figure_bindings'][0]
        binding['image_path'] = '问题一求解/当前图.pdf'
        state["paper_framework"].update(paper)
        self.assertEqual(state_validator.validate_state_payload(state, project_root=ROOT), [])
        state["paper_framework"]["paper_fragments"][0]["status"] = "stale"
        self.assertEqual(state_validator.validate_state_payload(state, project_root=ROOT), [])
        binding['fragment_id'] = 'paper.missing'
        self.assertTrue(any("unknown paper fragment" in issue for issue in
                            state_validator.validate_state_payload(state, project_root=ROOT)))

    def test_current_policy_keeps_stale_figure_identity_binding_for_repair(self):
        state = framework()
        policy = state["claim_consumption_policy"]
        state["paper_fragments"][0]["status"] = "stale"
        self.assertTrue(self.validator.is_valid(policy))
        self.assertEqual(state_validator._validate_claim_consumption_policy(state), [])


if __name__ == "__main__":
    unittest.main()
