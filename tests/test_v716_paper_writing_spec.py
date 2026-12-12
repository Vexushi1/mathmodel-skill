import importlib.util
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


AUDIT = load_module("audit_v716", ROOT / "scripts/audit_paper_prose.py")


class TestV716PaperWritingSpec(unittest.TestCase):
    def setUp(self):
        self.framework = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")

    def test_framework_preserves_paper_ready_model_identity(self):
        required_fragments = [
            "标准模型类型",
            "正式模型名称（可含题目专属机制）",
            "主要 Model / Solver / Validator 角色",
            "优化目标摘要闭合",
            "问题章节二级/三级小节计划",
            "Headline Claim Evidence Level",
            "Headline Claim Scope",
        ]
        for fragment in required_fragments:
            self.assertIn(fragment, self.framework)

    def test_prose_audit_does_not_review_subsection_count_alone(self):
        independent = r"""
\begin{document}
\section{问题一模型建立及求解}
\subsection{状态变量定义}定义状态和量纲。
\subsection{边界条件构造}给出独立边界条件。
\subsection{控制方程}推导控制方程。
\subsection{数值求解}依据当前结构说明数值求解。
\subsection{求解结果}给出结果并回答设问。
\end{document}
"""
        findings = AUDIT.audit_text(independent)
        self.assertFalse(
            any(x.code == "question_subsection_granularity" for x in findings),
            findings,
        )

        mechanical = r"""
\begin{document}
\section{问题一模型建立及求解}
\subsection{决策变量}定义变量。
\subsection{目标函数}给出目标。
\subsection{约束条件}给出约束。
\subsection{核心模型汇总}重复汇总。
\subsection{求解结果}给出结果。
\end{document}
"""
        mechanical_findings = AUDIT.audit_text(mechanical)
        item = next(
            (x for x in mechanical_findings if x.code == "possible_mechanical_model_subsection_split"),
            None,
        )
        self.assertIsNotNone(item, mechanical_findings)
        self.assertEqual(item.severity, "warning")
        self.assertFalse(
            any(x.code == "question_subsection_granularity" for x in mechanical_findings),
            mechanical_findings,
        )

    def test_core_model_summary_need_not_be_a_named_subsection(self):
        tex = r"""
\begin{document}
\section{问题一模型建立及求解}
\subsection{模型建立}
先定义决策变量，再给出目标函数和约束，最后在同一节末尾汇总最终优化模型。
\subsection{模型求解}采用当前结构匹配的求解器。
\subsection{结果分析}给出关键结果和解释。
\end{document}
"""
        findings = AUDIT.audit_text(tex)
        codes = {x.code for x in findings}
        self.assertNotIn("no_named_core_model_summary", codes)
        self.assertNotIn("missing_solution_result_section", codes)

    def test_framework_pending_objective_and_granularity_require_review(self):
        framework = """
### Q1：测试
- 优化目标摘要闭合：`pending`
- 小节颗粒度：`review_required`
"""
        findings = AUDIT.audit_framework_consistency("\\begin{document}正文\\end{document}", framework)
        codes = {x.code: x.severity for x in findings}
        self.assertEqual(codes["optimization_abstract_objective_pending"], "review_required")
        self.assertEqual(codes["framework_subsection_granularity_pending"], "review_required")

    def test_framework_blocks_explicit_heuristic_global_optimum_scope_conflict(self):
        framework = """
### Q1：测试
- Headline Claim Evidence Level：`HEURISTIC`
- 可入文答案：证明达到全局最优。
"""
        findings = AUDIT.audit_framework_consistency("\\begin{document}正文\\end{document}", framework)
        item = next((x for x in findings if x.code == "heuristic_global_optimum_scope_conflict"), None)
        self.assertIsNotNone(item, findings)
        self.assertEqual(item.severity, "blocking")

    def test_raw_strong_claim_wording_is_warning_not_automatic_semantic_failure(self):
        tex = r"""
\begin{document}
当前方案达到全局最优，并显著提高了目标值。
\end{document}
"""
        findings = AUDIT.audit_text(tex)
        relevant = [x for x in findings if x.code in {"global_optimum_wording", "significance_wording"}]
        self.assertTrue(relevant, findings)
        self.assertTrue(all(x.severity == "warning" for x in relevant), relevant)


if __name__ == "__main__":
    unittest.main()
