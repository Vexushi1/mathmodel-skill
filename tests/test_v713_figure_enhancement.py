import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


class TestV713FigureEnhancement(unittest.TestCase):
    def test_core_selects_only_enhancements_needed_by_the_figure(self):
        core = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        selection = core.split("## 选择图型和版式", 1)[1].split("\n## ", 1)[0]
        self.assertIn("单线、点图、条形或表已说清就采用", selection)
        self.assertIn("需要增强时只取", selection)
        self.assertIn("templates/figure/figure_enhancement_patterns.md", selection)
        self.assertIn("离散点保留实际位置", selection)
        self.assertIn("连续平滑限于连续模型或实际输出的连续网格", selection)

    def test_selected_enhancement_supplies_its_own_evidence_conditions(self):
        text = (ROOT / "templates/figure/figure_enhancement_patterns.md").read_text(encoding="utf-8")
        cases = {
            "局部放大": ("全局尺度", "真实坐标", "内嵌", "保留不利对照"),
            "小多图": ("同一纵轴范围", "不同范围", "图注"),
            "突出重点": ("其余可行路线", "不利候选", "相当的辨识度"),
            "背景分区": ("有实际来源", "两侧含义", "缺乏依据的区段留白"),
            "联合诊断": ("同一批对象", "残差", "删去重复面板"),
            "三维视图": ("二维会丢失关键结构", "二维投影", "隐藏失败样本"),
        }
        headings = [line[3:] for line in text.splitlines() if line.startswith("## ")]
        self.assertCountEqual(headings, cases)
        for heading, conditions in cases.items():
            section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
            with self.subTest(heading=heading):
                for condition in conditions:
                    self.assertIn(condition, section)

    def test_router_loads_patterns_for_figures_and_full_workflow_resume(self):
        router = yaml.safe_load(
            (ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8")
        )
        current_version = yaml.safe_load(
            (ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8")
        )["skill_version"]
        pattern = "templates/figure/figure_enhancement_patterns.md"
        self.assertEqual(router["version"], current_version)
        self.assertIn(pattern, router["routing"]["figures"]["load"])
        self.assertIn(pattern, router["runtime_segments"]["full_workflow_resume"]["final_load"])

        profile = router["reading_policy"]["profiles"]["figure_design"]
        self.assertNotIn(pattern, [entry["path"] for entry in profile["read_now"]])
        selected = [entry for entry in profile["conditional"] if entry["path"] == pattern]
        self.assertEqual(selected, [{
            "path": pattern, "section_index": True,
            "when": "selected_enhancement_requires_an_implementation_pattern",
        }])

    def test_contract_and_qa_record_enhancement_without_parameter_sprawl(self):
        contract = (ROOT / "templates/figure/result_figure_contract.md").read_text(
            encoding="utf-8"
        )
        qa = (ROOT / "templates/figure/result_figure_qa.md").read_text(encoding="utf-8")
        self.assertIn("| Enhancement |", contract)
        self.assertIn("| Enhancement rationale |", contract)
        self.assertIn("不记录 inset 坐标、透明度等 Python/MATLAB 实现参数", contract)
        for condition in ("局部图与全局区间对应", "小多图尺度可比", "背景有真实来源",
                          "互补面板共答一问", "三维投影", "极端样本不被隐藏"):
            self.assertIn(condition, qa)

    def test_pack_links_actions_to_the_chart_or_enhancement_owner(self):
        pack = (ROOT / "packs/artifact/figure.md").read_text(encoding="utf-8")
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        self.assertIn("modules/04_figure_evidence.md#按图中实际用量查来源", pack)
        self.assertIn("templates/figure/figure_enhancement_patterns.md", pack)
        for heading in ("按证据选图", "配色与线型", "字体与图例", "导出与裁切"):
            with self.subTest(heading=heading):
                self.assertIn("chart_selection.md#" + heading, pack)
                self.assertIn(f"\n## {heading}\n", chart)
        self.assertNotIn("## 局部放大", chart)

    def test_matlab_guides_refer_to_the_common_chart_owner(self):
        readme = (ROOT / "templates/matlab/README.md").read_text(encoding="utf-8")
        self.assertIn("figure/chart_selection.md#按证据选图", readme)
        self.assertIn("figure/figure_enhancement_patterns.md", readme)
        for name in ("q1_plot.m", "data_process.m"):
            with self.subTest(name=name):
                script = (ROOT / "templates/matlab" / name).read_text(encoding="utf-8")
                self.assertIn("modules/04_figure_evidence.md", script)

    def test_ci_smoke_uses_assured_runtime_as_default(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("Resolve representative assured workflow", ci)
        self.assertIn("python scripts/resolve_runtime.py full_solution", ci)
        self.assertIn("Resolve explicit problem audit", ci)
        self.assertIn("python scripts/resolve_runtime.py problem_analysis --objective explanation", ci)
        self.assertNotIn("scripts/resolve_workflow.py", ci)


if __name__ == "__main__":
    unittest.main()
