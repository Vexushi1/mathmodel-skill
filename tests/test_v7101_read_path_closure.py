from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class TestV7101ReadPathClosure(unittest.TestCase):
    def test_patch_release_carriers_match_bootstrap(self) -> None:
        version = str(yaml.safe_load(read("core/bootstrap.yaml"))["skill_version"])
        self.assertIn(f"version: {version}", read("SKILL.md"))
        self.assertIn(f"version: {version}", read("skills/mathmodel-skill/SKILL.md"))
        self.assertEqual(json.loads(read(".codex-plugin/plugin.json"))["version"], version)
        self.assertTrue(read("README.md").startswith(f"# mathmodel-skill v{version}"))
        self.assertIn(f"## {version}", read("CHANGELOG.md"))
        self.assertIn(f"# HSK Core Policy v{version}", read("core/hsk_core_policy.md"))
        for relative in ("core/workflow_router.yaml", "core/module_manifest.yaml", "core/output_contract.yaml"):
            self.assertEqual(str(yaml.safe_load(read(relative))["version"]), version, relative)

    def test_resolver_returned_pre_delivery_gates_are_complete_consumer_contract(self) -> None:
        bootstrap = yaml.safe_load(read("core/bootstrap.yaml"))
        self.assertTrue(any("all pre_delivery_gates in resolver order" in rule
                            for rule in bootstrap["hard_invariants"]))
        host = yaml.safe_load(read("agents/openai.yaml"))["interface"]["default_prompt"]
        for entry in (host, read("AGENTS.md"), read("PROJECT_INSTRUCTIONS.md"), read("SKILL.md")):
            self.assertIn("pre_delivery_gates", entry)
            self.assertIn("core/bootstrap.yaml", entry)
        self.assertIn("完整且有序的执行序列", read("RUNTIME_ROUTER.md"))

    def test_terminal_docs_reach_validated_package_after_generation(self) -> None:
        for relative in ("SKILL.md", "skills/mathmodel-skill/SKILL.md", "RUNTIME_ROUTER.md"):
            text = read(relative)
            self.assertIn("core/bootstrap.yaml", text, relative)
            self.assertIn("pre_delivery_gates", text, relative)
        command = yaml.safe_load(read("core/bootstrap.yaml"))["entrypoints"]["validate_submission_package"]
        self.assertTrue((ROOT / command.split()[1]).is_file())
        runtime = read("RUNTIME_ROUTER.md")
        self.assertLess(runtime.index("review_delivery"), runtime.index("生成 official / reproducibility submission package"))
        self.assertLess(runtime.index("生成 official / reproducibility submission package"), runtime.index("validated_submission_package"))

    def test_delivery_tool_navigation_is_complete(self) -> None:
        expected = (
            "scripts/latex_delivery.py",
            "scripts/render_paper.py",
            "scripts/hsk_pack_submission.py",
            "scripts/validate_submission_package.py",
        )
        repository_index = read("REPOSITORY_INDEX.md")
        scripts_readme = read("scripts/README.md")
        for token in expected:
            self.assertIn(token, repository_index, token)
            self.assertIn(token.removeprefix("scripts/"), scripts_readme, token)

    def test_model_approval_read_path_is_closed(self) -> None:
        project = read("PROJECT_INSTRUCTIONS.md")
        runtime = read("RUNTIME_ROUTER.md")
        repository_index = read("REPOSITORY_INDEX.md")
        scripts_readme = read("scripts/README.md")
        readme = read("README.md")

        for token in ("proposed_model_spec", "Model Reviewer", "Devil's Advocate", "awaiting_model_approval", "locked_model_spec"):
            self.assertIn(token, project, token)
            self.assertIn(token, runtime, token)
        workflows = re.findall(
            r"^## 概念上的完整工作流\n(.*?)(?=^## |\Z)", runtime, re.MULTILINE | re.DOTALL,
        )
        self.assertEqual(len(workflows), 1)
        workflow = workflows[0]
        self.assertLess(workflow.index("proposed_model_spec"), workflow.index("Model Reviewer"))
        self.assertLess(workflow.index("Model Reviewer"), workflow.index("Devil's Advocate"))
        self.assertLess(workflow.index("Devil's Advocate"), workflow.index("awaiting_model_approval"))
        self.assertLess(workflow.index("awaiting_model_approval"), workflow.index("locked_model_spec"))
        self.assertLess(workflow.index("locked_model_spec"), workflow.index("solve_validate"))

        self.assertIn("core/model_approval_contract.yaml", repository_index)
        self.assertIn("scripts/validate_model_approval.py", repository_index)
        self.assertIn("validate_model_approval.py", scripts_readme)
        self.assertIn("core/bootstrap.yaml", readme)
        authorities = yaml.safe_load(read("core/bootstrap.yaml"))["authoritative_sources"]
        approval = yaml.safe_load(read(authorities["model_approval"]))
        self.assertEqual(approval["model_challenge"]["principle"], "independent_two_pass_review")
        self.assertEqual(approval["states"]["pause_state"], "awaiting_model_approval")
        self.assertEqual(approval["lock_semantics"]["after_approval"], "locked_model_spec")

    def test_project_state_example_waits_for_explicit_model_approval(self) -> None:
        example = yaml.safe_load(read("state/project_state.example.yaml"))
        q1 = example["subproblems"]["Q1"]
        self.assertEqual(q1["model_challenge_status"], "passed")
        self.assertEqual(q1["human_model_approval_status"], "pending")
        self.assertNotIn("approved_semantic_revision", q1)
        self.assertNotIn("approved_semantic_identity_hash", q1)
        self.assertNotIn("approved_semantic_hash", q1)
        self.assertEqual(example["next_gate"]["module"], "model_design")
        self.assertIn("awaiting_model_approval", example["next_gate"]["condition"])
        self.assertIn("locked_model_spec", example["next_gate"]["condition"])

    def test_result_manifest_uses_internal_metadata(self) -> None:
        text = read("templates/review/result_manifest.yaml")
        self.assertIn("项目级 internal_metadata/", text)
        self.assertNotIn("项目级 metadata/", text)
        scope = "用户明确要求完整复现包时"
        for source in (text, read("packs/artifact/full_submission.md")):
            self.assertIn(scope, source)
        manifest = yaml.safe_load(text)
        row = manifest["outputs"]["问题一"]
        self.assertIsNone(manifest["project"]["framework_sync_status"])
        self.assertIsNone(row["result_summary_status"])
        self.assertIsNone(row["solution_workbook"])
        self.assertIsNone(row["result_analysis_workbook"])
        self.assertEqual(row["figure_sources"], [])
        self.assertFalse(row["final"])

    def test_lint_backend_derives_release_version_from_bootstrap(self) -> None:
        text = read("scripts/lint_skill_checks.py")
        self.assertIn('ROOT / "core/bootstrap.yaml"', text)
        self.assertIn('["skill_version"]', text)
        self.assertIsNone(re.search(r'^PACKAGE_VERSION\s*=\s*["\']\d', text, re.MULTILINE))

    def test_router_semantics_are_not_rewritten(self) -> None:
        router_text = read("core/workflow_router.yaml")
        router = yaml.safe_load(router_text)
        version = str(yaml.safe_load(read("core/bootstrap.yaml"))["skill_version"])
        self.assertIn("submission_package_validation", router_text)
        self.assertEqual(str(router["version"]), version)


if __name__ == "__main__":
    unittest.main()
