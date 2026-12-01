from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LATEX_ADAPTER = ROOT / "modules" / "05_writing" / "latex.md"
CUMCM_MAIN = ROOT / "templates" / "latex" / "cumcm" / "hsk" / "hsk_main.tex"
sys.path.insert(0, str(ROOT / "scripts"))
from audit_latex_project import discover_tex_graph, flatten_tex
from instantiate_latex_project import instantiate


class TestV871ActiveReleaseLabelHygiene(unittest.TestCase):
    def test_active_latex_adapter_title_is_release_neutral(self):
        first_line = LATEX_ADAPTER.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual("# Module 05B：LaTeX Adapter", first_line)
        self.assertIsNone(re.search(r"v\d+\.\d+(?:\.\d+)?", first_line, flags=re.I))

    def test_latex_adapter_preserves_history_as_explicit_provenance(self):
        text = LATEX_ADAPTER.read_text(encoding="utf-8")
        self.assertIn("architecture introduced in v8.0.1", text)
        self.assertIn("当前 Skill release 版本只由活动 release carriers", text)

    def test_cumcm_main_old_release_number_is_provenance_not_current_carrier(self):
        text = CUMCM_MAIN.read_text(encoding="utf-8")
        self.assertNotIn("% v8.0.1 A196-inspired canonical template:", text)
        self.assertIn("layout lineage: introduced in v8.0.1", text)
        self.assertIn("provenance only", text)
        self.assertIn("current Skill release is declared by active release carriers", text)

    def test_other_active_template_headers_are_release_neutral(self):
        for contest in ("电工杯", "MCM"):
            with self.subTest(contest=contest), tempfile.TemporaryDirectory() as temp:
                result = instantiate(Path(temp) / "draft", competition=contest)
                text = Path(result["main"]).read_text(encoding="utf-8")
                self.assertNotRegex(text.splitlines()[0], r"(?i)\bv\d+\.\d+(?:\.\d+)?\b")
                self.assertIn("current Skill release is declared by active release carriers", text)
                self.assertEqual(result["competition"], contest)

    def test_diangong_generic_template_does_not_assert_ai_use(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "draft"
            result = instantiate(project, competition="电工杯", edition="2026")
            main = Path(result["main"])
            files, issues = discover_tex_graph(main)
            self.assertEqual(issues, [])
            slot = project / "sections/10_ai_tool_statement.tex"
            self.assertTrue(slot.is_file())
            self.assertNotIn(slot, files)
            self.assertFalse(result["ai_disclosure_active"])
            active = flatten_tex(main, files)
            self.assertNotIn(r"\section*{AI工具使用声明}", active)
            self.assertNotIn("本参赛队在论文撰写、程序开发与结果整理过程中合理使用了 AI", active)


if __name__ == "__main__":
    unittest.main()
