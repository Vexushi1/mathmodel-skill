from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class CurrentSkillHealthTests(unittest.TestCase):
    def test_release_carriers_and_skill_entrypoints_match(self):
        bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8")) or {}
        plugin = yaml.safe_load((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8")) or {}
        root_skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        packaged_skill = (ROOT / "skills/mathmodel-skill/SKILL.md").read_text(encoding="utf-8")

        current = str(bootstrap.get("skill_version"))
        self.assertEqual(str(plugin.get("version")), current)
        self.assertEqual(root_skill, packaged_skill)
        self.assertIn(f"version: {current}", root_skill)
        self.assertIn(f"# HSK 数学建模模块化工作流 v{current}", root_skill)
        sources = bootstrap["authoritative_sources"]
        self.assertIn("core/bootstrap.yaml#startup_contract", root_skill)
        for area in ("cumcm_template", "writing_runtime", "writing_reasoning", "figure_evidence", "review_final"):
            self.assertTrue((ROOT / sources[area]).is_file(), area)

    def test_discovery_surfaces_reflect_structure_first_modeling(self):
        plugin = yaml.safe_load((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8")) or {}
        description = str(plugin.get("description", ""))
        for token in (
            "condition-driven structural reduction",
            "problem-driven model selection and structural comparisons",
            "structure-matched solver",
        ):
            self.assertIn(token, description)

        short = str((plugin.get("interface") or {}).get("shortDescription", ""))
        for token in ("条件驱动结构化简", "主模型与结构对照", "结构匹配求解"):
            self.assertIn(token, short)

        agent = yaml.safe_load((ROOT / "agents/openai.yaml").read_text(encoding="utf-8")) or {}
        interface = agent.get("interface") or {}
        agent_short = str(interface.get("short_description", ""))
        for meaning in ("按题目条件简化模型", "核对必要变量和约束", "选主模型与结构对照", "按模型结构选求解方法"):
            self.assertIn(meaning, agent_short)
        prompt = str(interface.get("default_prompt", ""))
        self.assertIn("core/bootstrap.yaml#startup_contract", prompt)
        self.assertIn("core/user_execution_contract.yaml#result_handoff", prompt)
        self.assertEqual(agent["user_execution"], {
            "default_owner": "user", "profile": "full_fidelity", "task_code_execution_allowed": False,
        })
        self.assertNotIn("exact / proven_sufficient / heuristic", prompt)
        self.assertNotIn("Generate full-fidelity Python code for user execution", prompt)

    def test_active_skill_authority_targets_exist(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("core/bootstrap.yaml#startup_contract", skill)
        bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_bytes())
        sources = bootstrap["authoritative_sources"]
        self.assertNotIn("core/project_memory_contract.yaml", sources.values())
        for target in sources.values():
            self.assertTrue((ROOT / target).is_file(), target)
        output = yaml.safe_load((ROOT / sources["output"]).read_bytes())
        self.assertTrue((ROOT / output["model_paper_framework"]["template"]).is_file())

    def test_output_contract_preserves_caption_owned_titles_and_adds_scientific_synthesis(self):
        contract = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8")) or {}
        figure = contract.get("matlab_figure_contract", {})
        writing = contract.get("writing_policy", {})

        current = str(yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8"))["skill_version"])
        self.assertEqual(str(contract.get("version")), current)
        self.assertFalse(figure.get("title_required"))
        self.assertTrue(figure.get("embedded_overall_title_forbidden"))
        self.assertEqual(figure.get("formal_title_owner"), "DOCX_or_LaTeX_caption")
        self.assertEqual(figure.get("single_panel_title"), "none")
        self.assertEqual(figure.get("multi_panel_title"), "panel_labels_only")
        self.assertFalse(figure.get("keep_title_in_export_by_default"))
        self.assertEqual(
            figure.get("preprocessing_source_workbook"),
            "数据预处理/数据预处理结果.xlsx",
        )
        self.assertTrue(figure.get("scientific_synthesis_required_for_core_figures"))
        self.assertTrue(figure.get("basic_form_challenge_required_for_core_figures"))
        self.assertEqual(figure.get("composite_encoding_preference_conditions"),
                         ["real_complementary_information", "readability_gain"])
        self.assertTrue(figure.get("portfolio_scientific_quality_review_required"))
        self.assertIs(figure.get("high_contrast_primary_palette_required"), False)
        self.assertEqual(figure.get("palette_selection"), "explicit_per_figure")
        self.assertIn("default_palette", figure)
        self.assertIsNone(figure["default_palette"])
        self.assertEqual(
            writing.get("optimization_expression_contract"),
            "core/writing_reasoning_contract.yaml#optimization_model_expression",
        )
        self.assertEqual(
            writing.get("claim_strength_contract"),
            "core/writing_reasoning_contract.yaml#claim_strength_calibration",
        )
        self.assertEqual(
            writing.get("model_solution_narrative_contract"),
            "modules/05_writing/paper_writing_protocol.md#解释模型如何建立",
        )

    def test_preprocessing_contract_delegates_figure_style(self):
        text = (ROOT / "core/global_preprocessing_contract.yaml").read_text(encoding="utf-8")
        self.assertIn("完全服从modules/04_figure_evidence.md", text)
        self.assertIn("Python/MATLAB图内不设置整体title/suptitle/sgtitle", text)


if __name__ == "__main__":
    unittest.main()
