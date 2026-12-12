from __future__ import annotations

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ROOT_SKILL = ROOT / "SKILL.md"
PACKAGED_SKILL = ROOT / "skills/mathmodel-skill/SKILL.md"


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def skill_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise AssertionError(f"missing frontmatter: {path}")
    return yaml.safe_load(text.split("---\n", 2)[1]) or {}


def assert_order(test: unittest.TestCase, text: str, tokens: list[str]) -> None:
    positions = []
    for token in tokens:
        pos = text.find(token)
        test.assertGreaterEqual(pos, 0, token)
        positions.append(pos)
    test.assertEqual(positions, sorted(positions), tokens)


class RuntimeHealthCoherenceTests(unittest.TestCase):
    def test_root_and_packaged_skill_are_fully_identical(self):
        self.assertEqual(ROOT_SKILL.read_text(encoding="utf-8"), PACKAGED_SKILL.read_text(encoding="utf-8"))

    def test_skill_discovery_covers_high_frequency_intents(self):
        data = skill_frontmatter(ROOT_SKILL)
        triggers = set(data.get("metadata", {}).get("triggers", data.get("triggers", [])))
        required = {"审题", "建模思路", "建模方案", "完整求解", "结果分析", "终审", "提交包"}
        self.assertFalse(required - triggers, sorted(required - triggers))

    def test_subordinate_contracts_keep_independent_versions(self):
        expected = {
            "core/global_preprocessing_contract.yaml": ("version", "1.3.0"),
            "core/code_quality_contract.yaml": ("version", "1.4.0"),
            "core/numerical_verification_contract.yaml": ("contract_version", "2.0.0"),
            "core/user_execution_contract.yaml": ("version", "4.0.0"),
            "core/runtime_assurance_contract.yaml": ("version", "3.0.0"),
            "core/model_code_conformance_contract.yaml": ("version", "1.1.0"),
            "core/claim_evidence_contract.yaml": ("version", "1.0.0"),
            "core/review_receipt_contract.yaml": ("version", "1.0.0"),
            "knowledge/case_memory/schema.yaml": ("version", "1.0.0"),
            "core/case_memory_retrieval_contract.yaml": ("version", "1.0.0"),
            "core/literature_research_contract.yaml": ("version", "1.3.0"),
            "core/state_transition_contract.yaml": ("version", "2.0.0"),
        }
        for relative, (version_key, version) in expected.items():
            with self.subTest(relative=relative):
                data = yaml.safe_load(read(relative)) or {}
                self.assertEqual(data[version_key], version)
                self.assertNotIn("introduced_in_skill_version", data)
                self.assertNotIn("introduced_in_staged_version", data)
        for relative in (
            "core/global_preprocessing_contract.yaml",
            "core/code_quality_contract.yaml",
        ):
            data = yaml.safe_load(read(relative)) or {}
            self.assertNotIn("skill_version", data, relative)
            self.assertEqual(str(data.get("skill_compatibility")), ">=12.0.0,<13.0.0", relative)
        execution = yaml.safe_load(read("core/user_execution_contract.yaml")) or {}
        self.assertNotIn("skill_version", execution)
        self.assertEqual(str(execution.get("skill_compatibility")), ">=12.0.0,<13.0.0")

    def test_preprocessing_lifecycle_authority_is_explicit(self):
        data = yaml.safe_load(read("core/global_preprocessing_contract.yaml")) or {}
        position = data.get("workflow_position", {})
        self.assertEqual(position.get("decision_stage"), "model_design")
        self.assertEqual(position.get("decision_after"), "data_audit_and_model_route_selection")
        self.assertEqual(position.get("decision_before"), "proposed_model_spec_and_model_challenge")
        self.assertEqual(position.get("project_level_stage_after"), "human_model_approval")
        self.assertEqual(position.get("before"), "solve_validate")

    def test_skill_main_chain_preserves_preprocessing_lifecycle(self):
        skill = ROOT_SKILL.read_text(encoding="utf-8")
        bootstrap = yaml.safe_load(read("core/bootstrap.yaml"))
        policy = bootstrap["startup_contract"]["default_policy_source"]
        self.assertIn(policy, skill)
        path = bootstrap["authoritative_sources"]["preprocessing"]
        self.assertIn(path, read(policy))
        steps = yaml.safe_load(read(path))["workflow_position"]
        self.assertEqual(steps["decision_after"], "data_audit_and_model_route_selection")
        self.assertEqual(steps["decision_before"], "proposed_model_spec_and_model_challenge")
        self.assertEqual(steps["project_level_stage_after"], "human_model_approval")
        self.assertEqual(steps["before"], "solve_validate")

    def test_runtime_router_preserves_structure_first_preprocessing_lifecycle(self):
        text = read("RUNTIME_ROUTER.md")
        block = text.split("## 概念上的完整工作流", 1)[1].split("## Algorithm Trace 路由边界", 1)[0]
        assert_order(self, block, [
            "问题对象/定义/状态/决策/基准初始化",
            "Condition → Consequence",
            "exact / proven_sufficient / heuristic 结构化简",
            "最小充分主模型 + Comparison Envelope（0..N）",
            "preprocessing_decision",
            "proposed_model_spec",
            "Model Reviewer",
            "locked_model_spec",
            "按 preprocessing_decision 分流",
        ])

    def test_primary_solve_flow_preserves_gate_order(self):
        modules = yaml.safe_load(read("core/module_manifest.yaml"))["modules"]
        primary = modules["solve_validate"]
        analysis = modules["result_analysis"]
        self.assertIn("locked_model_spec", primary["inputs"])
        self.assertIn("preprocessing_decision", primary["inputs"])
        self.assertIn("awaiting_user_execution", primary["outputs"])
        self.assertIn("accepted_solution_workbook", analysis["inputs"])
        self.assertIn("result_quality_report", analysis["inputs"])
        self.assertEqual(analysis["activation"], "analysis_necessity_gate == required")
        assert_order(self, read(primary["path"]), [
            "core/model_approval_contract.yaml#human_approval",
            "core/global_preprocessing_contract.yaml",
            "core/numerical_verification_contract.yaml",
            "core/code_quality_contract.yaml",
            "`full_fidelity`",
            "core/user_execution_contract.yaml#result_handoff",
            "冻结主求解入口及其源码依赖",
            analysis["path"],
        ])


if __name__ == "__main__":
    unittest.main()
