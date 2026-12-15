from __future__ import annotations

import runpy
import unittest
from pathlib import Path

import yaml

from reading_plan_observer import worker

ROOT = Path(__file__).resolve().parents[1]
MODEL = "modules/02_model_design.md"
FRAMEWORK = "## 把模型和结果写入框架"
REVISION = "## 修订模型并更新依赖"


class ModelDesignCapabilityPreservationV931Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = (ROOT / MODEL).read_text(encoding="utf-8")

    def test_framework_recovery_separates_pending_from_accepted_results(self):
        section = self.design.split(FRAMEWORK, 1)[1].split(REVISION, 1)[0]
        for requirement in ("proposed_model_spec", "compact", "full", "同一份事实",
                            "core/output_contract.yaml#model_paper_framework", "完整的当前框架"):
            self.assertIn(requirement, section)
        source = section.index("待求解")
        accepted = section.index("core/user_execution_contract.yaml#result_handoff")
        actual = section.index("合格后从实际工作表、字段和记录键取数")
        self.assertLess(source, accepted)
        self.assertLess(accepted, actual)

    def test_mechanism_requirements_precede_drawing(self):
        section = self.design.split("### 机理图的建模依据", 1)[1].split("\n## ", 1)[0]
        for requirement in ("mechanism_contracts", "作用方向", "边界或事件", "公式、约束、命题",
                            "模型批准后", "modules/04_figure_evidence.md", "视觉审查"):
            self.assertIn(requirement, section)
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_bytes())
        self.assertIn("mechanism_contracts", manifest["modules"]["model_design"]["outputs"])

    def test_size_and_review_stop_at_an_explicit_user_decision(self):
        limits = runpy.run_path(str(ROOT / ".github/maintenance/v12_reading_baseline.py"))["WHOLE_FILE_LIMITS"]
        self.assertIn(MODEL, limits)
        for path, limit in limits.items():
            with self.subTest(path=path):
                self.assertLessEqual((ROOT / path).stat().st_size, limit)
        review = self.design.split("## 独立审查和用户批准", 1)[1].split(FRAMEWORK, 1)[0]
        for criterion in ("阻断项清零", "待复核项均有处置", "用户原话", "批准的修订"):
            self.assertIn(criterion, review)
        positions = [review.index(marker) for marker in (
            "正向审查", "反方复核", "阻断项清零", "awaiting_model_approval", "明确批准", "locked_model_spec",
        )]
        self.assertEqual(positions, sorted(positions))
        complexity = self.design.split("## 复核模型复杂度", 1)[1].split("\n## ", 1)[0]
        for criterion in ("状态维数", "必要耦合", "数据能否辨认", "映回原问题"):
            self.assertIn(criterion, complexity)

    def test_framework_result_sync_returns_complete_framework_and_revision_without_fallback(self):
        observation = worker(ROOT, 0)
        self.assertEqual(observation["id"], "facts_current")
        rows = [row for row in observation["plan"]["reading_plan"]["read_now"] if row["path"] == MODEL]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["selectors"], {"headings": [FRAMEWORK, REVISION]})
        self.assertEqual(row["resolution"], "exact")
        lines = self.design.splitlines(keepends=True)
        selected = "".join("".join(lines[start - 1:end]) for start, end in row["ranges"])
        introduction = self.design[:self.design.index("\n## ") + 1]
        self.assertEqual(selected, introduction + self.design[self.design.index(FRAMEWORK):])
        self.assertLess(row["planned_bytes"], row["source_bytes"])

    def test_requirement_maps_quantities_to_returns_workbook_and_paper(self):
        section = self.design.split("### 逐项核对输出", 1)[1].split("\n### ", 1)[0]
        for handoff in ("Qn-REQ-xx", "数学定义", "函数和返回值", "工作簿位置", "论文交付位置",
                        "时刻集合", "字段和记录键", "只差返回或落表时，补输出"):
            self.assertIn(handoff, section)


if __name__ == "__main__":
    unittest.main()
