from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ROOT_SKILL = ROOT / "SKILL.md"
PACKAGED_SKILL = ROOT / "skills/mathmodel-skill/SKILL.md"
START = "<!-- HSK_RUNTIME_ENTRY_CONTRACT_START -->"
END = "<!-- HSK_RUNTIME_ENTRY_CONTRACT_END -->"


def extract_contract(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        raise AssertionError(f"runtime contract markers invalid: {path}")
    return text.split(START, 1)[1].split(END, 1)[0].strip()


def frontmatter_version(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(text.split("---", 2)[1]) or {}
    version = data.get("metadata", {}).get("version", data.get("version"))
    if version is None:
        raise AssertionError(f"frontmatter version missing: {path}")
    return str(version)


class EntrypointParityTests(unittest.TestCase):
    def test_root_and_packaged_runtime_contracts_are_identical(self):
        self.assertEqual(extract_contract(ROOT_SKILL), extract_contract(PACKAGED_SKILL))

    def test_runtime_contract_delegates_to_single_authority_chain(self):
        block = extract_contract(ROOT_SKILL)
        bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_bytes())
        sources = bootstrap["authoritative_sources"]
        for pointer in ("core/bootstrap.yaml#startup_contract", sources["routing"],
                        sources["global_policy"], bootstrap["startup_contract"]["resolver"]):
            self.assertIn(pointer, block)
        router = yaml.safe_load((ROOT / sources["routing"]).read_bytes())
        self.assertEqual(router["default_load"], [sources["global_policy"]])
        policy = (ROOT / sources["global_policy"]).read_text(encoding="utf-8")
        for area in ("writing_reasoning", "user_execution", "model_approval"):
            self.assertIn(sources[area], policy)
            self.assertTrue((ROOT / sources[area]).is_file())

    def test_host_prompts_delegate_to_the_same_startup_contract(self):
        pointer = "core/bootstrap.yaml#startup_contract"
        host = yaml.safe_load((ROOT / "agents/openai.yaml").read_bytes())
        host_prompt = host["interface"]["default_prompt"]
        agent_instructions = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(pointer, host_prompt)
        self.assertIn(pointer, agent_instructions)
        # These were unconditional opening instructions on their respective
        # hosts. Stage-specific or legacy behavior still has its own scope.
        self.assertNotIn("load only the returned contracts, modules, packs and templates", host_prompt)
        self.assertNotIn("compatibility only; do not preload the whole repository", agent_instructions)
        self.assertNotIn("只加载当前适用资源，不预载整个仓库", extract_contract(ROOT_SKILL))

    def test_new_project_entries_activate_the_pinned_startup_profile(self):
        contract = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_bytes())["startup_contract"]
        selector = contract["activation"]["candidate_selector"]
        web = (ROOT / "PROJECT_INSTRUCTIONS.md").read_text(encoding="utf-8")
        self.assertIn('<a id="web-app-start"></a>', web)
        host = yaml.safe_load((ROOT / "agents/openai.yaml").read_bytes())["interface"]["default_prompt"]
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for entry in (extract_contract(ROOT_SKILL), extract_contract(PACKAGED_SKILL), host, agents):
            self.assertIn(selector, entry)
            self.assertIn("PROJECT_INSTRUCTIONS.md#web-app-start", entry)
        for flag in ("--candidate-startup-event", "--source-commit"):
            self.assertIn(flag, web)
        self.assertEqual(contract["candidate_events"]["new_contest"], "formal")
        self.assertEqual(contract["activation"]["default_profile"], "stage_scoped")

    def test_competition_entries_use_saved_approval_and_actual_result_handoff(self):
        sources = {
            "root": ROOT_SKILL.read_text(encoding="utf-8"),
            "plugin": PACKAGED_SKILL.read_text(encoding="utf-8"),
            "web_app": (ROOT / "PROJECT_INSTRUCTIONS.md").read_text(encoding="utf-8"),
            "host": yaml.safe_load((ROOT / "agents/openai.yaml").read_bytes())["interface"]["default_prompt"],
            "agent": (ROOT / "AGENTS.md").read_text(encoding="utf-8").split("## Repository modification tasks", 1)[0],
        }
        for name, instructions in sources.items():
            with self.subTest(entry=name):
                self.assertIn("core/bootstrap.yaml", instructions)
                self.assertNotIn("validated semantic_identity_hash", instructions)
                self.assertNotIn("current = validated = approved identity", instructions)

        bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_bytes())
        sources = bootstrap["authoritative_sources"]
        handoff = yaml.safe_load((ROOT / sources["user_execution"]).read_bytes())["result_handoff"]
        self.assertEqual(handoff["approval_authority"], sources["model_approval"] + "#human_approval")
        self.assertEqual(set(handoff), {"approval_authority", "read", "check", "record",
                                        "continue", "replacement", "machine_validation"})
        profiles = bootstrap["startup_contract"]["profiles"]
        self.assertEqual(profiles["formal"]["reading"], "full_normative_text")
        self.assertEqual(profiles["recovery"]["reading"], "full_normative_text_and_current_framework")

    def test_all_release_carriers_follow_bootstrap(self):
        current = str(yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8"))["skill_version"])
        plugin = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(frontmatter_version(ROOT_SKILL), current)
        self.assertEqual(frontmatter_version(PACKAGED_SKILL), current)
        self.assertEqual(str(plugin["version"]), current)
        self.assertEqual(plugin["skills"], "./skills/")
        self.assertTrue((ROOT / "README.md").read_text(encoding="utf-8").startswith(f"# mathmodel-skill v{current}"))
        self.assertTrue((ROOT / "core/hsk_core_policy.md").read_text(encoding="utf-8").startswith(f"# HSK Core Policy v{current}"))
        for relative in ("core/workflow_router.yaml", "core/module_manifest.yaml", "core/output_contract.yaml"):
            data = yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))
            self.assertEqual(str(data["version"]), current, relative)

    def test_current_changelog_matches_bootstrap(self):
        current = str(yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8"))["skill_version"])
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        releases = re.findall(r"^## (?:(?:Unreleased|(?:Current|Previous) release): )?(\d+\.\d+\.\d+)$", changelog, flags=re.MULTILINE)
        self.assertGreaterEqual(len(releases), 2)
        self.assertEqual(releases[0], current)
        self.assertNotEqual(releases[1], current)

    def test_stable_docs_and_resolver_do_not_create_extra_release_carriers(self):
        self.assertEqual((ROOT / "scripts/README.md").read_text(encoding="utf-8").splitlines()[0], "# Scripts")
        legacy = (ROOT / "legacy/README.md").read_text(encoding="utf-8")
        self.assertIn("不属于当前默认运行链路", legacy)
        resolver = (ROOT / "scripts/resolve_workflow.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"HSK v\d+\.\d+\.\d+ execution plan", resolver))

    def test_one_shot_v752_migration_files_are_absent(self):
        paths = (
            "scripts/_v752_entrypoint_parity_migration.py",
            ".github/workflows/v752-entrypoint-parity-migration.yml",
        )
        manifest = (ROOT / "MANIFEST.sha256").read_text(encoding="utf-8")
        for relative in paths:
            self.assertFalse((ROOT / relative).exists(), relative)
            self.assertNotIn(relative, manifest)


if __name__ == "__main__":
    unittest.main()
