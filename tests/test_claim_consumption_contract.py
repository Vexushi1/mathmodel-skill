"""Current paper record shape and claim/fragment reference validation."""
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
                {"claim_id": "gain_claim", "fragment_kinds": ["abstract_claim", "question_result_text"]},
            ],
        },
        "paper_fragments": [
            {"id": "paper.abstract.q1", "kind": "abstract_claim", "scope": "Q1",
             "depends_on": ["claim:gain_claim"], "anchor": "cost reduction",
             "source_file": "final_latex/main.tex", "status": "current"},
            {"id": "paper.result.q1", "kind": "question_result_text", "scope": "Q1",
             "depends_on": ["claim:gain_claim"], "anchor": "cost reduction result",
             "source_file": "final_latex/main.tex", "status": "current"},
        ],
    }


def selected_framework(carrier="docx"):
    item = framework()
    item["paper_fragments"].append({
        "id": "paper.figure.q1", "kind": "figure_or_table_claim", "scope": "Q1",
        "depends_on": ["claim:gain_claim"], "anchor": "Accepted figure", "status": "current",
    })
    entrypoint = ("draft_docx/paper.docx" if carrier == "docx"
                  else "final_latex/main.tex")
    source_file = entrypoint if carrier == "docx" else "final_latex/sections/q1.tex"
    for fragment in item["paper_fragments"]:
        fragment["source_file"] = source_file
    locator = ({"kind": "docx_bookmark", "value": "fig_q1",
                "body_reference": "See Figure 1."}
               if carrier == "docx" else
               {"kind": "latex_label", "value": "fig:q1"})
    item["claim_consumption_policy"] = {
        "protocol_version": "2.0.0",
        "paper_source": {"format": carrier, "entrypoint": entrypoint},
        "required_consumptions": [{
            "claim_id": "gain_claim",
            "fragment_kinds": ["abstract_claim", "question_result_text",
                               "figure_or_table_claim"],
        }],
        "figure_bindings": [{
            "figure_id": "Q1_F01", "fragment_id": "paper.figure.q1",
            "carrier_locator": locator, "image_path": "figures/q1.png",
            "source_bindings": [{"source_id": "baseline", "sheet": "measurements",
                                 "required_headers": ["metric", "value"]}],
        }],
    }
    return item


class ClaimConsumptionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = yaml.safe_load((ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8"))
        cls.policy_validator = Draft202012Validator({
            "$ref": "#/$defs/claim_consumption_policy", "$defs": cls.schema["$defs"],
        })

    def test_current_closed_policy_and_bounded_obligations(self):
        self.assertEqual(self.schema["version"], "8.17.0")
        paper = self.schema["properties"]["paper_framework"]
        self.assertNotIn("claim_consumption_policy", paper["required"])
        self.assertEqual(paper["properties"]["claim_consumption_policy"],
                         {"$ref": "#/$defs/claim_consumption_policy"})
        valid = framework()["claim_consumption_policy"]
        self.assertTrue(self.policy_validator.is_valid(valid))
        for version, mode in (("1.0.0", "observe"), ("1.1.0", "propagate"),
                              ("1.2.0", "enforce_latex_text"),
                              ("1.3.0", "enforce_latex_text_and_figure_chain"),
                              ("1.4.0", "enforce_latex_text_and_figure_chain"),
                              ("1.5.0", "enforce_selected_paper_claim_chain")):
            with self.subTest(version=version):
                self.assertFalse(self.policy_validator.is_valid(
                    {**valid, "protocol_version": version, "mode": mode}))
                self.assertFalse(self.policy_validator.is_valid({**valid, "protocol_version": version}))
        for bad in (None, {}, {**valid, "mode": "enforce"},
                    {**valid, "mode": "propagate"},
                    {**valid, "protocol_version": "1.1.0"},
                    {**valid, "protocol_version": "1.2.0"},
                    {**valid, "mode": "enforce_latex_text"},
                    {**valid, "mode": None},
                    {**valid, "protocol_version": None},
                    {key: value for key, value in valid.items() if key != "paper_source"},
                    {key: value for key, value in valid.items() if key != "protocol_version"},
                    {**valid, "protocol_version": "9.0.0"},
                    {**valid, "mode": "enforce_selected_paper_claim_chain"},
                    {**valid, "source_format": "modular_latex"},
                    {**valid, "required_consumptions": []},
                    {**valid, "required_consumptions": [valid["required_consumptions"][0]] * 513},
                    {**valid, "required_consumptions": [{"claim_id": "gain_claim", "fragment_kinds": []}]},
                    {**valid, "required_consumptions": [{"claim_id": "gain_claim", "fragment_kinds": ["abstract_claim"] * 2}]},
                    {**valid, "required_consumptions": [{"claim_id": "gain_claim", "fragment_kinds": ["invented"]}]},
                    {**valid, "required_consumptions": [{"claim_id": "bad:id", "fragment_kinds": ["abstract_claim"]}]}):
            with self.subTest(bad=bad):
                self.assertFalse(self.policy_validator.is_valid(bad))

    def test_fragment_schema_accepts_real_project_relative_tex_source(self):
        validator = Draft202012Validator({
            "$ref": "#/$defs/paper_fragment_entry", "$defs": self.schema["$defs"],
        })
        fragment = deepcopy(framework()["paper_fragments"][0])
        fragment["source_file"] = "final_latex/frontmatter/abstract.tex"
        self.assertTrue(validator.is_valid(fragment))
        fragment["source_file"] = "outside/abstract.tex"
        self.assertFalse(validator.is_valid(fragment))

    def test_selected_latex_and_docx_fragments_keep_their_carrier_shape(self):
        paper_schema = deepcopy(self.schema["properties"]["paper_framework"])
        paper_schema["$defs"] = self.schema["$defs"]
        validator = Draft202012Validator(paper_schema)
        example = yaml.safe_load(
            (ROOT / "state/project_state.example.yaml").read_text(encoding="utf-8")
        )["paper_framework"]

        latex = deepcopy(example)
        latex.update(framework())
        self.assertTrue(validator.is_valid(latex), list(validator.iter_errors(latex)))
        latex["paper_fragments"][0]["source_file"] = "draft_docx/paper.docx"
        self.assertFalse(validator.is_valid(latex))
        self.assertTrue(any("final_latex TeX source" in issue for issue in
                            state_validator._validate_claim_consumption_policy(latex)))

        selected = deepcopy(example)
        selected.update(selected_framework("docx"))
        self.assertTrue(validator.is_valid(selected), list(validator.iter_errors(selected)))
        self.assertEqual(state_validator._validate_claim_consumption_policy(selected), [])

    def test_current_relation_validator_fails_closed_on_carrier_mismatches(self):
        cases = []

        missing_source = selected_framework("docx")
        missing_source["claim_consumption_policy"].pop("paper_source")
        cases.append(("missing paper_source", missing_source))

        entrypoint_mismatch = selected_framework("docx")
        entrypoint_mismatch["claim_consumption_policy"]["paper_source"]["entrypoint"] = (
            "final_latex/main.tex"
        )
        cases.append(("format entrypoint mismatch", entrypoint_mismatch))

        docx_fragment_mismatch = selected_framework("docx")
        docx_fragment_mismatch["paper_fragments"][0]["source_file"] = "draft_docx/other.docx"
        cases.append(("docx fragment mismatch", docx_fragment_mismatch))

        latex_fragment_mismatch = selected_framework("latex")
        latex_fragment_mismatch["paper_fragments"][0]["source_file"] = "draft_docx/paper.docx"
        cases.append(("latex fragment mismatch", latex_fragment_mismatch))

        docx_locator_mismatch = selected_framework("docx")
        docx_locator_mismatch["claim_consumption_policy"]["figure_bindings"][0][
            "carrier_locator"
        ] = {"kind": "latex_label", "value": "fig:q1"}
        cases.append(("docx locator mismatch", docx_locator_mismatch))

        docx_reference_missing = selected_framework("docx")
        docx_reference_missing["claim_consumption_policy"]["figure_bindings"][0][
            "carrier_locator"
        ].pop("body_reference")
        cases.append(("docx reference missing", docx_reference_missing))

        latex_reference_forbidden = selected_framework("latex")
        latex_reference_forbidden["claim_consumption_policy"]["figure_bindings"][0][
            "carrier_locator"
        ]["body_reference"] = "See Figure 1."
        cases.append(("latex reference forbidden", latex_reference_forbidden))

        for label, item in cases:
            with self.subTest(label=label):
                self.assertTrue(
                    state_validator._validate_claim_consumption_policy(item), item
                )

    def test_every_retired_policy_is_rejected_for_both_carriers(self):
        pairs = (
            ("1.0.0", "observe"),
            ("1.1.0", "propagate"),
            ("1.2.0", "enforce_latex_text"),
            ("1.3.0", "enforce_latex_text_and_figure_chain"),
            ("1.4.0", "enforce_latex_text_and_figure_chain"),
            ("1.5.0", "enforce_selected_paper_claim_chain"),
        )
        for version, mode in pairs:
            for carrier in ("latex", "docx"):
                with self.subTest(version=version, carrier=carrier):
                    item = selected_framework(carrier)
                    item["claim_consumption_policy"].update(protocol_version=version, mode=mode)
                    issues = state_validator._validate_claim_consumption_policy(item)
                    self.assertTrue(any("2.0.0" in issue for issue in issues), issues)

    def test_unregistered_paper_keeps_pre_writing_reference_behavior(self):
        old = framework()
        old.pop("claim_consumption_policy")
        old["paper_fragments"][0]["depends_on"] = ["claim:legacy_unchecked"]
        self.assertEqual(state_validator._validate_claim_consumption_policy(old), [])
        self.assertEqual(state_validator._validate_paper_fragments(old)[0], [])

    def test_relation_validator_rejects_malformed_or_mismatched_policy(self):
        base = framework()
        for policy in (None, {}, {"mode": "observe"},
                       {**base["claim_consumption_policy"], "mode": "propagate"},
                       {**base["claim_consumption_policy"], "protocol_version": "1.1.0"},
                       {**base["claim_consumption_policy"], "protocol_version": "1.2.0"},
                       {**base["claim_consumption_policy"], "mode": "enforce_latex_text"},
                       {**base["claim_consumption_policy"], "mode": "other"},
                       {**base["claim_consumption_policy"], "mode": None}):
            with self.subTest(policy=policy):
                changed = deepcopy(base)
                changed["claim_consumption_policy"] = policy
                self.assertTrue(state_validator._validate_claim_consumption_policy(changed))
        good = deepcopy(base)
        self.assertEqual(state_validator._validate_claim_consumption_policy(good), [])

    def test_opt_in_references_and_claim_ids_must_be_unique_and_known(self):
        good = framework()
        self.assertEqual(state_validator._validate_claim_consumption_policy(good), [])
        duplicate = deepcopy(good)
        duplicate["claim_evidence"]["claims"].append(deepcopy(duplicate["claim_evidence"]["claims"][0]))
        self.assertTrue(any("duplicate claim IDs" in issue for issue in
                            state_validator._validate_claim_consumption_policy(duplicate)))
        duplicate = deepcopy(good)
        duplicate["claim_consumption_policy"]["required_consumptions"].append(
            {"claim_id": "gain_claim", "fragment_kinds": ["title_claim"]})
        self.assertTrue(any("duplicate claim obligations" in issue for issue in
                            state_validator._validate_claim_consumption_policy(duplicate)))
        missing = deepcopy(good)
        missing["paper_fragments"][0]["depends_on"] = ["claim:unknown"]
        self.assertTrue(any("unknown claim" in issue for issue in
                            state_validator._validate_claim_consumption_policy(missing)))
        missing = deepcopy(good)
        missing["claim_consumption_policy"]["required_consumptions"][0]["claim_id"] = "unknown"
        self.assertTrue(any("unknown claim" in issue for issue in
                            state_validator._validate_claim_consumption_policy(missing)))

    def test_question_scope_conflict_and_global_fragment(self):
        good = framework()
        good["paper_fragments"][0]["scope"] = "global"
        self.assertEqual(state_validator._validate_claim_consumption_policy(good), [])
        bad = deepcopy(good)
        bad["paper_fragments"][1]["scope"] = "Q2"
        self.assertTrue(any("scope Q2 conflicts with claim gain_claim scope Q1" in issue for issue in
                            state_validator._validate_claim_consumption_policy(bad)))

    def test_bad_fragment_graph_and_resource_budget_are_rejected(self):
        bad = framework()
        bad["paper_fragments"][0]["depends_on"].append("paper.result.q1")
        bad["paper_fragments"][1]["depends_on"].append("paper.abstract.q1")
        self.assertTrue(any("cycle" in issue for issue in
                            state_validator._validate_claim_consumption_policy(bad)))
        bad = framework()
        bad["paper_fragments"] *= 257
        self.assertTrue(any("fragment budget" in issue for issue in
                            state_validator._validate_claim_consumption_policy(bad)))

    def test_maximum_allowed_acyclic_fragment_chain_is_safe(self):
        item = framework()
        item["paper_fragments"] = [
            {"id": f"paper.f{index:03d}", "kind": "question_result_text", "scope": "Q1",
             "depends_on": [f"paper.f{index + 1:03d}" if index < 511 else "claim:gain_claim"],
             "anchor": "result", "source_file": "final_latex/main.tex", "status": "current"}
            for index in range(512)
        ]
        self.assertEqual(state_validator._validate_claim_consumption_policy(item), [])

    def test_current_project_validator_requires_current_policy_when_declared(self):
        state = yaml.safe_load((ROOT / "state/project_state.example.yaml").read_text(encoding="utf-8"))
        paper = framework()
        state["paper_framework"].update(paper)
        self.assertEqual(state_validator.validate_state_payload(state, project_root=ROOT), [])
        state["paper_framework"]["paper_fragments"][0]["depends_on"] = ["claim:unknown"]
        issues = state_validator.validate_state_payload(state, project_root=ROOT)
        self.assertTrue(any("references unknown claim" in issue for issue in issues), issues)
        state["paper_framework"].pop("claim_consumption_policy")
        self.assertEqual(state_validator.validate_state_payload(state, project_root=ROOT), [])

    def test_contract_keeps_original_authorities_and_limits_gates_to_explicit_scope(self):
        contract = yaml.safe_load((ROOT / "core/claim_consumption_contract.yaml").read_text(encoding="utf-8"))
        self.assertEqual(contract["version"], "2.0.0")
        self.assertEqual(contract["authority"]["numerical_qualification"], "core/claim_evidence_contract.yaml")
        self.assertEqual(contract["authority"]["claim_strength"],
                         "core/writing_reasoning_contract.yaml#claim_strength_calibration")
        activation = contract["activation"]
        self.assertNotIn("supported_policies", activation)
        self.assertEqual(activation["current"]["project_format"], "2.0.0")
        self.assertEqual(activation["current"]["record_format"], "2.0.0")
        self.assertEqual(activation["invalid_policy"], "blocked_including_legacy_version_or_any_mode_key")
        self.assertTrue(activation["audit_route_read_only"])
        self.assertEqual(contract["activation"]["project_writer"],
                         "existing_project_transaction_only")
        self.assertEqual(contract["activation"]["automatic_existing_gate_insertion"],
                         "explicit_selected_carrier_or_submission_scope")
        formal = contract["formal_selected_paper_gate"]
        self.assertEqual(formal["activation"],
                         "current_project_and_policy_in_explicit_selected_carrier_or_submission_scope")
        self.assertEqual(formal["read_only_entrypoint"], "scripts/claim_consumption.py#formal_paper_gate")
        self.assertEqual(formal["explicit_arguments"], "paper_format_and_tex_main_must_match_selected_source")
        self.assertEqual(formal["statuses"], ["passed", "failed"])
        self.assertEqual(formal["required_chain"],
                         "current_B1_claims_fragment_coverage_wording_tables_and_original_approved_Figure_bundle")
        self.assertEqual(formal["no_result_figures"], "figure_bindings_may_be_absent_or_empty")
        self.assertEqual(formal["source_binding"],
                         "project_and_skill_read_sets_rechecked_under_existing_project_lock")
        self.assertEqual(formal["read_set"],
                         "capture_first_reads_and_absence_then_recheck_bytes_and_scoped_Figure_discovery_before_return")
        self.assertEqual(formal["passing_sync"],
                         "preserve_State_and_Framework_bytes_write_only_sync_report_under_project_lock")
        self.assertEqual(formal["changed_candidate_sync"],
                         "fail_formal_qualification_and_keep_existing_safe_stale_transaction")
        self.assertEqual(formal["later_formal_proof"],
                         "audit_v2_and_compile_v5_bind_exact_source_images_recorder_logs_and_PDF")
        self.assertEqual(formal["human_semantic_coverage"], "not_assessed")
        propagation = contract["stale_propagation"]
        self.assertEqual(propagation["activation"],
                         "current_policy_in_explicit_project_transaction")
        self.assertEqual(propagation["seed_edges"], "claim:<id> dependencies of paper_fragments")
        self.assertEqual(propagation["transitive_edges"], "paper_fragment_ID_dependencies")
        self.assertEqual(propagation["merge"], "union_with_existing_question_and_artifact_stale")
        self.assertEqual(propagation["status_change"], "current_to_stale_only_never_clear_stale")
        self.assertEqual(propagation["persistence"],
                         "State_and_Framework_fragment_rows_in_one_existing_project_transaction")
        self.assertEqual(propagation["audit_route"], "report_only")
        manifest = yaml.safe_load(
            (ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8")
        )
        sync_rules = " ".join(manifest["utility_gates"]["project_sync"]["rules"])
        package_rules = " ".join(
            manifest["utility_gates"]["submission_package_validation"]["rules"]
        )
        self.assertIn("core/claim_consumption_contract.yaml#formal_selected_paper_gate", sync_rules)
        self.assertIn("paper_source", sync_rules)
        self.assertIn("core/claim_consumption_contract.yaml", package_rules)
        self.assertIn("DOCX", package_rules)


if __name__ == "__main__":
    unittest.main()
