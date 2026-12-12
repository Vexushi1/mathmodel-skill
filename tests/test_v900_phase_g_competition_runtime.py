"""Current resolver behavior for shared LaTeX writing, carrier boundaries and source failure."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import resolve_runtime as runtime
from read_stage import checkout_commit, extract
from rule_corpus import build_corpus

MANIFEST = "templates/latex/cumcm/hsk/template_manifest.yaml"
ENTRY = "templates/latex/cumcm/hsk/hsk_main.tex"
REASONING = "core/writing_reasoning_contract.yaml"


class PhaseGCompetitionRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = yaml.safe_load((ROOT / "config/competition_profiles.yaml").read_bytes())
        cls.contract = yaml.safe_load((ROOT / "core/writing_runtime_contract.yaml").read_bytes())

    def test_contests_share_resources_while_their_language_and_pack_follow_identity(self):
        cases = (("国赛", "cumcm", "zh-CN"), ("cumcm", "cumcm", "zh-CN"), ("CUMCM", "cumcm", "zh-CN"),
                 ("MCM", "mcm_icm", "en"), ("ICM", "mcm_icm", "en"), ("电工杯", "diangong", "zh-CN"),
                 ("认证杯", "certification_cup", "zh-CN"), ("certification cup", "certification_cup", "zh-CN"),
                 ("Synthetic Contest", None, "zh-CN"), (None, None, "zh-CN"))
        for token, profile, language in cases:
            with self.subTest(token=token):
                plan = runtime.resolve_runtime("latex", competition=token)
                template = plan["paper_template"]
                self.assertEqual(plan["competition"], token)
                self.assertEqual((template["competition"], template["contest_profile"], template["language"]),
                                 (token, profile, language))
                self.assertEqual((template["manifest"], template["entrypoint"]), (MANIFEST, ENTRY))
                self.assertIn(f"packs/competition/{profile or 'auto'}.md", plan["packs"])
                for resource in (MANIFEST, ENTRY):
                    self.assertEqual(plan["load_order"].count(resource), 1)
                    self.assertIn(resource, plan["templates"])
                writing = plan["writing_runtime"]
                self.assertEqual(writing["competition"], "CUMCM" if profile == "cumcm" else token)
                if profile == "cumcm":
                    self.assertEqual(writing["mode"], "compact")
                    self.assertFalse(writing["full_reasoning_authority_preloaded"])
                    self.assertNotIn(REASONING, plan["load_order"])
                else:
                    self.assertEqual(writing["mode"], "full_authority")
                    self.assertTrue(writing["full_reasoning_authority_preloaded"])
                    self.assertIn(REASONING, plan["load_order"])
                    rows = [r for r in plan["reading_plan"]["read_now"] if r["path"] == REASONING]
                    raw = (ROOT / REASONING).read_bytes()
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0]["ranges"], [[1, len(raw.decode("utf-8").splitlines())]])
                    self.assertEqual(rows[0]["planned_bytes"], len(raw))
                self.assertEqual(writing["full_reasoning_authority_fallback"], REASONING)
                self.assertEqual(writing["fallback_triggers"],
                                 self.contract["semantic_capabilities"]["load_full_reasoning_authority_when_any"])
                stages = self.contract["template_first_progressive_authoring"]
                self.assertEqual(writing["authoring_sequence"], stages["stages"])
                self.assertEqual(writing["initial_read_order"], stages["initial_read_order"])

    def test_opening_supplies_writing_rules_and_a_dispute_reads_the_full_reasoning_source(self):
        manifest, volumes = build_corpus(ROOT)
        writing_path = "modules/05_writing/paper_writing_protocol.md"
        rows = {row["path"]: row for row in manifest["sources"]}
        self.assertNotIn(REASONING, rows)
        raw = (ROOT / writing_path).read_bytes()
        cursor = 0
        for part in rows[writing_path]["parts"]:
            self.assertEqual(part["start"], cursor)
            content = volumes[part["volume"]][part["volume_start"]:part["volume_end"]]
            self.assertEqual(content, raw[cursor:part["end"]])
            cursor = part["end"]
        self.assertEqual(cursor, len(raw))

        commit = checkout_commit(ROOT)
        reasoning = (ROOT / REASONING).read_bytes()
        for contest in ("CUMCM", "MCM"):
            with self.subTest(contest=contest):
                plan = runtime.resolve_runtime("latex", competition=contest)
                args = (plan, ROOT, commit, "writing_stage", REASONING)
                selection = dict(stage_id="question_model_solution_result_validation",
                                 condition="complex_semantic_dispute", chunk_lines=256)
                first = extract(*args, **selection)
                self.assertEqual(first["resolution"], "exact")
                pieces = [first["returned_chunk"]["text"]]
                for index in range(1, first["chunk_count"]):
                    chunk = extract(*args, chunk_index=index, **selection)
                    pieces.append(chunk["returned_chunk"]["text"])
                self.assertEqual("".join(pieces).encode("utf-8"), reasoning)

    def test_review_and_submission_consume_full_mathematical_authority(self):
        for contest in ("CUMCM", "MCM"):
            for intent in ("review", "full_submission"):
                with self.subTest(intent=intent, contest=contest):
                    plan = runtime.resolve_runtime(intent, competition=contest)
                    self.assertEqual(plan["writing_runtime"]["mode"], "full_authority")
                    self.assertTrue(plan["writing_runtime"]["full_reasoning_authority_preloaded"])
                    self.assertIn(REASONING, plan["load_order"])
                    self.assertIn(MANIFEST, plan["load_order"])
                    gates = [gate["name"] for gate in plan["pre_delivery_gates"]]
                    expected = [] if intent == "review" else [
                        "semantic_governance", "project_sync", "submission_package_validation",
                    ]
                    self.assertEqual(gates, expected)

    def test_nonwriting_and_word_routes_preserve_their_own_carriers(self):
        for intent in ("new_problem_design", "docx", "full_workflow"):
            with self.subTest(intent=intent):
                plan = runtime.resolve_runtime(intent, objective="explanation", structures=["physical_mechanism"],
                                               competition="Synthetic Contest")
                self.assertNotIn(MANIFEST, plan["load_order"])
                self.assertNotIn(ENTRY, plan["load_order"])
                self.assertNotIn("paper_template", plan)
                if intent == "docx":
                    self.assertIn(REASONING, plan["load_order"])
                if intent == "full_workflow":
                    self.assertEqual(plan["pause_state"], "awaiting_model_approval")
                    self.assertFalse(plan["task_code_execution_allowed"])

    def test_missing_physical_source_reports_the_gap_and_consumes_full_reasoning(self):
        for key in ("manifest", "entrypoint"):
            synthetic = deepcopy(self.profiles)
            missing = "templates/latex/cumcm/hsk/__missing_for_test__"
            synthetic["default_latex_template"][key] = missing
            for token in ("CUMCM", "MCM", None):
                with self.subTest(key=key, token=token):
                    plan = {"intents": ["full_submission"], "competition": token,
                            "load_order": ["core/hsk_core_policy.md", "modules/05_writing/latex.md", MANIFEST, ENTRY]}
                    runtime._apply_profile_writing_runtime(plan, profiles=synthetic)
                    self.assertEqual(plan["paper_template"]["status"], "missing_source")
                    self.assertIn(missing, plan["paper_template"]["missing"])
                    self.assertIn(REASONING, plan["load_order"])
                    self.assertNotIn("writing_runtime", plan)
                    for path in (missing, MANIFEST, ENTRY):
                        self.assertNotIn(path, plan["load_order"])
                        self.assertNotIn(path, plan["templates"])
                    self.assertEqual(plan["contracts"], [p for p in plan["load_order"] if p.startswith("core/")])

    def test_malformed_default_declaration_fails_for_each_contest(self):
        for field in ("manifest", "entrypoint"):
            for value in (None, ""):
                with self.subTest(field=field, value=value):
                    config = deepcopy(self.profiles)
                    if value is None:
                        del config["default_latex_template"][field]
                    else:
                        config["default_latex_template"][field] = value
                    plan = {"intents": ["latex"], "competition": "MCM", "load_order": ["modules/05_writing/latex.md"]}
                    with self.assertRaisesRegex(ValueError, "default_latex_template"):
                        runtime._apply_profile_writing_runtime(plan, profiles=config)

    def test_profiles_and_writing_authority_are_in_the_fingerprint(self):
        sources = runtime.resolve_runtime("latex", competition="认证杯")["assurance"]["authority_fingerprint"]["sources"]
        names = [row["path"] for row in sources]
        for path in ("config/competition_profiles.yaml", "core/writing_runtime_contract.yaml"):
            self.assertEqual(names.count(path), 1)
            self.assertEqual(len(next(row["sha256"] for row in sources if row["path"] == path)), 64)


if __name__ == "__main__":
    unittest.main()
