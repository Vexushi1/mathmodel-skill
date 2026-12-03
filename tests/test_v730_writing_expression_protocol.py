from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class TestWritingExpressionProtocol(unittest.TestCase):
    def test_protocol_is_expression_authority_and_latex_is_adapter(self):
        protocol = (ROOT / "modules/05_writing/paper_writing_protocol.md").read_text(encoding="utf-8")
        adapter = (ROOT / "modules/05_writing/latex.md").read_text(encoding="utf-8")
        self.assertIn("core/writing_reasoning_contract.yaml", protocol)
        for token in ("问题分析", "模型建立", "求解结果", "Local Narrative Chain", "Numeric Profile"):
            self.assertIn(token, protocol)
        self.assertIn("LaTeX Adapter", adapter)
        self.assertIn("本模块负责把已确定的论文内容放入当前 LaTeX 模板，提供环境、引用、工程和编译接口", adapter)
        self.assertIn("一级骨架、二三级标题与正文组织由上述 Authority 确定", adapter)

    def test_docx_and_cleanup_reference_shared_authorities(self):
        protocol = "modules/05_writing/paper_writing_protocol.md"
        reasoning = "core/writing_reasoning_contract.yaml"
        for relative in ("modules/05_writing/docx.md", "modules/05_writing/ai_cleanup.md"):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn(protocol, text, relative)
            self.assertIn(reasoning, text, relative)
        cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")
        self.assertIn("仅编辑普通自然语言的表达层", cleanup)
        self.assertIn("在原有 review finding 中记录位置和问题，返回对应 Authority", cleanup)

    def test_output_contract_points_to_shared_authorities(self):
        policy = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))["writing_policy"]
        self.assertEqual(policy["expression_authority"], "modules/05_writing/paper_writing_protocol.md")
        self.assertEqual(policy["template_authority"], "templates/latex/cumcm/hsk/template_manifest.yaml")
        self.assertEqual(policy["latex_adapter"], "modules/05_writing/latex.md")
        self.assertEqual(policy["compact_runtime_contract"], "core/writing_runtime_contract.yaml")
        self.assertEqual(policy["reasoning_contract"], "core/writing_reasoning_contract.yaml")
        self.assertEqual(policy["rule_governance"], "core/writing_reasoning_contract.yaml#rule_governance")
        self.assertEqual(policy["citation_evidence_contract"], "core/writing_reasoning_contract.yaml#citation_evidence")
        self.assertEqual(policy["core_model_summary_policy"], "adaptive_required_inline_not_applicable")

    def test_framework_records_project_specific_writing_choices_only(self):
        framework = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        for token in ("### 当前写作选择", "正文总体结构", "核心模型收束状态", "特殊结构例外"):
            self.assertIn(token, framework)
        self.assertIn("这里只记录**本项目的实际选择**", framework)
        self.assertNotIn("命题准入检查：", framework)

    def test_cleanup_is_layered_consumer_not_second_manual(self):
        cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")
        for token in (
            "## A. Integrity / Hard boundary",
            "## B. Evidence closure",
            "## C. Style & Necessity",
            "## D. Optional machine diagnostics",
            "Skill 负责原则，脚本负责穷举",
            "算法百科", "本文/本问/该模型", "Terminology Registry", "Numeric Profile", "Citation Evidence", "BibTeX",
        ):
            self.assertIn(token, cleanup)
        self.assertIn("不是禁词", cleanup)
        self.assertIn("不按词表机械清除", cleanup)
        self.assertNotIn("99.", cleanup)

    def test_cleanup_keeps_machine_semantic_boundary(self):
        cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")
        for token in ("数学正确性", "参数最优性", "术语语义等价", "物理/统计准确性", "语义支持"):
            self.assertIn(token, cleanup)


if __name__ == "__main__":
    unittest.main()
