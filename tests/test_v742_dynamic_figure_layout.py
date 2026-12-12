import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class TestV742DynamicFigureLayout(unittest.TestCase):
    def test_layout_matches_the_actual_comparison(self):
        text = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        section = text.split("\n## 面板与画布\n", 1)[1].split("\n## ", 1)[0]
        for condition in ("单图先回答一个主要问题", "成对比较", "不可拆的三段序列",
                          "同一主结论", "交叉或配对", "每格不可替换", "拆成两组将损失直接比较",
                          "通常不超过两类", "一句图注统领", "超过四格", "比较矩阵"):
            self.assertIn(condition, section)
        self.assertIn("按问题或证据层级拆图", section)
        self.assertIn("同一层级只突出两三个对象", section)

    def test_layout_is_not_hardcoded_to_one_panel_count(self):
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        core = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        for text in (core, chart):
            for arbitrary_default in ("默认采用 2×2", "默认采用1×2", "默认采用 1×2"):
                self.assertNotIn(arbitrary_default, text)
        self.assertIn("单线、点图、条形或表已说清就采用", core)
        self.assertIn("共同回答一个问题", core)

    def test_palette_selection_is_explicit_and_follows_variable_semantics(self):
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        palette = chart.split("\n## 配色与线型\n", 1)[1].split("\n## ", 1)[0]
        for condition in ("无序类别", "明暗有序", "实际参照值", "发散色图",
                          "相同映射", "灰度与色觉辨认", "避免无序彩虹", "仅以红绿"):
            self.assertIn(condition, palette)
        self.assertNotIn("亮蓝 vs 鲜红", palette)
        self.assertNotIn("competition_high_contrast", palette)

    def test_formal_figure_title_is_caption_owned(self):
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        q1 = (ROOT / "templates/matlab/q1_plot.m").read_text(encoding="utf-8")
        self.assertIn("图题给出图号、图名", module)
        self.assertIn("正式图片不加总标题", module)
        code = "\n".join(line.split("%", 1)[0] for line in q1.splitlines())
        self.assertNotIn("title(", code)
        self.assertNotIn("sgtitle(", code)

    def test_matlab_template_delegates_figure_choice_but_keeps_its_own_style_api(self):
        text = (ROOT / "templates/matlab/README.md").read_text(encoding="utf-8")
        for resource in ("modules/04_figure_evidence.md", "figure/chart_selection.md#按证据选图",
                         "seriesColors", "RGB"):
            self.assertIn(resource, text)

    def test_preprocessing_figure_style_does_not_conflict(self):
        text = (ROOT / "core/global_preprocessing_contract.yaml").read_text(encoding="utf-8")
        self.assertIn("完全服从modules/04_figure_evidence.md", text)
        self.assertIn("caption-owned的正式图名语义", text)
        self.assertIn("Python/MATLAB图内不设置整体title/suptitle/sgtitle", text)


if __name__ == "__main__":
    unittest.main()
