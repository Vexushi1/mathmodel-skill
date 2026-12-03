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

    def test_subordinate_contract_versions_are_introduction_metadata(self):
        for relative in (
            "core/global_preprocessing_contract.yaml",
            "core/code_quality_contract.yaml",
        ):
            data = yaml.safe_load(read(relative)) or {}
            self.assertNotIn("skill_version", data, relative)
            self.assertEqual(str(data.get("introduced_in_skill_version")), "7.4.2", relative)
            self.assertEqual(str(data.get("skill_compatibility")), ">=7.4.2,<12.0.0", relative)
        execution = yaml.safe_load(read("core/user_execution_contract.yaml")) or {}
        self.assertNotIn("skill_version", execution)
        self.assertEqual(str(execution.get("introduced_in_skill_version")), "10.0.0")
        self.assertEqual(str(execution.get("skill_compatibility")), ">=10.0.0,<12.0.0")

    def test_preprocessing_lifecycle_authority_is_explicit(self):
        data = yaml.safe_load(read("core/global_preprocessing_contract.yaml")) or {}
        position = data.get("workflow_position", {})
        self.assertEqual(position.get("decision_stage"), "model_design")
        self.assertEqual(position.get("decision_after"), "data_audit_and_model_route_selection")
        self.assertEqual(position.get("decision_before"), "proposed_model_spec_and_model_challenge")
        self.assertEqual(position.get("project_level_stage_after"), "human_model_approval")
        self.assertEqual(position.get("before"), "solve_validate")

    def test_skill_main_chain_preserves_preprocessing_lifecycle(self):
        text = ROOT_SKILL.read_text(encoding="utf-8")
        block = text.split("## 主链", 1)[1].split("目录、正式交付", 1)[0]
        assert_order(self, block, [
            "通用数据审计",
            "条件数学化与结构化简",
            "最小充分主模型 + 按需 comparator",
            "preprocessing_decision",
            "proposed_model_spec",
            "Model Reviewer + Devil's Advocate",
            "locked_model_spec",
        ])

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
        text = read("modules/03_solve_validate.md")
        block = text.split("## 执行顺序", 1)[1].split("\n入口包含", 1)[0]
        assert_order(self, block, [
            "模型路线/输入需求比较",
            "preprocessing_decision",
            "Independent Model Challenge",
            "Human Model Approval",
            "保存对应模型、revision 与用户批准",
            "按 `preprocessing_decision` 分流",
            "生成所选主求解入口",
            "助手静态检查执行配置与代码工程质量",
            "用户本地 `full_fidelity` 运行",
            "用户返回 `问题X求解结果.xlsx`",
            "按 `result_handoff` 核对答案、运行配置与数值证据",
            "冻结所选主求解入口",
            "进入 Analysis Necessity Gate",
        ])


if __name__ == "__main__":
    unittest.main()
