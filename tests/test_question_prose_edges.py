from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_v8_writing_surface as surface
from latex_delivery import inspect_log


class QuestionProseEdges(unittest.TestCase):
    def codes(self, text):
        return [item.code for item in surface.audit_text(text)]

    def test_only_solution_steps_with_prose_count(self):
        text = r"""\section{问题四模型建立及求解}
\subsection{调度模型的建立}\subsubsection{约束}每台只能服务一站。
\subsection{模型求解}
% \subsubsection{注释}不计入。
\subsubsection{需求换算}分别向上取整。
\subsubsection{空节}\label{sec:x}\paragraph{更细一层}这段不计入三级标题。
\subsubsection{峰值筛选}取三个时段的最大值。
\subsection{模型求解结果与分析}\subsubsection{成本}最低需要五台。"""
        row, = surface.solution_steps(text, surface.load_policy())
        self.assertEqual(row["titles"], ["需求换算", "峰值筛选"])
        self.assertEqual(row["empty"], ["空节"])
        self.assertIn("empty_solution_step", self.codes(text))
        simple = r"\section{问题一模型建立及求解}\subsection{模型求解}两边相加得到总数。"
        self.assertNotIn("empty_solution_step", self.codes(simple))
        base = Path(__file__).resolve().parents[1] / "templates/latex/cumcm/hsk/sections"
        fourth = (base / "08_question3.tex").read_text(encoding="utf-8").replace("问题三", "问题四")
        rows = surface.solution_steps(fourth, surface.load_policy())
        self.assertEqual(len(rows[0]["titles"]), 2)
        self.assertFalse(rows[0]["empty"])

    def test_bridge_is_evaluated_for_each_question(self):
        def block(q, sentence):
            return (r"\section{问题" + q + "模型建立及求解}"
                    r"\subsection{模型求解结果与分析}" + sentence +
                    r"\subsection{灵敏度分析}逐项改变单台能力。")
        first = block("一", "提高单台能力后还能省一台吗？")
        second = block("二", "最低需要五台。")
        self.assertNotIn("result_validation_bridge_risk", self.codes(first))
        for text in (first + second, second + first):
            risks = [f for f in surface.audit_text(text) if f.code == "result_validation_bridge_risk"]
            self.assertEqual(len(risks), 1)
            self.assertIn("问题二", risks[0].evidence)
        self.assertIn("result_validation_bridge_risk",
                      self.codes(second.replace("最低需要五台。", "最低需要五台。%仍有风险\n")))

    def test_boundaries_and_subsection_roles(self):
        tex = (r"\section{问题十模型建立及求解}\subsection{模型求解结果与分析}"
               r"采用遗传算法得到五台的配置。")
        for end in (r"\section{模型的评价与推广}", r"\section*{参考文献}",
                    r"\appendix", r"\begin{thebibliography}{2}", r"\printbibliography"):
            tail = end + r"\subsection{模型求解}采用遗传算法。\subsection{模型检验}"
            self.assertEqual(surface.question_sections(tex + tail), surface.question_sections(tex))
            self.assertEqual(self.codes(tex + tail), [])
        step = r"\subsection{模型求解}\subsubsection{设备分配}采用遗传算法。"
        self.assertCountEqual(self.codes(tex + step),
                              ["question_stage_order_risk", "solver_first_narrative"])
        self.assertNotIn("solver_first_narrative", self.codes(tex + step.replace(
            "采用遗传算法。", "设备配置包含整数决策变量，采用遗传算法。")))

    def test_terms_and_list_boundaries(self):
        normal = "A widely accepted decision support system uses support vector machines and model updates."
        self.assertNotIn("workflow_vocabulary_leak", self.codes(normal))
        for state in ("状态为support", "处置 reject", "accepted", "status=modify", "主工作簿"):
            self.assertIn("workflow_vocabulary_leak", self.codes(normal + "\n" + state))
        items = r"\begin{enumerate}\item “站点”\item “设备”\item “订单”\end{enumerate}"
        self.assertNotIn("decorative_quote_density", self.codes(items))
        self.assertIn("decorative_quote_density", self.codes(items.replace(r"\item", "")))

    def test_alignment_error_and_overflow_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp, "main.log")
            log.write_text("! Extra alignment tab has been changed to \\cr.\n"
                           "./main.tex:18: Misplaced alignment tab character &.\n"
                           "Overfull \\hbox (1.25pt too wide) in paragraph at lines 12--14\n"
                           "./q2.tex:22: Overfull \\vbox (2.0pt too high) has occurred while \\output is active\n",
                           encoding="utf-8")
            result = inspect_log(log)
            self.assertEqual(result["fatal_errors"], 2)
            self.assertEqual(result["overfull_boxes"], 2)
            self.assertEqual(result["overfull_details"][0]["lines"], [12, 14])
            self.assertEqual(result["overfull_details"][1]["excess_pt"], 2.0)
            self.assertEqual(result["overfull_details"][1]["source"], "./q2.tex")
            log.write_text("正常排版。\n", encoding="utf-8")
            self.assertEqual(inspect_log(log)["fatal_errors"], 0)
