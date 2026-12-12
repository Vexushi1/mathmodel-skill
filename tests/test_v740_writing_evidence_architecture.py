import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestWritingEvidenceArchitecture(unittest.TestCase):

    def test_long_proofs_can_break_pages_and_the_example_keeps_three_levels(self):
        template = ROOT / "templates/latex/cumcm/hsk"
        preamble = (template / "config/preamble.tex").read_text(encoding="utf-8")
        self.assertLess(preamble.index(r"{\end{proposition}\end{tcolorbox}}"),
                        preamble.index(r"\newenvironment{hskproof}"))
        question = (template / "sections/07_question2.tex").read_text(encoding="utf-8")
        self.assertGreaterEqual(question.count(r"\subsubsection{"), 4)
        self.assertNotIn(r"\paragraph{", question)
        self.assertNotIn(r"\subparagraph{", question)

    def test_construction_examples_explain_search_reduction_and_root_conditions(self):
        path = ROOT / "modules/05_writing/references/model_construction_solution_rationale_examples.md"
        examples = path.read_text(encoding="utf-8")
        bracket = examples.split("## 定位边界前检查求根条件\n", 1)[1].split("\n## ", 1)[0]
        reduced = examples.split("## 说明缩域保留了什么\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("区间内至少有一个根", bracket)
        self.assertIn("相切", bracket)
        self.assertIn("保持可行性和目标值", reduced)
        self.assertIn("候选范围内最好的可行值", reduced)

    def test_framework_remembers_evidence_placement_without_copying_manual(self):
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        for token in (
            "### 核心公式 Trace", "### Citation Evidence", "正文章节与交付映射", "图表证据链",
            "Terminology Registry", "Numeric Profile", "Title Claim Gate", "Paper Fragment Dependency Map",
        ):
            self.assertIn(token, text)
        self.assertNotIn("问题背景通常 1 个自然段", text)


if __name__ == "__main__":
    unittest.main()
