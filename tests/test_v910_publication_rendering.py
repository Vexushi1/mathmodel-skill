import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestV910PublicationRendering(unittest.TestCase):
    def test_v910_release_is_preserved_after_current_release(self):
        bootstrap = (ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        current = re.search(r"(?m)^skill_version:\s*(\d+\.\d+\.\d+)\s*$", bootstrap)
        self.assertIsNotNone(current)
        self.assertTrue(changelog.startswith(f"# Changelog\n\n## {current.group(1)}\n"))
        self.assertIn("## Previous release: 9.1.0", changelog)
        self.assertIn("## Previous release: 9.7.1", changelog)
        self.assertIn("## Previous release: 9.4.1", changelog)
        self.assertIn("## Previous release: 9.4.0", changelog)
        self.assertIn("## Previous release: 9.3.1", changelog)
        self.assertIn("## Previous release: 9.3.0", changelog)
        self.assertIn("## Previous release: 9.2.1", changelog)
        self.assertIn("## Previous release: 9.2.0", changelog)
        self.assertIn("9.1.0", changelog)

    def test_publication_choices_belong_to_the_selected_chart_handbook(self):
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        self.assertIn("templates/figure/chart_selection.md", module)
        cases = {
            "面板与画布": ("最终栏宽", "边距", "面板数"),
            "坐标范围与基线": ("条形、堆叠长度通常从零起", "比较幅度时保持共同尺度"),
            "配色与线型": ("同一对象", "实际参照值", "线型", "灰度"),
            "字体与图例": ("独立图例格", "遮住极值", "保留定位参照"),
            "导出与裁切": ("可见图窗", "确认后按要求导出", "PDF、SVG", "300 DPI", "600 DPI"),
        }
        for heading, evidence in cases.items():
            section = chart.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
            with self.subTest(heading=heading):
                for item in evidence:
                    self.assertIn(item, section)

    def test_chart_specific_patterns_keep_their_data_requirements(self):
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        cases = {
            "比较与指标矩阵": ("共享对象顺序", "列内标准化", "独立色条", "边际数取实际样本或总量",
                            "真正嵌套", "独立方法用普通类别", "堆叠只用于可加的量",
                            "百分比注明分母", "无量纲指标", "不用多边形面积证明优劣"),
            "时间与状态轨迹": ("里程碑来自已知条件或实际记录", "准确时刻"),
            "高密度散点": ("真实点", "罕见失败样本", "分箱尺度", "带宽", "同一坐标或嵌入空间"),
        }
        for heading, evidence in cases.items():
            section = chart.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
            with self.subTest(heading=heading):
                for item in evidence:
                    self.assertIn(item, section)

    def test_style_kernel_profiles_and_backward_aliases(self):
        profile = (ROOT / "templates/matlab/hsk_publication_profile.m").read_text(encoding="utf-8")
        style = (ROOT / "templates/matlab/hsk_apply_scientific_style.m").read_text(encoding="utf-8")
        for token in (
            'profile (1,1) string = ""',
            'case "competition_high_contrast"',
            'case "journal_balanced"',
            'case "monochrome_print"',
            "palette.primary",
            "palette.comparison",
            "palette.series",
            "palette.deepBlue = palette.brightBlue",
            "palette.darkRed = palette.vividRed",
        ):
            self.assertIn(token, profile)
        for token in (
            'profile (1,1) string = ""',
            "spec = hsk_publication_profile(profile)",
            "palette = spec.palette",
            '"Box", frame.box',
            '"TickDir", frame.tick_dir',
        ):
            self.assertIn(token, style)
        self.assertNotIn('case "journal_balanced"', style)
        self.assertNotIn("exportgraphics", style)
        self.assertNotIn("exportgraphics", profile)

    def test_entry_templates_prefer_shared_kernel_but_remain_standalone(self):
        for relative in ("templates/matlab/q1_plot.m", "templates/matlab/data_process.m"):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn('exist("hsk_apply_scientific_style", "file") == 2', text)
            self.assertIn('hsk_apply_scientific_style(fig, "", style)', text)
            self.assertIn("apply_base_style(fig, style, defaults, frame)", text)
            self.assertIn("seriesColors = zeros(0, 3)", text)
            self.assertNotIn("local_publication_palette", text)
            self.assertNotIn('apply_publication_style(fig, "competition_high_contrast")', text)
            code = "\n".join(line.split("%", 1)[0] for line in text.splitlines())
            self.assertNotIn("title(", code)
            self.assertNotIn("sgtitle(", code)
            self.assertNotIn("exportgraphics", code)
        guide = (ROOT / "templates/matlab/README.md").read_text(encoding="utf-8")
        self.assertIn("单独复制 `qX_plot.m` 或 `data_process.m` 时，脚本内的排版函数即可运行", guide)

    def test_static_entry_rgb_validation_precedes_any_figure_creation(self):
        # These inspect source contracts; they do not run MATLAB or a renderer.
        for relative, required_rows in (("templates/matlab/q1_plot.m", 1),
                                        ("templates/matlab/data_process.m", 2)):
            text = (ROOT / relative).read_text(encoding="utf-8")
            body = text.split("\nfunction ", 1)[0]
            for token in ("seriesColors = zeros(0, 3);", "isnumeric(seriesColors)",
                          "ismatrix(seriesColors)", "size(seriesColors, 2) == 3",
                          f"size(seriesColors, 1) >= {required_rows}", "isreal(seriesColors)",
                          "all(isfinite(seriesColors(:)))",
                          "all(seriesColors(:) >= 0 & seriesColors(:) <= 1)"):
                self.assertIn(token, body, relative)
            self.assertLess(body.index("assert(isnumeric(seriesColors)"), body.index("fig = figure("))
            self.assertNotIn("hsk_publication_profile(", body)
            self.assertNotRegex(body, r"(?m)^\s*(?:colormap|colororder)\s*\(")
            self.assertEqual(len(re.findall(r"(?m)^seriesColors\s*=", body)), 1)

    def test_static_parameter_flow_is_explicit_and_local_overrides_are_last(self):
        for relative in ("templates/matlab/q1_plot.m", "templates/matlab/data_process.m"):
            text = (ROOT / relative).read_text(encoding="utf-8")
            body = text.split("\nfunction ", 1)[0]
            calls = list(re.finditer(r"(?m)^apply_publication_style\(fig, style\);", body))
            self.assertEqual(len(calls), 1, relative)
            call_at = calls[0].start()
            for object_call in ("plot(ax,", "xlabel(ax,", "ylabel(ax,", "legend(ax,"):
                self.assertLess(body.index(object_call), call_at, relative)
            for token in ('"Position", figurePosition', '"LineWidth", lineWidth',
                          '"MarkerIndices", markerIndices', '"MarkerSize", markerSize',
                          '"Location", legendLocation'):
                self.assertIn(token, body, relative)
            for override in ("grid(ax, gridMode)", "ax.Box = axesBox", "xlim(ax, xLimits)", "ylim(ax, yLimits)"):
                self.assertGreater(body.index(override), call_at, relative)
            self.assertRegex(body, r'grid\(ax, gridMode\);\s+if gridMode == "on"\s+ax.Layer = "bottom";')
            self.assertEqual(len(re.findall(r"(?m)^\s*apply_publication_style\s*\(", body)), 1)
            self.assertIn("connectPoints = false;", body)
            self.assertIn('lineStyle = "none";', body)
            for parameter in ("lineWidth", "markerSize", "markerEvery"):
                self.assertIn(f"validateattributes({parameter},", body)

    def test_static_single_series_uses_one_line_object_and_markers_keep_full_data(self):
        q1 = (ROOT / "templates/matlab/q1_plot.m").read_text(encoding="utf-8")
        process = (ROOT / "templates/matlab/data_process.m").read_text(encoding="utf-8")
        for text in (q1, process):
            body = text.split("\nfunction ", 1)[0]
            self.assertEqual(len(re.findall(r"(?m)^\s*plot\(ax,", body)), 1)
            self.assertNotRegex(body, r"(?m)^\s*scatter\s*\(")
            self.assertEqual(body.count('"DisplayName",'), 1)
            self.assertNotIn("x(markerIndices)", body)
            self.assertNotIn("y(markerIndices)", body)
        self.assertIn('plot(ax, x, y, "LineStyle", lineStyle', q1)
        self.assertIn('"Color", seriesColors(1, :), "Marker", markerSymbol', q1)
        self.assertIn("visible_marker_indices(y, markerEvery, lineStyle, markerSymbol)", q1)
        self.assertIn("values = [before, after];", process)
        self.assertIn("visible_marker_indices(values(:, j), markerEvery, lineStyle, markerSymbols(j))", process)
        self.assertIn('plot(ax, x, values(:, j), "LineStyle", lineStyle', process)
        self.assertIn('"Color", seriesColors(j, :), "Marker", markerSymbols(j)', process)

    def test_static_marker_thinning_keeps_isolated_evidence_and_standalone_parity(self):
        marker = "function indices = visible_marker_indices(values, every, lineStyle, marker)"
        bodies = []
        for relative in ("templates/matlab/q1_plot.m", "templates/matlab/data_process.m"):
            text = (ROOT / relative).read_text(encoding="utf-8")
            body = text.split(marker, 1)[1].split("function column = exact_header_column", 1)[0]
            bodies.append(body)
            self.assertIn("indices = 1:numel(values);", body)
            branch = re.search(r'if lineStyle == "none"\s+(.*?)\nend', body, re.S)
            self.assertIsNotNone(branch)
            self.assertIn('assert(marker ~= "none"', branch.group(1))
            self.assertIn("return;", branch.group(1))
            self.assertIn("isolated = finite & ~[false; finite(1:end-1)] & ~[finite(2:end); false];", body)
            self.assertIn('assert(marker ~= "none" || ~any(isolated)', body)
            self.assertIn("indices = unique([1:every:numel(values), find(isolated)']);", body)
        self.assertEqual(bodies[0], bodies[1])

    def test_qa_covers_publication_honesty_and_print_safety(self):
        qa = (ROOT / "templates/figure/result_figure_qa.md").read_text(encoding="utf-8")
        for requirement in ("最终栏宽打开最新成图", "图例", "裁切", "灰度或色觉变化",
                            "条形长度和矩阵色限", "阈值及极端样本不被隐藏",
                            "图族细节在[选图与排版](chart_selection.md)"):
            self.assertIn(requirement, qa)
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        self.assertIn("条形、堆叠长度通常从零起", chart)
        self.assertIn("不用多边形面积证明优劣", chart)


if __name__ == "__main__":
    unittest.main()
