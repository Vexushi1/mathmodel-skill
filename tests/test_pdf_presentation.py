"""PDF preflight fixtures use only pypdf, including the Chinese glyph map."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_pdf_presentation as audit

PROFILES = ROOT / "config/competition_profiles.yaml"
ABSTRACT = "双站采样分析 摘要 峰值为16。关键词：站点、峰值、时刻"
USED = "本参赛队在竞赛过程中使用了AI工具，主要用于校对，详细使用情况见支撑材料。"
UNUSED = "本参赛队在竞赛过程中未使用任何AI工具。"
PREFACE = ("承诺书", "编号专用页")
DETAIL = "AI工具使用详情.pdf"


def declaration(text=UNUSED):
    return f"AI工具使用声明{text}参考文献"


def stream(data):
    item = DecodedStreamObject()
    item.set_data(data)
    return item


def entries(**kwargs):
    return DictionaryObject({NameObject("/" + name): NameObject("/" + value) if isinstance(value, str) else value
                             for name, value in kwargs.items()})


def paper(*pages, author=None, x=12, crop=None):
    writer = PdfWriter()
    if author:
        writer.add_metadata({"/Author": author})
    for text in pages:
        page = writer.add_blank_page(width=800, height=500)
        if crop:
            page.cropbox.upper_right = crop
        if text is None:
            continue
        if isinstance(text, bytes):
            image = stream(b"\x01")
            image.update(entries(Type="XObject", Subtype="Image", Width=NumberObject(1), Height=NumberObject(1),
                                 ColorSpace="DeviceGray", BitsPerComponent=NumberObject(8)))
            page[NameObject("/Resources")] = entries(XObject=entries(Im=image))
            page[NameObject("/Contents")] = stream(text)
            continue
        chars = "".join(dict.fromkeys(text))
        cmap = ("1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
                f"{len(chars)} beginbfchar\n"
                + "".join(f"<{i+65:02X}> <{ord(c):04X}>\n" for i, c in enumerate(chars))
                + "endbfchar\n")
        font = entries(Type="Font", Subtype="Type1", BaseFont="Helvetica", Encoding="WinAnsiEncoding",
                       ToUnicode=stream(cmap.encode("ascii")))
        page[NameObject("/Resources")] = entries(Font=entries(F1=font))
        encoded = "".join(f"{chars.index(c)+65:02X}" for c in text)
        page[NameObject("/Contents")] = stream(f"BT /F1 12 Tf {x} 80 Td <{encoded}> Tj ET".encode("ascii"))
    data = io.BytesIO()
    writer.write(data)
    return data.getvalue()


class PdfPresentationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pdf = self.root / "paper.pdf"
        self.pdf.write_bytes(paper(ABSTRACT, declaration()))
        self.zip = self.root / "support.zip"

    def check(self, **options):
        return audit.audit_pdf_presentation(self.pdf, profiles=PROFILES, **options)

    def codes(self, **options):
        return {f["code"] for f in self.check(**options)["findings"]}

    def contest(self, **options):
        return self.codes(cumcm_edition=2026, **options)

    def test_unused_used_missing_duplicate_and_bad_detail(self):
        self.assertEqual(self.contest(ai_use="unused"), set())
        self.assertEqual(self.contest(), {"ai_facts"})
        self.pdf.write_bytes(paper(ABSTRACT, declaration(USED)))
        self.assertEqual(self.contest(ai_use="used"), {"support_missing"})
        self.assertIn("ai_conflict", self.contest(ai_use="unused"))
        detail = paper("使用记录")
        for names, data, expected in (
            (["说明.pdf"], detail, {"ai_detail_count"}),
            ([DETAIL, "sub/" + DETAIL], detail, {"ai_detail_count"}),
            ([DETAIL], b"broken", {"support_invalid"}),
            ([DETAIL], paper(None), {"ai_detail_empty"}),
            ([DETAIL], detail, set()),
        ):
            with self.subTest(names=names):
                with zipfile.ZipFile(self.zip, "w") as bundle:
                    for name in names:
                        bundle.writestr(name, data)
                self.assertEqual(self.contest(ai_use="used", support_zip=self.zip), expected)
        self.pdf.write_bytes(paper(ABSTRACT, declaration()))
        self.assertEqual(self.contest(ai_use="unused", support_zip=self.zip), {"unexpected_ai_detail"})

    def test_edition_and_declaration_scope(self):
        for text in ("待确认", USED + UNUSED, UNUSED + UNUSED, UNUSED + "实际使用了AI工具。", USED.replace("校对", "【据实填写】"), " "):
            with self.subTest(text=text):
                self.pdf.write_bytes(paper(ABSTRACT, declaration(text)))
                self.assertIn("ai_declaration", self.contest(ai_use="unused"))
        self.assertEqual(self.codes(cumcm_edition=2025), {"edition_unverified"})
        self.assertEqual(self.codes(ai_use="used"), {"edition_required"})
        self.assertEqual(self.codes(), set())

    def test_template_keyword_heading_and_lone_page_number(self):
        self.pdf.write_bytes(paper("双站摘要关键词：负荷、峰时、误差1", declaration()))
        self.assertIn("abstract_title", self.contest(ai_use="unused"))
        for label in ("关键字", "关键词"):
            self.pdf.write_bytes(paper("双站摘要正文" + label + "：负荷、峰时、误差1", declaration()))
            self.assertEqual(self.contest(ai_use="unused"), set())
            self.pdf.write_bytes(paper("双站摘要正文" + label + "：1", declaration()))
            self.assertIn("keywords", self.contest(ai_use="unused"))

    def test_split_keywords_and_identity_matches(self):
        self.pdf.write_bytes(paper("标题摘要第一段", "关键词：对照、峰时、样本", "实验学校", author="实验学校"))
        result = self.check(identity=["实验学校"])
        self.assertEqual({item["code"] for item in result["findings"]},
                         {"keywords", "identity_text", "identity_metadata", "author_metadata"})
        self.assertNotIn("实验学校", str(result))
        self.assertNotIn("page_review", result)

    def test_nested_figure_uses_its_own_image_and_accumulated_transforms(self):
        writer = PdfWriter()
        page = writer.add_blank_page(width=800, height=500)
        image = stream(b"\x01")
        image.update(entries(Type="XObject", Subtype="Image", Width=NumberObject(1), Height=NumberObject(1),
                             ColorSpace="DeviceGray", BitsPerComponent=NumberObject(8)))

        def form(data, children, offset):
            obj = stream(data)
            obj.update(entries(Type="XObject", Subtype="Form", Resources=entries(XObject=children),
                               BBox=ArrayObject(map(NumberObject, [0, 0, 200, 100])),
                               Matrix=ArrayObject(map(NumberObject, [1, 0, 0, 1, offset, 0]))))
            return writer._add_object(obj)

        inner = form(b"q 20 0 0 20 10 0 cm /Im Do Q", entries(Im=writer._add_object(image)), 5)
        outer = form(b"q 2 0 0 1 0 0 cm /Im Do Q", entries(Im=inner), 20)
        page[NameObject("/Resources")] = entries(XObject=entries(Fig=outer))
        # Right edge is x + 20 + 2 * (5 + 10 + 20), not the form's bounding box.
        for x, expected in ((710, {"graphical_page"}), (717, {"outside_crop", "graphical_page"})):
            page[NameObject("/Contents")] = stream(f"q 1 0 0 1 {x} 0 cm /Fig Do Q".encode())
            with self.pdf.open("wb") as file:
                writer.write(file)
            self.assertEqual(self.codes(), expected)

    def test_graphics_blank_and_outside_coordinates(self):
        self.pdf.write_bytes(paper(None, b"q 20 0 0 20 8 40 cm /Im Do Q",
                                   b"0 0 30 30 re f", "文字", b"q 30 0 0 20 790 40 cm /Im Do Q", x=-30))
        report = self.check()
        self.assertEqual(report["electronic"]["page_count"], 5)
        self.assertEqual({(f["code"], f["page"]) for f in report["findings"]}, {
            ("blank_page", 1), ("graphical_page", 2), ("graphical_page", 3),
            ("outside_crop", 4), ("outside_crop", 5), ("graphical_page", 5)})
        self.pdf.write_bytes(paper("正文", crop=(901, 500)))
        self.assertIn("invalid_page_box", self.codes())

    def test_ai_detail_identity_and_paper_copy(self):
        self.pdf.write_bytes(paper(ABSTRACT, declaration(USED)))
        for detail, code in ((self.pdf.read_bytes(), "ai_detail_is_paper"),
                             (paper("实验学校", author="实验学校"), "identity_text")):
            with zipfile.ZipFile(self.zip, "w") as bundle:
                bundle.writestr(DETAIL, detail)
            result = self.check(cumcm_edition=2026, ai_use="used", support_zip=self.zip, identity=["实验学校"])
            self.assertIn((code, "support"), {(f["code"], f["variant"]) for f in result["findings"]})
            self.assertNotIn("实验学校", str(result))
        self.pdf.write_bytes(paper(ABSTRACT, declaration("待确认")))
        self.assertNotIn("unexpected_ai_detail", self.contest(support_zip=self.zip))

    def test_each_version_checks_pages_and_declaration(self):
        printed = self.root / "print.pdf"
        printed.write_bytes(paper(*PREFACE, ABSTRACT, declaration(USED), crop=(720, 500)))
        result = self.check(cumcm_edition=2026, ai_use="unused", print_pdf=printed)
        self.assertEqual(result["comparison"]["different_layout_pages"], [1, 2])
        self.assertIn(("ai_conflict", "print"), {(f["code"], f["variant"]) for f in result["findings"]})
        self.pdf.write_bytes(paper(ABSTRACT, *PREFACE, "4", declaration()))
        self.assertEqual(self.contest(ai_use="unused"), {"unexpected_preface", "blank_page"})

    def test_log_and_cli(self):
        log = self.pdf.with_suffix(".log")
        self.assertEqual(self.codes(log=log), {"log_missing"})
        log.write_text("Overfull \\hbox (2.1pt too wide) at lines 3--4\nThere were undefined references.")
        result = self.check()
        self.assertEqual(result["status"], "blocking")
        self.assertEqual(result["electronic"]["log"]["overfull_details"][0]["lines"], [3, 4])
        self.assertEqual(self.codes(), {"overfull", "compile_errors"})
        self.pdf.write_bytes(b"broken")
        output = io.StringIO()
        with patch.object(sys, "argv", ["audit_pdf_presentation.py", str(self.pdf)]), redirect_stdout(output):
            self.assertEqual(audit.main(), 2)
        self.assertEqual(json.loads(output.getvalue())["findings"][0]["code"], "pdf_unreadable")

    def test_shared_pages_without_compile_provenance(self):
        printed = self.root / "print.pdf"
        printed.write_bytes(paper(*PREFACE, ABSTRACT, declaration()))
        self.assertEqual(self.contest(ai_use="unused", print_pdf=printed), {"source_unverified"})
        printed.write_bytes(paper(*PREFACE, ABSTRACT.replace("16", "17"), declaration()))
        result = self.check(cumcm_edition=2026, ai_use="unused", print_pdf=printed)
        self.assertEqual(result["comparison"]["different_text_pages"], [1])
        self.assertIsNone(result["comparison"]["same_source"])
        printed.write_bytes(paper(ABSTRACT))
        self.assertIn("print_preface", self.contest(ai_use="unused", print_pdf=printed))

    def test_verified_common_body_permits_only_preface_switch(self):
        def fixture(pdf, preface, body):
            source = pdf.with_suffix(".tex")
            source.write_text(r"\documentclass" + preface + r"{cumcmthesis}" + "\n" + body, encoding="utf-8")
            log = pdf.with_suffix(".log")
            log.write_text("ok")
            report = {"source_files": [{"path": source.name, "sha256": audit.latex.sha256_file(source)}],
                      "pdf_sha256": audit.latex.sha256_file(pdf), "log_sha256": audit.latex.sha256_file(log)}
            (source.parent / "compile_report.yaml").write_text(yaml.safe_dump(report), encoding="utf-8")
            return source

        printed = self.root / "print" / "paper.pdf"
        printed.parent.mkdir()
        printed.write_bytes(paper(*PREFACE, ABSTRACT, declaration()))
        main = fixture(self.pdf, "[withoutpreface]", "same")
        print_main = fixture(printed, "", "same")
        args = dict(ai_use="unused", print_pdf=printed, main=main, print_main=print_main)
        self.assertIn("compile_proof", self.contest(**args))
        with patch.object(audit.latex, "verify_compile_report", return_value=[]):
            self.assertEqual(self.contest(**args), set())
            fixture(printed, "", "different")
            self.assertEqual(self.contest(**args), {"source_mismatch"})
            printed.write_bytes(paper(*PREFACE, ABSTRACT, "different"))
            self.assertIn("compile_proof", self.contest(**args))


if __name__ == "__main__":
    unittest.main()
