"""Test author reasoning, chapter structure, template use and the four fixed mathematical cases."""
import itertools
from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "modules/05_writing/paper_writing_protocol.md"
EXAMPLES = "modules/05_writing/references/model_solution_reasoning_examples.md"
RATIONALE_EXAMPLES = "modules/05_writing/references/model_construction_solution_rationale_examples.md"
AUTHORITY = PROTOCOL + "#7.3-作者视角与建模解释"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class WritingReasoningScopeTests(unittest.TestCase):
    def test_protocol_has_unique_headings_for_the_writing_stages(self):
        headings = [line for line in read(PROTOCOL).splitlines() if line.startswith("## ")]
        for heading in (
            "4. Local Narrative Chain", "5A. Cross-File Chapter Handoff", "6. 前置章节内容",
            "10. 结果与验证的分层", "14. 摘要",
        ):
            with self.subTest(heading=heading):
                self.assertEqual(headings.count("## " + heading), 1)

    def test_cumcm_template_and_manifest_define_the_writing_structure(self):
        main = read("templates/latex/cumcm/hsk/hsk_main.tex")
        active_main = "\n".join(line.split("%", 1)[0] for line in main.splitlines())
        self.assertIn(r"\documentclass[withoutpreface]{cumcmthesis}", active_main)
        self.assertIn(r"\input{sections/10_ai_tool_statement}", active_main)
        self.assertIn(r"\input{appendices/appendices}", active_main)

        manifest = yaml.safe_load(read("templates/latex/cumcm/hsk/template_manifest.yaml"))
        self.assertEqual(manifest["schema_version"], "1.0.0")
        self.assertEqual(manifest["template_id"], "hsk_cumcm_v8")
        question = manifest["cumcm_question_section"]
        self.assertEqual(question["title_pattern"], "问题{N}模型建立及求解")
        self.assertTrue(question["title_locked"])
        self.assertEqual(question["internal_structure"], "adaptive")
        self.assertEqual(question["functional_slots"], ["model", "solve", "result", "validate"])
        rendering = manifest["core_model_summary_rendering"]
        self.assertFalse(rendering["independent_named_subsection_default"])
        self.assertTrue(rendering["simple_problem_anti_bloat"])
        fixed = manifest["fixed_template_checks"]
        self.assertTrue(fixed["objective_before_constraints"])
        self.assertTrue(fixed["objective_outside_constraint_brace"])
        self.assertFalse(fixed["runtime_semantic_authority"])

    def test_v85_author_reasoning_voice_semantics_remain_pinned(self):
        contract = yaml.safe_load(read("core/writing_reasoning_contract.yaml"))
        self.assertEqual(contract["schema_version"], "1.11.0")
        trace = contract["prose_style"]["human_reasoning_trace"]
        self.assertEqual(trace["prose_authority"], AUTHORITY)
        self.assertEqual(
            trace["speech_acts"],
            [
                "observation", "open_question", "inquiry", "judgment", "choice",
                "reduction", "introduction", "derivation", "interpretation",
                "validation", "qualification",
            ],
        )
        self.assertEqual(
            trace["question_closure"]["allowed_outcomes"],
            [
                "answered_by_downstream_operation",
                "explicitly_deferred_to_named_validation",
                "retained_as_unverified_hypothesis",
            ],
        )
        self.assertEqual(trace["subject_roles"]["quota"], "none")
        self.assertEqual(
            trace["claim_strength_alignment"]["rule"],
            "prose_claim_strength_must_not_exceed_evidence_strength",
        )
        self.assertNotIn("necessity_tests", trace)
        self.assertNotIn("necessity_rule", trace)
        for item in (
            "pronoun_frequency_target",
            "authorship_inference_from_voice",
            "fabricated_team_consensus",
            "fabricated_trial_and_error_history",
            "rhetorical_question_without_followup",
            "causal_upgrade_from_visual_pattern_only",
            "heuristic_to_global_optimum_upgrade",
            "forced_first_person_in_simple_problem",
            "fixed_phrase_rotation_for_human_impression",
        ):
            self.assertIn(item, trace["prohibit"])

    def test_v86_scope_is_additive_not_a_parallel_authority(self):
        contract = yaml.safe_load(read("core/writing_reasoning_contract.yaml"))
        self.assertIn("model_construction_rationale", contract)
        self.assertIn("precondition_chain", contract["solver_justification"])
        self.assertIn("adaptive_separation", contract["model_establishment_solution_narrative"]["within_question_subsection_architecture"])
        self.assertIn("title_minimality", contract["model_establishment_solution_narrative"]["professional_heading_semantics"])
        self.assertFalse(contract["subsection_granularity"]["hard_count_limit"])
        self.assertFalse(contract["subsection_granularity"]["hard_title_length_limit"])
        for relative in (
            "core/model_construction_rationale_contract.yaml",
            "core/model_applicability_contract.yaml",
            "core/heading_quality_contract.yaml",
            "modules/model_construction_rationale.md",
        ):
            self.assertFalse((ROOT / relative).exists(), relative)

    def test_runtime_keeps_same_stage_topology_and_conditional_examples_only(self):
        runtime = yaml.safe_load(read("core/writing_runtime_contract.yaml"))
        bootstrap = yaml.safe_load(read("core/bootstrap.yaml"))
        self.assertEqual(runtime["version"], bootstrap["skill_version"])
        progressive = runtime["template_first_progressive_authoring"]
        stage_ids = [stage["id"] for stage in progressive["stages"]]
        self.assertEqual(
            stage_ids,
            [
                "template_inspection",
                "problem_restatement",
                "problem_analysis",
                "assumptions_symbols_and_preparation",
                "question_model_solution_result_validation",
                "evaluation_references_conclusion_appendix",
                "abstract_title_and_keywords",
                "draft_semantic_review",
                "ai_cleanup",
                "latex_assembly_audit_and_compile",
                "final_review_and_delivery",
            ],
        )
        stages = {stage["id"]: stage for stage in progressive["stages"]}
        assembly_commands = stages["latex_assembly_audit_and_compile"]["run_now"]
        self.assertEqual(assembly_commands, ["scripts/validate_template_manifest.py", "scripts/render_paper.py"])
        adapter = read("modules/05_writing/latex.md")
        command_section = adapter.split("\n## 7. 审计与编译\n", 1)[1].split("\n## ", 1)[0]
        documented = [line.split()[1] for line in command_section.splitlines() if line.startswith("python ")]
        self.assertEqual(documented, assembly_commands)
        conditional = stages["question_model_solution_result_validation"]["conditional_reads_before_relevant_passage"]
        self.assertEqual(conditional["reasoning_example"]["read"], [EXAMPLES])
        self.assertEqual(conditional["model_construction_solution_example"]["read"], [RATIONALE_EXAMPLES])
        for example in (EXAMPLES, RATIONALE_EXAMPLES):
            self.assertTrue((ROOT / example).is_file())
            self.assertNotIn(example, progressive["initial_read_order"])
            self.assertNotIn(example, runtime["ordinary_writing_resource_order"])
            for stage in progressive["stages"]:
                self.assertNotIn(example, stage.get("read_now", []))


class FixedWritingTrialFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = yaml.safe_load(read("tests/fixtures/writing_reasoning_cases.yaml"))
        cls.facts = {case["id"]: case["facts"] for case in data["cases"]}
        assert len(cls.facts) == len(data["cases"]) == 4

    def test_heat_balance_and_physical_interval(self):
        f = self.facts["direct_mixing"]
        cold_heat = f["cold_mass_kg"] * (f["target_temperature_c"] - f["cold_temperature_c"])
        hot_drop = f["hot_temperature_c"] - f["target_temperature_c"]
        self.assertGreater(hot_drop, 0)
        self.assertGreater(cold_heat, 0)
        self.assertEqual(cold_heat / hot_drop, f["result_mass_kg"])

    def test_full_integer_candidate_domain_and_unique_solution(self):
        f = self.facts["integer_supply"]
        candidates = list(itertools.product(range(f["batch_capacity_each_period"] + 1), repeat=2))
        self.assertEqual(len(candidates), 9)
        feasible = [x for x in candidates if all(
            f["batch_size"] * batch >= demand for batch, demand in zip(x, f["demand"])
        )]
        self.assertEqual(len(feasible), f["feasible_candidate_count"])
        self.assertEqual(feasible, [tuple(f["result_batches"])])
        self.assertEqual([f["batch_size"] * x for x in feasible[0]], f["result_supply"])
        self.assertEqual(sum(x * c for x, c in zip(feasible[0], f["cost_per_batch"])), f["result_cost"])

    def test_training_fit_and_local_holdout_error(self):
        f = self.facts["linear_prediction"]
        self.assertEqual([2 * t + 1 for t in f["training_t"]], f["training_y"])
        self.assertTrue(set(f["training_t"]).isdisjoint(f["test_t"]))
        pred = [2 * t + 1 for t in f["test_t"]]
        self.assertEqual(pred, f["test_prediction"])
        residual = [y - p for y, p in zip(f["test_y"], pred)]
        self.assertEqual(residual, f["test_residual"])
        self.assertEqual(sum(map(abs, residual)) / len(residual), f["test_mae"])
        i = max(range(len(residual)), key=lambda j: abs(residual[j]))
        self.assertEqual(f["test_t"][i], f["largest_error_t"])
        self.assertEqual(abs(residual[i]), f["largest_absolute_error"])

    def test_declared_inverse_trace_and_position_tolerance(self):
        facts = self.facts["monotone_inverse"]
        a, b = facts["domain"]
        f = lambda x: x * x + 2 * x
        self.assertLess(f(a), facts["target"])
        self.assertGreater(f(b), facts["target"])
        self.assertGreater(2 * a + 2, 0)
        m = (a + b) / 2
        self.assertEqual(m, 1)
        self.assertEqual(f(m), facts["target"])
        self.assertLess((b - a) / (2 ** 22), 1e-6)
        self.assertLess(21 + 1, 30)


if __name__ == "__main__":
    unittest.main()
