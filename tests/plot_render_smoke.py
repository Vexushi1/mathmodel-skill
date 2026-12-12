"""Real Python Figure rendering smoke, run in a dedicated Matplotlib CI job."""
from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from urllib.parse import quote
import warnings
from xml.etree import ElementTree
from zipfile import ZipFile

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, image as mpl_image
import matplotlib.pyplot as plt
import numpy as np
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates" / "plot" / "python"


def module(name: str):
    spec = importlib.util.spec_from_file_location(name, TEMPLATES / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cjk_family():
    font_file = os.environ.get("HSK_TEST_CJK_FONT")
    if font_file:
        font_manager.fontManager.addfont(font_file)
        return font_manager.FontProperties(fname=font_file).get_name()
    for family in ("Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei", "SimHei", "PingFang SC"):
        try:
            font_manager.findfont(family, fallback_to_default=False)
        except ValueError:
            continue
        return family
    raise unittest.SkipTest("The export check needs a CJK font (HSK_TEST_CJK_FONT)")


def keep_ci_sample(path):
    directory = os.environ.get("HSK_CJK_EXPORT_EVIDENCE")
    if directory:
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target / path.name)


def assert_svg_labels(test, path, labels, family):
    parser = ElementTree.XMLParser(target=ElementTree.TreeBuilder(insert_comments=True))
    root = ElementTree.parse(path, parser=parser).getroot()
    paths = {p.get("id"): p.get("d") for p in root.findall(".//{*}path")}
    label_uses = {}
    for group in root.findall(".//{*}g"):
        for comment, content in zip(group, list(group)[1:]):
            if comment.tag is ElementTree.Comment and (comment.text or "").strip() in labels:
                label = comment.text.strip()
                label_uses[label] = {u.get("{http://www.w3.org/1999/xlink}href", "").lstrip("#")
                                     for u in content.findall(".//{*}use")}
    face = font_manager.get_font(font_manager.findfont(family, fallback_to_default=False))
    prefix = quote(face.postscript_name).replace("%20", "_")
    outlines = {}
    for label in labels:
        test.assertIn(label, label_uses)
        for char in set(label):
            if not "\u4e00" <= char <= "\u9fff":
                continue
            index = face.get_char_index(ord(char))
            test.assertGreater(index, 0, char)
            # SVG backends use either a Unicode code point or a font glyph index.
            ids = {f"{prefix}-{value:x}" for value in (index, ord(char))}
            found = label_uses[label].intersection(ids)
            test.assertEqual(len(found), 1, (label, char, ids))
            outline = paths.get(found.pop())
            test.assertTrue(outline, char)
            outlines[char] = outline
    test.assertTrue(outlines, "expected Chinese labels")
    test.assertEqual(len(set(outlines.values())), len(outlines), "distinct Chinese glyph outlines")
    keep_ci_sample(path)


class PlotRenderingSmoke(unittest.TestCase):
    def _book(self, path: Path, headers, rows):
        book = Workbook()
        sheet = book.active
        sheet.title = "逐时结果"
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        book.save(path)

    def test_result_figure_reads_real_headers_and_preserves_nan(self):
        plot = module("q1_plot")
        plot.FONT_FAMILY = cjk_family()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "问题一求解结果.xlsx"
            self._book(path, ["时刻", "误差率", "备注"], [
                [0, 1.2, "a"], [1, None, "b"], [2, 2.8, "c"], [3, 3.1, "d"],
            ])
            workbook_sha = hashlib.sha256(path.read_bytes()).hexdigest()
            x, y = plot.read_xy(path, "逐时结果", "时刻", "误差率",
                                allow_y_missing=True)
            self.assertEqual(x.tolist(), [0, 1, 2, 3])
            self.assertTrue(np.isnan(y[1]))
            fig = plot.make_figure(x, y, color=(.2, .4, .6),
                                   x_label="时刻 / s", y_label="误差率 / %",
                                   series_label="误差率", connect=True)
            ax = fig.axes[0]
            line = ax.lines[0]
            self.assertEqual(ax.get_title(), "")
            self.assertEqual(line.get_ydata()[0], 1.2)
            self.assertEqual(line.get_linestyle(), "-")
            self.assertTrue(np.isfinite(line.get_ydata()[2:]).all())
            limits = (ax.get_xlim(), ax.get_ylim())
            before = Path(tmp) / "q1_line_before.png"
            after = Path(tmp) / "q1_line_after.png"
            with warnings.catch_warnings():
                warnings.filterwarnings("error", message=r"Glyph \d+ .*missing from .*font")
                fig.savefig(before)
                line.set_label("逐时误差率")
                ax.get_legend().get_texts()[0].set_text("逐时误差率")
                fig.savefig(after)
            for output in (before, after):
                self.assertGreater(float(mpl_image.imread(output)[..., :3].std()), .01)
                keep_ci_sample(output)
            np.testing.assert_array_equal(line.get_xdata(), x)
            np.testing.assert_array_equal(line.get_ydata(), y)
            self.assertEqual((ax.get_xlim(), ax.get_ylim()), limits)
            self.assertEqual(line.get_color(), (.2, .4, .6))
            self.assertEqual(line.get_linestyle(), "-")
            self.assertEqual(ax.get_xlabel(), "时刻 / s")
            self.assertEqual(ax.get_ylabel(), "误差率 / %")
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), workbook_sha)
            self.assertNotEqual(before.read_bytes(), after.read_bytes())
            metadata = {
                "fixture_kind": "synthetic_rendering_fixture", "change": "legend_text_only",
                "source_sha": os.environ.get("HSK_SOURCE_SHA"),
                "checkout_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "event_sha": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
                "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
                "job": os.environ.get("GITHUB_JOB"),
                "source_test": "PlotRenderingSmoke.test_result_figure_reads_real_headers_and_preserves_nan",
                "python": sys.version, "matplotlib": matplotlib.__version__,
                "source_kind": "solution", "workbook": path.name, "workbook_sha256": workbook_sha,
                "sheet": "逐时结果", "headers": ["时刻", "误差率"],
                "worksheet_data_rows": [2, 5], "axis_limits": limits,
                "x": x.tolist(), "y": [None if np.isnan(value) else float(value) for value in y],
                "x_label": ax.get_xlabel(), "y_label": ax.get_ylabel(), "font_family": plot.FONT_FAMILY,
                "color": list(line.get_color()), "connect": True, "missing_y": "gap",
                "legend_before": "误差率", "legend_after": "逐时误差率",
                "paper_reference_validation": "not_exercised_by_rendering_fixture",
                "files": {file.name: hashlib.sha256(file.read_bytes()).hexdigest()
                          for file in (before, after, TEMPLATES / "q1_plot.py", Path(__file__))},
            }
            record = Path(tmp) / "q1_line_evidence.json"
            record.write_text(json.dumps(metadata, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                              encoding="utf-8")
            for output in (path, record, TEMPLATES / "q1_plot.py", Path(__file__)):
                keep_ci_sample(output)
            plt.close(fig)

    def test_exported_svg_contains_each_chinese_label_glyph(self):
        family = cjk_family()
        for name in ("q1_plot", "data_process"):
            with self.subTest(template=name), tempfile.TemporaryDirectory() as tmp:
                plot = module(name)
                directory = Path(tmp) / "问题一求解"
                directory.mkdir()
                plot.__file__ = str(directory / (name + ".py"))
                plot.WORKSHEET = "逐时结果"
                plot.X_HEADER, plot.X_LABEL = "时刻", "时刻 / s"
                if name == "q1_plot":
                    workbook = "问题一求解结果.xlsx"
                    headers = ["时刻", "误差率"]
                    rows = [[0, 2], [1, 1]]
                    plot.Y_HEADER, plot.Y_LABEL = "误差率", "误差率 / %"
                    plot.SERIES_LABEL, plot.SERIES_RGB = "预测误差", (.2, .4, .6)
                    labels = [plot.X_LABEL, plot.Y_LABEL, plot.SERIES_LABEL]
                else:
                    workbook = "数据预处理结果.xlsx"
                    headers = ["时刻", "处理前", "处理后"]
                    rows = [[0, 2, 1], [1, 4, 3]]
                    plot.BEFORE_HEADER, plot.AFTER_HEADER = headers[1:]
                    plot.Y_LABEL = "温度变化 / K"
                    plot.BEFORE_LABEL, plot.AFTER_LABEL = "处理前温度变化", "处理后温度变化"
                    plot.SERIES_COLORS = ((.2, .4, .6), (.7, .3, .1))
                    labels = [plot.X_LABEL, plot.Y_LABEL, plot.BEFORE_LABEL, plot.AFTER_LABEL]
                self._book(directory / workbook, headers, rows)
                plot.EXPORT_FILE = name + ".svg"
                output = directory / plot.EXPORT_FILE
                try:
                    with mock.patch.object(plt, "show"), matplotlib.rc_context({"svg.fonttype": "path"}):
                        output.write_bytes(b"prior export")
                        plot.FONT_FAMILY = "DejaVu Sans"
                        with self.assertRaisesRegex(UserWarning, "Glyph"):
                            plot.main()
                        self.assertEqual(output.read_bytes(), b"prior export")
                        plot.FONT_FAMILY = family

                        def failed_export(path, **kwargs):
                            Path(path).write_bytes(b"incomplete image")
                            raise OSError("export interrupted")

                        before = set(directory.iterdir())
                        with mock.patch("matplotlib.figure.Figure.savefig", side_effect=failed_export):
                            with self.assertRaisesRegex(OSError, "export interrupted"):
                                plot.main()
                        self.assertEqual(output.read_bytes(), b"prior export")
                        self.assertEqual(set(directory.iterdir()), before)
                        with mock.patch("matplotlib.figure.Figure.savefig",
                                        side_effect=lambda path, **kwargs: Path(path).touch()):
                            with self.assertRaisesRegex(OSError, "No Figure data"):
                                plot.main()
                        self.assertEqual(output.read_bytes(), b"prior export")
                        self.assertEqual(set(directory.iterdir()), before)
                        plot.main()
                        plot.EXPORT_FILE = name + ".png"
                        plot.main()
                        pixels = mpl_image.imread(directory / plot.EXPORT_FILE)
                        self.assertGreater(float(pixels[..., :3].std()), .01)
                        keep_ci_sample(directory / plot.EXPORT_FILE)
                    assert_svg_labels(self, output, labels, family)
                finally:
                    plt.close("all")

    def test_selected_formula_cache_and_true_blank_in_both_templates(self):
        plot, prep = module("q1_plot"), module("data_process")
        sheet = "逐时结果"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.xlsx"
            self._book(path, ["t", "before", "after", "explore"], [
                [0, 0, 3, "=1+2"], [1, None, None], [2, "=1+2", "=1-1"],
            ])
            # openpyxl writes formulas without results. Insert genuine OOXML numeric caches.
            cached = path.with_name("cached.xlsx")
            with ZipFile(path) as src, ZipFile(cached, "w") as target:
                for entry in src.infolist():
                    data = src.read(entry)
                    if entry.filename == "xl/worksheets/sheet1.xml":
                        xml = ElementTree.fromstring(data)
                        for coordinate, value in (("B4", "3"), ("C4", "0")):
                            cell = xml.find(f".//{{*}}c[@r='{coordinate}']")
                            self.assertIsNotNone(cell.find("{*}f"))
                            cell.find("{*}v").text = value
                        data = ElementTree.tostring(xml)
                    target.writestr(entry, data)
            for header, expected in [("before", [0, np.nan, 3]), ("after", [3, np.nan, 0])]:
                with self.subTest(header=header):
                    x, y = plot.read_xy(cached, sheet, "t", header, allow_y_missing=True)
                    np.testing.assert_array_equal(x, [0, 1, 2])
                    np.testing.assert_array_equal(y, expected)
            x, before, after = prep.read_before_after(cached, sheet, "t", "before", "after",
                                                       allow_missing_headers=("before", "after"))
            np.testing.assert_array_equal(x, [0, 1, 2])
            np.testing.assert_array_equal(before, [0, np.nan, 3])
            np.testing.assert_array_equal(after, [3, np.nan, 0])

    def test_sparse_sheet_without_dimensions_preserves_a_trailing_blank(self):
        plot, prep = module("q1_plot"), module("data_process")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "streamed.xlsx"
            book = Workbook(write_only=True)
            sheet = book.create_sheet("trace")
            sheet.append(["t", "before", "after"])
            sheet.append([0, 0, 3])
            sheet.append([1, 2])
            book.save(path)
            _, y = plot.read_xy(path, "trace", "t", "after", allow_y_missing=True)
            _, _, after = prep.read_before_after(path, "trace", "t", "before", "after",
                                                 allow_missing_headers=("after",))
            np.testing.assert_array_equal(y, [3, np.nan])
            np.testing.assert_array_equal(after, [3, np.nan])

    def test_uncached_formula_identifies_the_selected_coordinate_and_layer(self):
        plot, prep = module("q1_plot"), module("data_process")
        sheet = "逐时结果"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "uncached.xlsx"
            for column, header in enumerate(("t", "before", "after")):
                with self.subTest(header=header):
                    row = [1, 2, 3]
                    row[column] = "=1+2"
                    self._book(path, ["t", "before", "after"], [[0, 0, 0], row])
                    where = f"{sheet}!{'ABC'[column]}3.*{header}, row 3.*numeric cache.*plot layer "
                    series = "after" if column == 2 else "before"
                    with self.assertRaisesRegex(ValueError, where + series):
                        plot.read_xy(path, sheet, "t", series, allow_y_missing=True)
                    prep_layer = "before/after" if column == 0 else header
                    with self.assertRaisesRegex(ValueError, where + prep_layer):
                        prep.read_before_after(path, sheet, "t", "before", "after",
                                               allow_missing_headers=("before", "after"))
                    if column == 1:
                        _, unaffected = plot.read_xy(path, sheet, "t", "after")
                        np.testing.assert_array_equal(unaffected, [0, 3])

    def test_raw_duplicate_headers_do_not_get_silently_renamed(self):
        plot = module("q1_plot")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.xlsx"
            self._book(path, ["时间", "时间", "能耗"], [[0, 0, 5.2]])
            with self.assertRaisesRegex(ValueError, "duplicate"):
                plot.read_xy(path, "逐时结果", "时间", "能耗")

    def test_result_figure_rejects_identical_x_y_headers(self):
        plot = module("q1_plot")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "one_column.xlsx"
            self._book(path, ["时刻", "能耗"], [[0, 2.], [1, 3.]])
            with self.assertRaisesRegex(ValueError, "distinct"):
                plot.read_xy(path, "逐时结果", "能耗", "能耗")

    def test_result_figure_missing_tokens_preserve_real_zeros(self):
        plot = module("q1_plot")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing_tokens.xlsx"
            self._book(path, ["时刻", "误差率"], [
                [0, "缺测"], [1, 0.], [2, 2.5],
            ])
            with mock.patch.object(plot, "MISSING_TOKENS", ("0",)):
                with self.assertRaisesRegex(ValueError, "finite number"):
                    plot.read_xy(path, "逐时结果", "时刻", "误差率",
                                 allow_y_missing=True)
            with mock.patch.object(plot, "MISSING_TOKENS", ("缺测", "缺测")):
                with self.assertRaisesRegex(ValueError, "unique"):
                    plot.read_xy(path, "逐时结果", "时刻", "误差率",
                                 allow_y_missing=True)
            with mock.patch.object(plot, "MISSING_TOKENS", ("缺测",)):
                x, y = plot.read_xy(path, "逐时结果", "时刻", "误差率",
                                    allow_y_missing=True)
                self.assertEqual(x.tolist(), [0., 1., 2.])
                self.assertTrue(np.isnan(y[0]))
                self.assertEqual(y[1:].tolist(), [0., 2.5])

    def test_missing_analysis_workbook_fails_without_main_fallback(self):
        plot = module("q1_plot")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "问题一结果深化分析.xlsx"
            with self.assertRaises(FileNotFoundError):
                plot.read_xy(path, "逐时结果", "时刻", "误差率")

    def test_project_preprocessing_only_consumes_recorded_workbook(self):
        plot = module("data_process")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "数据预处理结果.xlsx"
            self._book(path, ["时刻", "处理前", "处理后"], [
                [0, 12, 10], [1, None, 13], [2, 15, 14],
            ])
            with self.assertRaisesRegex(ValueError, "missing"):
                plot.read_before_after(
                    path, "逐时结果", "时刻", "处理前", "处理后"
                )
            x, before, after = plot.read_before_after(
                path, "逐时结果", "时刻", "处理前", "处理后",
                allow_missing_headers=("处理前",),
            )
            self.assertEqual(x, [0.0, 1.0, 2.0])
            self.assertTrue(np.isnan(before[1]))
            self.assertEqual(after, [10.0, 13.0, 14.0])

            self.assertEqual(plot.recorded_order(
                [2., 0., 1.], [12., 10., 11.], [9., 7., 8.],
                sort_by_x=True, sort_reason="recorded chronological order",
            ), ([0., 1., 2.], [10., 11., 12.], [7., 8., 9.]))
            with self.assertRaisesRegex(ValueError, "unique"):
                plot.recorded_order(
                    [1., 1.], [2., 3.], [4., 5.],
                    sort_by_x=True, sort_reason="chronology",
                )
            self.assertEqual(
                plot.visible_marker_indices([1., float("nan"), 3., float("nan"), 5.],
                                            connected=True, every=10),
                [0, 2, 4],
            )
            self.assertEqual(
                plot.visible_marker_indices([1., float("nan"), 3.],
                                            connected=False, every=10),
                [0, 1, 2],
            )

    def test_preprocessing_declared_missing_tokens_are_strict(self):
        plot = module("data_process")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "数据预处理结果.xlsx"
            self._book(path, ["时刻", "处理前", "处理后"],
                       [[0, "缺测", 3.], [1, 4., 5.]])
            with self.assertRaisesRegex(ValueError, "not numeric"):
                plot.read_before_after(
                    path, "逐时结果", "时刻", "处理前", "处理后",
                    allow_missing_headers=("处理前",),
                )
            x, before, after = plot.read_before_after(
                path, "逐时结果", "时刻", "处理前", "处理后",
                allow_missing_headers=("处理前",), missing_tokens=("缺测",),
            )
            self.assertTrue(np.isnan(before[0]))
            self.assertEqual((x, after), ([0., 1.], [3., 5.]))
            with self.assertRaisesRegex(ValueError, "finite number"):
                plot.read_before_after(
                    path, "逐时结果", "时刻", "处理前", "处理后",
                    allow_missing_headers=("处理前",), missing_tokens=("0",),
                )
            with self.assertRaisesRegex(ValueError, "unique"):
                plot.read_before_after(
                    path, "逐时结果", "时刻", "处理前", "处理前",
                )



    def test_result_figure_text_nan_requires_explicit_missing_token(self):
        plot = module("q1_plot")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "text_nan.xlsx"
            self._book(path, ["时刻", "误差率"], [[0, "NaN"], [1, 0.], [2, 2.5]])
            with self.assertRaisesRegex(ValueError, "text NaN"):
                plot.read_xy(path, "逐时结果", "时刻", "误差率",
                             allow_y_missing=True)
            with mock.patch.object(plot, "MISSING_TOKENS", ("NaN",)):
                x, y = plot.read_xy(path, "逐时结果", "时刻", "误差率",
                                    allow_y_missing=True)
            self.assertEqual(x.tolist(), [0., 1., 2.])
            self.assertTrue(np.isnan(y[0]))
            self.assertEqual(y[1:].tolist(), [0., 2.5])

    def test_preprocessing_text_nan_requires_explicit_missing_token(self):
        plot = module("data_process")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "text_nan_preprocessing.xlsx"
            self._book(path, ["时刻", "处理前", "处理后"],
                       [[0, "NaN", 3.], [1, 0., 5.]])
            with self.assertRaisesRegex(ValueError, "text NaN"):
                plot.read_before_after(
                    path, "逐时结果", "时刻", "处理前", "处理后",
                    allow_missing_headers=("处理前",),
                )
            x, before, after = plot.read_before_after(
                path, "逐时结果", "时刻", "处理前", "处理后",
                allow_missing_headers=("处理前",), missing_tokens=("NaN",),
            )
            self.assertEqual((x, after), ([0., 1.], [3., 5.]))
            self.assertTrue(np.isnan(before[0]))
            self.assertEqual(before[1], 0.)


if __name__ == "__main__":
    unittest.main()
