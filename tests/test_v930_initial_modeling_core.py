from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class InitialModelingCoreV930Tests(unittest.TestCase):
    def test_model_design_is_condition_driven_before_solver(self):
        text = read("modules/02_model_design.md")
        ordered = [
            "## 从条件推导和化简模型", "## 选定主模型和对照", "## 选择求解方法和数值后端",
        ]
        offsets = [text.index(heading) for heading in ordered]
        self.assertEqual(offsets, sorted(offsets))
        reduction = text[offsets[0]:offsets[1]]
        for consequence in ("消去", "可行", "并列解", "弃置域", "反例"):
            self.assertIn(consequence, reduction)

    def test_comparators_answer_a_specific_question(self):
        text = read("modules/02_model_design.md")
        selection = text.split("## 选定主模型和对照", 1)[1].split("## 选择求解方法和数值后端", 1)[0]
        for criterion in ("每问默认另选一个结构不同", "确无公平对照才取零", "题目指定的比较全部完成", "可检验的比较问题", "评价口径", "增加的信息", "证据"):
            self.assertIn(criterion, selection)

    def test_main_model_preserves_required_precision_and_outputs(self):
        text = read("modules/02_model_design.md")
        for criterion in ("硬条件", "精度", "交付粒度", "继续简化", "丢失的信息"):
            self.assertIn(criterion, text)

    def test_advanced_models_remain_available_as_main_or_comparator(self):
        text = read("modules/02_model_design.md")
        for marker in ("高保真模型", "packs/task/advanced_method_gate.md", "模型比较", "算法比较", "正式定量比较"):
            self.assertIn(marker, text)
        pack = read("packs/task/advanced_method_gate.md")
        for use in ("main_model", "quantitative_comparator", "exploratory_only"):
            self.assertIn(use, pack)

    def test_existing_reduction_provenance_is_reused(self):
        text = read("modules/02_model_design.md")
        for token in ("exact", "proven_sufficient", "heuristic"):
            self.assertIn(token, text)
        for requirement in ("可逆变换", "至少保留一个最优解", "弃置域寻找反例"):
            self.assertIn(requirement, text)

    def test_no_new_lifecycle_gate_is_declared(self):
        core = read("core/hsk_core_policy.md")
        router = read("RUNTIME_ROUTER.md")
        self.assertIn("Model Reviewer", router)
        self.assertIn("Devil's Advocate", router)
        self.assertIn("Human Model Approval", router)
        self.assertIn("pre_delivery_gates", core)
        self.assertNotIn("Structural Reduction Gate", core)
        self.assertNotIn("Minimal Sufficient Gate", core)

    def test_classifier_does_not_map_structure_directly_to_advanced_model(self):
        text = read("packs/task/classifier.md")
        self.assertIn("(../../core/task_taxonomy.yaml)", text)
        self.assertIn("(../../modules/02_model_design.md)", text)
        self.assertIn("(advanced_method_gate.md)", text)
        self.assertIn("用户要求高级方法、主模型确需或有具体比较问题时", text)

    def test_root_and_packaged_skill_remain_identical(self):
        self.assertEqual(read("SKILL.md"), read("skills/mathmodel-skill/SKILL.md"))


if __name__ == "__main__":
    unittest.main()
