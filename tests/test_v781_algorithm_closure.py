from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

from module06_sources import review_text

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class TestV781AlgorithmClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = load_module(
            "v781_framework_validator", ROOT / "scripts/validate_model_paper_framework.py"
        )
        cls.router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
        cls.full_submission = (ROOT / "packs/artifact/full_submission.md").read_text(encoding="utf-8")
        cls.review_module = review_text(ROOT)
        cls.review_pack = (ROOT / "packs/artifact/review.md").read_text(encoding="utf-8")

    @staticmethod
    def framework(mode: str, linked: str = "", trace_mode: str | None = None, *, python_anchor: str = "solve_q1()", trace_status: str = "current", blank_role: bool = False) -> str:
        rows = ""
        if trace_mode is not None:
            role = "" if blank_role else "求解测试问题"
            rows = (
                "### Algorithm Trace\n\n"
                "| Algorithm ID | 小问 | 作用 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | Python 锚点 | 呈现模式 | 状态 |\n"
                "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
                f"| A1 | Q1 | {role} | x | 更新 x | 阶段转换 | F1 | 收敛 | y | {python_anchor} | {trace_mode} | {trace_status} |\n\n"
            )
        linked_line = f"- 关联 Algorithm ID：`{linked}`\n" if linked else "- 关联 Algorithm ID：\n"
        return (
            "# 模型论文框架\n\n"
            "> 本文件只保留当前有效项目事实。\n\n"
            "## 当前有效口径\n\n"
            f"{rows}"
            "## 各问模型与结果\n\n"
            "### Q1：测试\n\n"
            f"- 算法流程呈现：`{mode}`\n"
            f"{linked_line}\n"
            "#### 结果摘要\n\n"
            "Q1.result.current\n\n"
            "## 图表证据链\n\n"
            "## 待办与缺口\n"
        )

    @classmethod
    def shared_framework(cls, anchors: dict[str, str], *, shared_anchor: str = "", extra_rows: str = "") -> str:
        text = cls.framework("stepwise", "A1", "stepwise", python_anchor=shared_anchor)
        shared, questions = text.split("## 各问模型与结果\n\n", 1)
        section, tail = questions.split("## 图表证据链", 1)
        shared = shared.replace("| A1 | Q1 |", "| A1 | Q1/Q2 |")
        if extra_rows:
            shared = shared.rstrip() + "\n" + extra_rows + "\n\n"
        sections = []
        for question in ("Q1", "Q2"):
            current = section.replace("Q1", question)
            current = current.replace(
                "- 关联 Algorithm ID：`A1`\n",
                "- 关联 Algorithm ID：`A1`\n"
                f"- 代码实现锚点：{anchors.get(question, '')}\n",
            )
            sections.append(current)
        return shared + "## 各问模型与结果\n\n" + "".join(sections) + "## 图表证据链" + tail

    @staticmethod
    def current_framework(text: str) -> str:
        return text.replace(
            "## 当前有效口径\n\n",
            "- 框架版本：`v0.8-project-memory`\n\n## 当前有效口径\n\n"
            "### Terminology Registry\n\n### Numeric Profile\n\n",
            1,
        )

    def test_legacy_role_python_header_and_unregistered_free_anchor_remain_readable(self):
        text = self.framework("stepwise", "A1", "stepwise")
        self.assertIn("| 作用 |", text)
        self.assertIn("| Python 锚点 |", text)
        self.assertNotIn("Formula ID", text)
        self.assertEqual([], self.validator.validate_framework_text(text, strict=True))
        canonical = text.replace("| 作用 |", "| 角色 |").replace("| Python 锚点 |", "| 代码锚点 |")
        self.assertEqual([], self.validator.validate_framework_text(canonical, strict=True))
        extended = "\n".join(line + (" --- |" if line.startswith("|---") else " 附注 |")
                             if line.startswith("|") else line for line in canonical.splitlines())
        self.assertEqual([], self.validator.validate_framework_text(extended, strict=True))
        malformed = canonical.replace("| 输入/状态 | 核心操作 |", "| 核心操作 | 输入/状态 |", 1)
        issues = self.validator.validate_framework_text(malformed)
        self.assertTrue(any("header" in issue for issue in issues), issues)

    def test_legacy_trace_without_header_requires_its_known_heading(self):
        text = self.framework("stepwise", "A1", "stepwise")
        text = "\n".join(line for line in text.splitlines()
                         if not line.startswith(("| Algorithm ID |", "|---")))
        self.assertEqual([], self.validator.validate_framework_text(text))
        self.assertEqual([], self.validator.validate_framework_text(text.replace("| x |", "| 范围 |")))
        issues = self.validator.validate_framework_text(text.replace("### Algorithm Trace", "### 实现备忘"))
        self.assertTrue(any("missing Algorithm Trace" in issue for issue in issues), issues)

    def test_shared_algorithm_requires_each_solved_questions_own_binding(self):
        state = {
            "paper_framework": {"mode": "compact", "version": "v0.8-project-memory", "sync_status": "current"},
            "subproblems": {
                question: {
                    "status": "solved", "framework_section": f"### {question}：测试",
                    "result_summary_status": "current", "result_summary_anchor": "#### 结果摘要",
                }
                for question in ("Q1", "Q2")
            },
        }
        text = self.current_framework(self.shared_framework({"Q1": "solve_q1()", "Q2": "solve_q2()"}))
        self.assertEqual([], self.validator.validate_framework_text(text, state=state))
        text = self.current_framework(self.shared_framework({"Q1": "solve_q1()"}))
        issues = self.validator.validate_framework_text(text, state=state, question_scope={"Q2"})
        self.assertTrue(any("implementation code anchor" in issue for issue in issues), issues)
        state["subproblems"]["Q2"]["status"] = "designed"
        self.assertEqual([], self.validator.validate_framework_text(text, state=state, question_scope={"Q2"}))

    def test_stepwise_requires_linked_current_trace(self):
        issues = self.validator.validate_framework_text(self.framework("stepwise"))
        self.assertTrue(any("has no 关联 Algorithm ID" in issue for issue in issues))

        issues = self.validator.validate_framework_text(
            self.framework("stepwise", "A1", "pseudocode")
        )
        self.assertTrue(any("does not match A1 mode" in issue for issue in issues))

        issues = self.validator.validate_framework_text(
            self.framework("stepwise", "A1", "stepwise", trace_status="stale")
        )
        self.assertTrue(any("non-current Algorithm Trace" in issue for issue in issues))

    def test_current_trace_requires_structural_fields(self):
        issues = self.validator.validate_framework_text(
            self.framework("pseudocode", "A1", "pseudocode", blank_role=True)
        )
        self.assertTrue(any("missing required fields" in issue for issue in issues))

    def test_not_needed_does_not_require_algorithm_trace(self):
        issues = self.validator.validate_framework_text(self.framework("not_needed"))
        self.assertFalse(any("Algorithm" in issue or "算法流程呈现" in issue for issue in issues), issues)

    def test_not_needed_rejects_stale_link(self):
        issues = self.validator.validate_framework_text(
            self.framework("not_needed", "A1", "stepwise")
        )
        self.assertTrue(any("not_needed but still links" in issue for issue in issues))

    def test_solved_trace_requires_code_anchor_with_legacy_python_header(self):
        text = self.current_framework(self.framework("stepwise", "A1", "stepwise", python_anchor=""))
        state = {
            "paper_framework": {"mode": "compact", "version": "v0.8-project-memory", "sync_status": "current"},
            "subproblems": {
                "Q1": {
                    "status": "solved",
                    "framework_section": "### Q1：测试",
                    "result_summary_status": "current",
                    "result_summary_anchor": "#### 结果摘要",
                    "proposition_refs": [],
                    "artifacts_stale": False,
                }
            },
        }
        issues = self.validator.validate_framework_text(text, state=state)
        self.assertTrue(any("requires an implementation code anchor" in issue for issue in issues))

    def test_stale_summary_is_pending_only_at_numeric_acceptance(self):
        text = self.current_framework(self.framework("not_needed"))
        state = {
            "paper_framework": {"mode": "compact", "version": "v0.8-project-memory", "sync_status": "current"},
            "subproblems": {
                "Q1": {
                    "status": "analyzed",
                    "framework_section": "### Q1：测试",
                    "result_summary_status": "stale",
                    "result_summary_anchor": "#### 结果摘要",
                    "proposition_refs": [],
                    "artifacts_stale": True,
                }
            },
        }
        entry = state["subproblems"]["Q1"]
        for status, stale, pending in (
            ("solved", True, True), ("analyzed", True, True), ("analyzed", False, False),
            ("written", True, False), ("validated", True, False), ("completed", True, False),
        ):
            with self.subTest(status=status, artifacts_stale=stale):
                entry.update(status=status, artifacts_stale=stale)
                issues = self.validator.validate_framework_text(text, state=state)
                if pending:
                    self.assertEqual(issues, [])
                else:
                    self.assertTrue(any(
                        f"result_summary_status must be current when status is {status}" in issue
                        for issue in issues
                    ), issues)

    def test_writing_and_review_routes_load_algorithm_pack_and_authority(self):
        routing = self.router["routing"]
        for name in ("latex", "docx", "full_workflow", "review", "full_submission"):
            self.assertIn("packs/artifact/algorithm_flow.md", routing[name]["load"], name)
        for name in ("review", "full_submission"):
            self.assertIn("core/writing_reasoning_contract.yaml", routing[name]["load"], name)
        for name in ("docx", "review", "full_submission"):
            self.assertIn("modules/05_writing/latex.md", routing[name]["load"], name)

    def test_submission_preserves_w3_four_body_proposition_limit_and_historical_ids(self):
        self.assertIn("全文正文正式命题最多 4 个", self.full_submission)
        self.assertIn("无超额豁免", self.full_submission)
        self.assertIn("P5+ 稳定 ID", self.full_submission)
        self.assertIn("核心证明仍须完整可恢复", self.full_submission)

    def test_final_review_explicitly_consumes_algorithm_trace(self):
        self.assertIn("modules/06_review/content_review.md", self.review_pack)
        for cue in ("`stepwise` 或 `pseudocode`", "已交付代码及工作簿", "关键操作、停止和输出"):
            self.assertIn(cue, self.review_module)


if __name__ == "__main__":
    unittest.main()
