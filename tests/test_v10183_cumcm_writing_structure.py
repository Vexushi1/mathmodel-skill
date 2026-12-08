"""CUMCM subsection and figure-placement default policy regression (v10.18.3)."""

from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class CUMCMQuestionWritingStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reasoning = yaml.safe_load(
            (ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8")
        )
        cls.writing = (
            ROOT / "modules/05_writing/paper_writing_protocol.md"
        ).read_text(encoding="utf-8")
        cls.template = yaml.safe_load(
            (ROOT / "templates/latex/cumcm/hsk/template_manifest.yaml").read_text(encoding="utf-8")
        )
        cls.structure = cls.writing.split("## 按当前模板安排章节\n", 1)[1].split("\n## ", 1)[0]

    def test_example_section_headings_follow_the_current_authority_and_role_order(self):
        question = self.template["cumcm_question_section"]
        granularity = self.reasoning["subsection_granularity"]
        self.assertEqual(question["default_heading_authority"], granularity["heading_authority"])
        self.assertEqual(question["default_heading_authority"],
                         "modules/05_writing/paper_writing_protocol.md#按当前模板安排章节")
        self.assertEqual(question["title_pattern"], "问题{N}模型建立及求解")
        self.assertEqual(question["functional_slots"], ["model", "solve", "result", "validate"])
        self.assertEqual(question["default_complex_question_headings_role"], "maintained_example_profile_only")
        self.assertEqual(question["default_complex_question_headings"], ["XX模型的建立", "模型求解", "模型求解结果与分析"])
        self.assertEqual(question["optional_validation_headings"], ["模型检验", "模型检验与对照"])
        positions = [self.structure.index(f"“{name}”") for name in question["default_complex_question_headings"]]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("runtime_required_headings", self.template["fixed_template_checks"]["must_not_infer"])

    def test_comparison_requires_a_real_comparator_and_common_evidence(self):
        for rule in ("独立的参数扰动", "核对其他模型或同一模型的其他算法", "共同指标可比",
                     "只有不同参数值，按参数情景解释", "没有独立检验任务"):
            self.assertIn(rule, self.structure)

    def test_question_depth_and_detail_follow_independent_tasks(self):
        granularity = self.reasoning["subsection_granularity"]
        self.assertFalse(granularity["hard_count_limit"])
        self.assertFalse(granularity["hard_title_length_limit"])
        for rule in ("正式论文及附录最多使用三级标题", "用研究对象与任务命名", "简单解析题可以在同一节",
                     "同一组方程中连贯完成的运算可以合写", "比较对象、输入或证据不同"):
            self.assertIn(rule, self.structure)

    def test_figure_placement_uses_the_claim_and_current_source(self):
        figures = self.writing.split("## 让图表参与论证\n", 1)[1].split("\n## ", 1)[0]
        for role in ("机理与关键约束放在模型建立", "流程与步长精度放在求解",
                     "方案与决定性趋势放在结果", "独立扰动及外样本对照放在检验"):
            self.assertIn(role, figures)
        self.assertIn("工作簿、工作表与所用行列", figures)
        self.assertIn("第一次用图表支撑该判断", figures)
        self.assertIn("替换数据或图片时，需重新核实证据", figures)

    def test_existing_framework_and_preflight_are_reused(self):
        framework = (
            ROOT / "templates/model/model_paper_framework.md"
        ).read_text(encoding="utf-8")
        runtime = yaml.safe_load(
            (ROOT / "core/writing_runtime_contract.yaml").read_text(encoding="utf-8")
        )
        self.assertIn("各问题章节二级/三级小节规划", framework)
        self.assertIn("论文与图表映射", framework)
        self.assertIn("Figure ID", framework)
        self.assertEqual(
            runtime["per_question_writing_capability_preflight"]["mode"],
            "mandatory_before_each_question_write",
        )
        self.assertEqual(self.reasoning["schema_version"], "1.11.0")


if __name__ == "__main__":
    unittest.main()
