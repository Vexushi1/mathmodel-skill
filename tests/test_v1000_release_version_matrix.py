from pathlib import Path
import json
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


def load(relative):
    path = ROOT / relative
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)


class V1100ReleaseVersionMatrixTests(unittest.TestCase):
    def test_current_skill_carriers_and_single_backend_cli(self):
        bootstrap = load("core/bootstrap.yaml")
        self.assertEqual(str(bootstrap["skill_version"]), "11.6.4")
        plugin = load(".codex-plugin/plugin.json")
        self.assertEqual(plugin["version"], "11.6.4")
        self.assertIn("one project-wide Python/MATLAB numerical backend", plugin["description"])
        self.assertEqual(bootstrap["startup_contract"]["activation"]["candidate_selector"], "v11_full_read")
        instructions = (ROOT / "PROJECT_INSTRUCTIONS.md").read_text(encoding="utf-8")
        self.assertIn("未指定时使用 v11.6.4", instructions)
        self.assertIn("未指定时用 v11.6.4", instructions)
        self.assertIn("v11_full_read", instructions)
        for relative in (
            "core/workflow_router.yaml", "core/module_manifest.yaml",
            "core/output_contract.yaml", "core/writing_runtime_contract.yaml",
            "config/prose_audit_patterns.yaml",
        ):
            with self.subTest(relative=relative):
                self.assertEqual(str(load(relative)["version"]), "11.6.4")
        self.assertEqual(
            bootstrap["entrypoints"]["project_solver_backend"],
            "python scripts/project_solver_backend.py",
        )
        self.assertEqual(
            sum("project_solver_backend.py" in value for value in bootstrap["entrypoints"].values()), 1
        )
        root_skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(root_skill, (ROOT / "skills/mathmodel-skill/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("version: 11.6.4", root_skill)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(readme.startswith("# mathmodel-skill v11.6.4"))
        self.assertEqual(readme.splitlines()[0], "# mathmodel-skill v11.6.4")
        self.assertTrue(changelog.startswith("# Changelog\n\n## 11.6.4\n"))
        self.assertTrue((ROOT / "core/hsk_core_policy.md").read_text(encoding="utf-8").startswith("# HSK Core Policy v11.6.4"))

    def test_independent_protocol_versions_are_not_skill_versions(self):
        bootstrap = load("core/bootstrap.yaml")
        execution = load("core/user_execution_contract.yaml")
        self.assertEqual(bootstrap["bootstrap_schema_version"], "1.1.0")
        self.assertEqual(load("core/project_state.schema.yaml")["version"], "8.16.0")
        self.assertEqual(load("core/review_receipt_contract.yaml")["version"], "1.0.0")
        self.assertEqual(load("core/review_receipt_consumption_contract.yaml")["version"], "1.0.0")
        case_schema = load("knowledge/case_memory/schema.yaml")
        self.assertEqual(case_schema["version"], "1.0.0")
        self.assertEqual(case_schema["introduced_in_skill_version"], "10.16.0")
        self.assertEqual(load("core/case_memory_retrieval_contract.yaml")["version"], "1.0.0")
        self.assertEqual(load("core/literature_research_contract.yaml")["version"], "1.3.0")
        self.assertEqual(execution["version"], "3.3.0")
        self.assertEqual(load("core/runtime_assurance_contract.yaml")["version"], "2.5.0")
        self.assertEqual(load("core/state_transition_contract.yaml")["version"], "1.7.0")
        self.assertEqual(load("core/claim_consumption_contract.yaml")["version"], "1.8.0")
        self.assertEqual(load("core/writing_reasoning_contract.yaml")["schema_version"], "1.11.0")
        self.assertEqual(load("core/workbook_schema.yaml")["schema_version"], "2.4.0")
        self.assertEqual(load("core/model_approval_contract.yaml")["version"], "1.4.0")
        self.assertEqual(execution["code_bundle"]["protocol_version"], "1.1.0")
        self.assertEqual(execution["code_delivery"]["run_receipt_protocol"]["current_version_by_stage"],
                         {"preprocessing": "1.0.0", "primary": "1.1.0", "analysis": "1.1.0"})
        self.assertEqual(execution["code_delivery"]["primary_quality_protocol_version"], "1.0.0")
        self.assertEqual(load("core/output_contract.yaml")["model_paper_framework"]["current_template_version"],
                         "v0.8-project-memory")

    def test_renewed_applicability_preserves_each_lower_bound(self):
        governance = (ROOT / "SKILL_CHANGE_GOVERNANCE.md").read_text(encoding="utf-8")
        metadata = yaml.safe_load(governance.split("---", 2)[1])
        self.assertEqual(metadata["governance_version"], "1.0.9")
        self.assertEqual(metadata["applies_to_skill"], ">=6.3.0,<12.0.0")
        expected = {
            "core/runtime_assurance_contract.yaml": ">=10.0.0,<12.0.0",
            "core/user_execution_contract.yaml": ">=10.0.0,<12.0.0",
            "core/task_taxonomy.yaml": ">=6.3.1,<12.0.0",
            "core/workbook_schema.yaml": ">=6.3.2,<12.0.0",
            "core/global_preprocessing_contract.yaml": ">=7.4.2,<12.0.0",
            "core/code_quality_contract.yaml": ">=7.4.2,<12.0.0",
            "assets/figure_assets.yaml": ">=7.4.2,<12.0.0",
            "core/numerical_verification_contract.yaml": ">=7.14.0,<12.0.0",
        }
        for relative, compatibility in expected.items():
            with self.subTest(relative=relative):
                self.assertEqual(load(relative)["skill_compatibility"], compatibility)

    def test_active_solver_mapping_is_bilingual_and_python_lists_are_legacy_projections(self):
        output = load("core/output_contract.yaml")["per_question"]
        execution = load("core/user_execution_contract.yaml")["code_delivery"]
        self.assertEqual(output["solver_scripts"], {
            "python": {"primary": "问题{中文序号}求解.py", "result_analysis": "问题{中文序号}结果深化分析.py"},
            "matlab": {"primary": "q{阿拉伯序号}_solver.m", "result_analysis": "q{阿拉伯序号}_analysis.m"},
        })
        self.assertEqual(execution["stage_scripts_authority"], "core/output_contract.yaml#per_question.solver_scripts")
        self.assertEqual(output["python_scripts"], output["solver_scripts"]["python"])
        self.assertEqual(output["base_default_files"][0], output["solver_scripts"]["python"]["primary"])
        self.assertEqual(output["analysis_required_additional_files"][0],
                         output["solver_scripts"]["python"]["result_analysis"])

    def test_readme_routes_current_work_and_preserves_historical_sources(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        headings = ("## 最短启动", "## 项目数值职责", "## 唯一 Authority 导航",
                    "## 仓库维护验收", "## 兼容与历史")
        self.assertEqual([readme.index(heading) for heading in headings],
                         sorted(readme.index(heading) for heading in headings))
        self.assertNotRegex(readme, r"(?m)^## v[789]\.")
        for authority in ("modules/05_writing/paper_writing_protocol.md",
                          "modules/05_writing/latex.md", "core/writing_reasoning_contract.yaml",
                          "core/output_contract.yaml#per_question.solver_scripts"):
            self.assertIn(authority, readme)
        for target in (
            "docs/figure_technique_and_handoff_refactor_plan.md",
            "docs/repository_audit_and_handoff_refactor_plan.md",
            "docs/v840_author_reasoning_evaluation.md",
            "docs/v860_model_construction_solution_rationale_evaluation.md",
            "docs/v870_question_writing_capability_preflight_evaluation.md",
            "templates/figure/figure_enhancement_patterns.md#12-按数据结构选择的绘图技巧",
            "templates/matlab/README.md",
        ):
            with self.subTest(target=target):
                self.assertIn(f"]({target})", readme)


if __name__ == "__main__":
    unittest.main()
