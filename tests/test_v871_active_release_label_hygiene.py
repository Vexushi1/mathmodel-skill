from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LATEX_ADAPTER = ROOT / "modules" / "05_writing" / "latex.md"
sys.path.insert(0, str(ROOT / "scripts"))
from audit_latex_project import discover_tex_graph, flatten_tex
from instantiate_latex_project import instantiate


class TestV871ActiveReleaseLabelHygiene(unittest.TestCase):
    def test_active_latex_adapter_title_is_release_neutral(self):
        first_line = LATEX_ADAPTER.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual("# Module 05B：LaTeX Adapter", first_line)
        self.assertIsNone(re.search(r"v\d+\.\d+(?:\.\d+)?", first_line, flags=re.I))

    def test_unverified_edition_does_not_assert_ai_use(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve() / "draft"
            result = instantiate(project, competition="电工杯", edition="2026", template_smoke=True)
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
