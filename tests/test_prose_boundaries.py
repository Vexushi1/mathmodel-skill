"""Check visible abstract text, keyword groups and active TeX boundaries."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_paper_prose as audit


class ProseBoundaries(unittest.TestCase):
    def codes(self, text):
        return {row.code for row in audit.audit_text(text)}

    def test_keywords_keep_formatted_words(self):
        for form in (r"\keywords {%s}", r"\begin{keywords}%s\end{keywords}"):
            words = r"\textbf{流量}；\emph{\textit{热扩散}}"
            with self.subTest(form=form):
                self.assertIn("keyword_count", self.codes(form % words))
                self.assertNotIn("keyword_count", self.codes(form % (words + r"\quad 预测")))
                self.assertIn("keyword_count", self.codes(form % ""))

    def test_keyword_examples_do_not_override_actual_count(self):
        text = r"\verb|\keywords{一，二，三}| \keywords{少数、类别}"
        self.assertIn("keyword_count", self.codes(text))
        self.assertNotIn("keyword_count", self.codes(r"\\keywords{示例}\keywords{一、二、三}"))

    def test_abstract_flags_equations_but_preserves_units_and_bold_question(self):
        def abstract(content):
            return self.codes(r"\begin{abstract}\textbf{针对问题一，}" + content + r"\end{abstract}")
        for text in (r"质量为 \(2\,\mathrm{kg}\)。", r"温度为 $25^\circ\mathrm{C}$。", r"\verb|\[x=1\]|"):
            with self.subTest(text=text):
                self.assertFalse({code for code in abstract(text) if code.startswith("abstract_contains_")})
        for text in (r"\(x=2\)", r"$x\leq 7$", r"\begin{multline}x=1\end{multline}"):
            with self.subTest(text=text):
                self.assertTrue(any(code.startswith("abstract_contains_") for code in abstract(text)))

    def test_list_items_are_paragraphs(self):
        sentence = "这里说明材料表面蒸发与内部扩散如何影响临界时刻。"
        for separator, count in ((r"\item[乙]", 2), (r"\itemize", 1), (r"\\item", 1)):
            with self.subTest(separator=separator):
                text = r"\item " + sentence + separator + sentence
                self.assertEqual(len(audit._plain_paragraphs(text)), count)

    def test_next_chapter_cannot_supply_missing_result(self):
        question = r"\section{问题一模型建立及求解}\subsection{模型求解}计算。"
        result = r"\subsection{模型求解结果与分析}得到 5 台。"
        self.assertNotIn("missing_solution_result_section", self.codes(question + result))
        for end in (r"\section*{评价}", r"\bibliography{papers}", r"\begin{thebibliography}{9}"):
            with self.subTest(end=end):
                self.assertIn("missing_solution_result_section", self.codes(question + end + result))
