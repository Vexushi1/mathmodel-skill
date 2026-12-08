from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestNaturalPaperFlow(unittest.TestCase):

    def test_framework_remembers_current_project_writing_choices(self):
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        for token in (
            "v0.8-project-memory", "### 当前写作选择", "正文总体结构",
            "共享基础与跨问递进", "核心模型收束状态", "特殊结构例外",
            "### 核心公式 Trace", "### Citation Evidence", "### Terminology Registry",
            "### Numeric Profile", "#### Title Claim Gate", "### Paper Fragment Dependency Map",
            "### 正文章节与交付映射",
        ):
            self.assertIn(token, text)

    def test_abstract_template_and_workbook_check_use_the_same_action(self):
        template = ROOT / "templates/latex/cumcm/hsk/frontmatter/abstract.tex"
        check = ROOT / "templates/writing/abstract_result_check.md"
        for path in (template, check):
            self.assertIn("paper_writing_protocol.md#撰写固定格式摘要", path.read_text(encoding="utf-8"))
        text = check.read_text(encoding="utf-8")
        self.assertIn("已验收工作簿", text)
        self.assertIn("百分比与百分点", text)


if __name__ == "__main__":
    unittest.main()
