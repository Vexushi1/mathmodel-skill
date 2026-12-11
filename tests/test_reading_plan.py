from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from copy import deepcopy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_stage
import reading_plan as READING
from resolve_runtime import resolve_runtime
from validate_model_paper_framework import sha256_text
from reading_plan_cases import CASES, build_project
from shared_template_expectations import (
    FIGURE, MATLAB_PLOT_API, MATLAB_README, MECHANISM_HEADING, MECHANISM_QA,
    MECHANISM_REVIEW, PROTOCOL, PUBLICATION_HEADING, REVIEW_FIGURE_HEADINGS,
    REVIEW_PROTOCOL_HEADINGS, RUNTIME,
)


def tree_hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


class FrameworkReadScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commit = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True,
        ).strip()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        build_project(ROOT, self.project, "current")
        self.framework = self.project / "模型论文框架.md"
        self.state_path = self.project / "state/project_state.yaml"
        self.state = yaml.safe_load(self.state_path.read_bytes())
        text = self.framework.read_text(encoding="utf-8")
        self.assertEqual(text.count("## 图表证据链"), 1)
        text = text.replace(
            "## 图表证据链", "F1 已登记；引用位置为空；尚未导出。\n\n"
            "### Q2：上游依赖\nQ2独有依赖正文。\n\n"
            "### Q3：独立问题\nQ3独有正文。\n#### 当前写作选择\nQ3专用写作内容。\n\n"
            "## 当前写作选择\n全局论文载体说明。\n\n"
            "## 图表证据链\nT1 已登记；正文引用待回填。")
        self.framework.write_text(text, encoding="utf-8")
        questions = self.state["subproblems"]
        questions["Q2"] = {"depends_on": []}
        questions["Q3"] = {"depends_on": []}
        questions["Q1"]["depends_on"] = [{"question": "Q2", "kind": "model", "note": "synthetic scope"}]
        self.state["paper_framework"]["sha256"] = sha256_text(self.framework.read_text(encoding="utf-8"))
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")

    def resolve(self, intent, request, *, question="Q1", **options):
        return resolve_runtime(intent, request=request, competition="CUMCM",
                               project_root=self.project, question=question, **options)

    def consume(self, plan):
        first = read_stage.extract(plan, ROOT, self.commit, "read_now", "模型论文框架.md",
                                   project_root=self.project, origin="project", chunk_lines=2048)
        self.assertEqual(first["source_identity"]["sha256"], hashlib.sha256(self.framework.read_bytes()).hexdigest())
        self.assertEqual(first["gate_status"], "not_executed_by_reader")
        chunks = [first]
        for index in range(1, first["chunk_count"]):
            chunks.append(read_stage.extract(plan, ROOT, self.commit, "read_now", "模型论文框架.md",
                                             project_root=self.project, origin="project",
                                             chunk_lines=2048, chunk_index=index))
        coverage = READING.validate_chunk_coverage(
            first["required_ranges"], [part["returned_chunk"] for part in chunks],
            expected_source=self.framework.read_bytes(),
        )
        self.assertTrue(coverage["complete"], coverage)
        self.assertEqual(coverage["byte_verification"], "verified")
        selected = "".join(part["returned_chunk"]["text"] for part in chunks)
        row = next(row for row in plan["reading_plan"]["read_now"]
                   if row["origin"] == "project" and row["path"] == "模型论文框架.md")
        self.assertEqual(len(selected.encode("utf-8")), row["planned_bytes"])
        return selected

    def install_shared_sections(self, *, legacy):
        shared = """### 共享基础与跨问增量
共享基础原文：Q1/Q2 使用同一流量定义，各问实现与结果独立。

### 核心公式 Trace
| Formula ID | 对应小问 | Role | Source | Depends on | Derivation | Destination | 代码/证据锚点 | 状态 |
|---|---|---|---|---|---|---|---|---|
| F10 | Q1/Q2 | final_model_relation | 题面守恒 | none | 共享公式原文 | 可行域 | none | closed |

### Algorithm Trace
| Algorithm ID | 小问 | 角色 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | 代码锚点 | 呈现模式 | 状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A10 | Q1/Q2 | solver | 初值 | 共享算法原文 | 迭代 | F10 | 残差小于容差 | 流量 |  | stepwise | current |

### 数值参数依据
| 参数 | 对应小问 | 数学/数值作用 | 候选范围/来源 | 证据指标 | 选择规则 | 最终取值 | 对主结论影响（若相关） |
|---|---|---|---|---|---|---|---|
| h | Q1/Q2 | 离散步长 | 输入规范 | 残差 | 共享参数原文 | 0.1 | 局部精度 |

### Citation Evidence
| Claim ID | 主张/来源对象 | 类型 | Citation Key | 正文位置 | 状态 |
|---|---|---|---|---|---|
| C10 | 共享引用原文 | domain_fact | source2026 | 模型依据 | current |

"""
        local = shared.replace("### ", "#### ").replace("Q1/Q2", "Q3")
        for name in ("基础", "公式", "算法", "参数", "引用"):
            local = local.replace(f"共享{name}原文", f"Q3{name}原文")
        for prefix in ("F", "A", "C"):
            local = local.replace(f"{prefix}10", f"{prefix}30")
        text = self.framework.read_text(encoding="utf-8").replace(
            "## 当前写作选择\n全局论文载体说明。\n\n", "")
        text = text.replace("Q3独有正文。\n", "Q3独有正文。\n" + local)
        if legacy:
            text = text.replace("## 图表证据链", "## 论文整体框架\n旧 full 共享表适用前言。\n\n"
                                + shared + "## 图表证据链", 1)
        else:
            text = text.replace("## 各问模型与结果", shared + "## 各问模型与结果", 1)
        self.state["subproblems"]["Q1"]["depends_on"] = []
        self.save_framework(text)
        return shared

    def save_framework(self, text):
        self.framework.write_text(text, encoding="utf-8")
        self.state["paper_framework"]["sha256"] = sha256_text(text)
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")

    def test_compact_shared_facts_keep_independent_question_reads_scoped(self):
        shared = self.install_shared_sections(legacy=False)
        before = tree_hashes(self.project)
        for intent in ("figures", "review"):
            with self.subTest(intent=intent):
                plan = self.resolve(intent, "只处理问题二。", question="Q2")
                self.assertEqual(plan["reading_plan"]["framework_read"]["scope"], "question_and_dependencies")
                selected = self.consume(plan)
                self.assertIn(shared, selected.replace("\r\n", "\n"))
                self.assertIn("已锁定的测试模型。", selected)
                self.assertIn("Q2独有依赖正文", selected)
                self.assertNotIn("F1 已登记", selected)
                self.assertNotIn("Q3独有正文", selected)
                for name in ("基础", "公式", "算法", "参数", "引用"):
                    self.assertEqual(selected.count(f"共享{name}原文"), 1)
                    self.assertNotIn(f"Q3{name}原文", selected)
                row = next(row for row in plan["reading_plan"]["read_now"]
                           if row["origin"] == "project" and row["path"] == "模型论文框架.md")
                self.assertEqual(row["resolution"], "exact")
                self.assertNotIn("### Algorithm Trace", row["selectors"]["headings"])
        self.assertEqual(tree_hashes(self.project), before)

        # Shared facts under their selected parent need no legacy child headings.
        text = self.framework.read_text(encoding="utf-8")
        for line in shared.splitlines(keepends=True):
            if line.startswith("### "):
                text = text.replace(line, "", 1)
        self.save_framework(text)
        independent = self.resolve("review", "只处理问题二。", question="Q2")
        self.assertEqual(independent["reading_plan"]["framework_read"]["scope"], "question_and_dependencies")
        selected = self.consume(independent)
        self.assertIn("共享公式原文", selected)
        self.assertNotIn("Q3独有正文", selected)

        self.state["subproblems"]["Q2"]["depends_on"] = [{"question": "Q1", "kind": "model"}]
        self.save_framework(text)
        before = tree_hashes(self.project)
        dependent = self.resolve("review", "只处理问题二。", question="Q2")
        selected = self.consume(dependent)
        self.assertIn("F1 已登记", selected)
        self.assertNotIn("Q3独有正文", selected)
        for request, options in (
            ("请对论文全文进行终审。", {}),
            ("继续。", {"startup_event": "formal_context_lost", "source_commit": self.commit}),
        ):
            plan = self.resolve("review", request, question="Q2", **options)
            self.assertEqual(plan["reading_plan"]["framework_read"]["scope"], "full")
            self.assertEqual(self.consume(plan).encode("utf-8"), self.framework.read_bytes())
        self.assertEqual(tree_hashes(self.project), before)

    def test_legacy_full_shared_tables_after_last_question_are_actually_read(self):
        shared = self.install_shared_sections(legacy=True)
        before = tree_hashes(self.project)
        for intent in ("figures", "review"):
            with self.subTest(intent=intent):
                plan = self.resolve(intent, "只处理问题二。", question="Q2")
                self.assertEqual(plan["reading_plan"]["framework_read"]["scope"], "question_and_dependencies")
                selected = self.consume(plan)
                self.assertIn("旧 full 共享表适用前言。", selected)
                self.assertIn(shared, selected.replace("\r\n", "\n"))
                self.assertIn("Q2独有依赖正文", selected)
                self.assertNotIn("F1 已登记", selected)
                self.assertNotIn("Q3独有正文", selected)
                for name in ("基础", "公式", "算法", "参数", "引用"):
                    self.assertNotIn(f"Q3{name}原文", selected)
        self.assertEqual(tree_hashes(self.project), before)

        self.state["subproblems"]["Q2"]["depends_on"] = [{"question": "Q1", "kind": "model"}]
        self.save_framework(self.framework.read_text(encoding="utf-8"))
        dependent = self.resolve("review", "只处理问题二。", question="Q2")
        selected = self.consume(dependent)
        self.assertIn(shared, selected.replace("\r\n", "\n"))
        self.assertIn("F1 已登记", selected)
        self.assertNotIn("Q3独有正文", selected)

        # A real duplicate global heading remains ambiguous, not first-match.
        self.save_framework(self.framework.read_text(encoding="utf-8")
                            + "\n## 另一处全局记录\n### Citation Evidence\n另一份引用。\n")
        before = tree_hashes(self.project)
        ambiguous = self.resolve("review", "只处理问题二。", question="Q2")
        self.assertEqual(ambiguous["reading_plan"]["framework_read"]["scope"], "whole_file_fallback")
        self.assertEqual(self.consume(ambiguous).encode("utf-8"), self.framework.read_bytes())
        self.assertEqual(tree_hashes(self.project), before)

    def test_full_review_writing_and_cross_question_synthesis_return_original_framework(self):
        before = tree_hashes(self.project)
        for intent, request, event, question in (
            ("review", "请对论文全文进行终审。", "final_review", None),
            ("latex", "请撰写整篇论文。", "full_paper_writing", "Q1"),
            ("review", "请综合各问的结论。", "cross_question_synthesis", None),
        ):
            with self.subTest(event=event):
                plan = self.resolve(intent, request, question=question)
                self.assertEqual(plan["reading_plan"]["framework_read"],
                                 {"scope": "full", "event": event, "status": "planned"})
                self.assertEqual(self.consume(plan).encode("utf-8"), self.framework.read_bytes())
        self.assertEqual(tree_hashes(self.project), before)

    def test_local_review_and_writing_return_scoped_and_shared_records(self):
        for intent, request in (
            ("review", "只评阅问题一的模型，不做全文终审。"),
            ("latex", "只修改问题一的文字说明。"),
            ("review", "只解释「请对论文全文进行终审」这个字段。"),
        ):
            with self.subTest(request=request):
                plan = self.resolve(intent, request)
                self.assertEqual(plan["reading_plan"]["framework_read"]["scope"], "question_and_dependencies")
                selected = self.consume(plan)
                for included in ("F1 已登记", "T1 已登记", "Q2独有依赖正文", "全局论文载体说明"):
                    self.assertIn(included, selected)
                self.assertNotIn("Q3独有正文", selected)
                self.assertNotIn("Q3专用写作内容", selected)

    def test_split_figures_read_each_question_and_its_dependencies(self):
        questions = self.state["subproblems"]
        questions["Q1"]["depends_on"] = []
        questions["Q2"]["depends_on"] = [{"question": "Q4", "kind": "data"}]
        questions["Q4"] = {"depends_on": []}
        text = self.framework.read_text(encoding="utf-8").replace(
            "## 图表证据链", "### Q4：数据来源\n依赖问的数据定义。\n\n## 图表证据链")
        self.framework.write_text(text, encoding="utf-8")
        self.state["paper_framework"]["sha256"] = sha256_text(self.framework.read_text(encoding="utf-8"))
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")
        request = "分别画 Q1 的机理图和 Q2 的误差图。"
        for context in ("Q1", None):
            with self.subTest(context=context):
                plan = self.resolve(None, request, question=context)
                selected = self.consume(plan)
                self.assertEqual(plan["reading_plan"]["framework_read"]["status"], "planned")
                self.assertIn("F1 已登记", selected)
                self.assertIn("Q2独有依赖正文", selected)
                self.assertIn("依赖问的数据定义", selected)
                self.assertNotIn("Q3独有正文", selected)

        questions["Q2"]["artifacts_stale"] = True
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")
        plan = self.resolve(None, request)
        self.assertIn("Q2独有依赖正文", self.consume(plan))
        numeric = plan["figure_composition"]["deliveries"][1]
        self.assertIn("accepted_solution_workbook", numeric["missing_verified_artifacts"])

        # An unregistered second target cannot hide the first target's source
        # or expand the framework read to unrelated questions.
        plan = self.resolve(None, request.replace("Q2", "Q9"))
        self.assertEqual(plan["reading_plan"]["framework_read"]["status"], "evidence_required")
        self.assertTrue(any("Q9" in reason for reason in plan["reading_plan"]["reasons"]))
        selected = self.consume(plan)
        self.assertIn("F1 已登记", selected)
        self.assertNotIn("Q2独有依赖正文", selected)
        self.assertNotIn("Q3独有正文", selected)

    def test_typed_dependency_navigates_without_verifying_upstream(self):
        self.state["subproblems"]["Q1"]["depends_on"] = [{"question": "Q2", "kind": "model"}]
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")
        plan = self.resolve("review", "只评阅问题一。")
        selected = self.consume(plan)
        self.assertIn("Q2独有依赖正文", selected)
        self.assertNotIn("Q3独有正文", selected)
        self.assertNotIn("framework_read", plan["assurance"])

    def test_untyped_dependency_is_rejected_before_navigation(self):
        self.state["subproblems"]["Q1"]["depends_on"] = ["Q2"]
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")
        before = self.state_path.read_bytes()
        with self.assertRaisesRegex(ValueError, r"Q1\.depends_on\[0\]"):
            self.resolve("review", "只评阅问题一。")
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_missing_shared_headings_do_not_expand_to_all_questions(self):
        self.framework.write_text("# 项目\n### Q1：一\n局部正文\n### Q2：二\n其他问正文\n", encoding="utf-8")
        self.state["paper_framework"]["sha256"] = sha256_text(self.framework.read_text(encoding="utf-8"))
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")
        plan = self.resolve("review", "只核查术语。", question=None)
        reading = plan["reading_plan"]
        self.assertEqual(reading["framework_read"]["scope"], "shared_sections")
        self.assertEqual(reading["framework_read"]["status"], "evidence_required")
        self.assertTrue(any("no shared framework section" in reason for reason in reading["reasons"]))
        self.assertFalse(any(row["origin"] == "project" for row in reading["read_now"]))
        self.assertTrue(any(row["origin"] == "skill" for row in reading["read_now"]))

    def test_crlf_formal_and_scoped_reads_keep_exact_bytes_and_detect_drift(self):
        # Use one currently qualified question, including its style and result
        # evidence. The extra framework sections still distinguish a local read.
        self.state["subproblems"]["Q1"]["depends_on"] = []
        text = self.framework.read_text(encoding="utf-8")
        raw = text.replace("\n", "\r\n").encode("utf-8")
        self.framework.write_bytes(raw)
        canonical = sha256_text(text)
        self.assertNotEqual(canonical, hashlib.sha256(raw).hexdigest())
        self.state["paper_framework"]["sha256"] = canonical.upper()
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")
        for intent, request, startup, profile in (
            ("review", "请对论文全文进行终审。", "promote_to_formal", None),
            ("review", "请对论文全文进行终审。", "formal_context_lost", None),
            ("framework_sync", "仅同步已验收结果摘要，不修改模型。", None, "framework_result_sync"),
            ("figures", "只改现有图的配色与线宽，保持数据和坐标口径不变。", None, "figure_style"),
        ):
            with self.subTest(intent=intent, startup=startup):
                options = {"startup_event": startup, "source_commit": self.commit} if startup else {}
                plan = self.resolve(intent, request, **options)
                reading = plan["reading_plan"]
                self.assertEqual(reading["framework_read"]["status"], "planned")
                selected = self.consume(plan).encode("utf-8")
                if profile:
                    self.assertEqual(reading["profile"], profile)
                    self.assertIn(b"\r\n", selected)
                    self.assertIn("F1 已登记".encode(), selected)
                    self.assertNotIn("Q3独有正文".encode(), selected)
                else:
                    self.assertEqual(reading["framework_read"]["scope"], "full")
                    self.assertEqual(selected, raw)

        # Newline-only changes preserve the state's logical text identity,
        # but a previous plan cannot silently return different bytes.
        self.framework.write_bytes(text.encode("utf-8"))
        with self.assertRaisesRegex(ValueError, "differs from reading plan"):
            self.consume(plan)
        refreshed = self.resolve("review", "请对论文全文进行终审。")
        self.assertEqual(self.consume(refreshed).encode("utf-8"), text.encode("utf-8"))
        for changed in (b"\xef\xbb\xbf" + raw, raw + "变更".encode("utf-8")):
            self.framework.write_bytes(changed)
            fresh = self.resolve("review", "请对论文全文进行终审。")
            self.assertEqual(fresh["reading_plan"]["framework_read"]["status"], "evidence_required")

    def test_recovery_needs_current_framework_and_rejects_changed_source(self):
        for startup, event in (("cross_chat_formal_resume", "cross_chat_handoff"),
                               ("formal_context_lost", "long_context_recovery")):
            plan = self.resolve("review", "继续。", question=None, startup_event=startup,
                                source_commit=self.commit)
            self.assertEqual(plan["reading_plan"]["framework_read"]["event"], event)
            self.assertEqual(self.consume(plan).encode("utf-8"), self.framework.read_bytes())
        self.framework.write_bytes(self.framework.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "differs from reading plan"):
            self.consume(plan)
        refreshed = self.resolve("review", "请对论文全文进行终审。", question=None)
        self.assertEqual(refreshed["reading_plan"]["framework_read"]["status"], "evidence_required")
        self.assertFalse(any(row["origin"] == "project" and row["path"] == "模型论文框架.md"
                             for row in refreshed["reading_plan"]["read_now"]))


class SelectorTests(unittest.TestCase):
    def describe(self, text, **selectors):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.md").write_bytes(text.encode("utf-8"))
            return READING.SourceReader(root).describe({"path": "source.md", **selectors})

    def test_markdown_keeps_applicability_not_siblings(self):
        text = "# Title\nGlobal applicability.\n## Parent\nOnly for scoped data.\n### Keep\n中文\n### Other\nDo not select.\n## End\nEnd.\n"
        row = self.describe(text, headings=["### Keep"])
        self.assertEqual(row["resolution"], "exact")
        selected = "".join("".join(text.splitlines(keepends=True)[a-1:b]) for a, b in row["ranges"])
        self.assertIn("Global applicability", selected)
        self.assertIn("Only for scoped data", selected)
        self.assertIn("中文", selected)
        self.assertNotIn("Do not select", selected)
        self.assertEqual(row["planned_bytes"], len(selected.encode("utf-8")))

    def test_fenced_fake_headings_do_not_break_real_selector(self):
        text = "# A\n## Target\n```text\n## Target\n```\n~~~\n## Other\n~~~\nbody\n## End\nend\n"
        row = self.describe(text, headings=["## Target"])
        self.assertEqual(row["resolution"], "exact")
        self.assertLess(row["planned_bytes"], row["source_bytes"])

    def test_sibling_and_its_descendants_are_not_target_ancestors(self):
        text = (
            "# Title\nGlobal applicability.\n"
            "## Previous\nUnrelated sibling introduction.\n"
            "### Previous child\nUnrelated child introduction.\n"
            "## Target\nCurrent required rules.\n"
        )
        row = self.describe(text, headings=["## Target"])
        selected = "".join("".join(text.splitlines(keepends=True)[a-1:b])
                           for a, b in row["ranges"])
        self.assertIn("Global applicability.", selected)
        self.assertIn("Current required rules.", selected)
        self.assertNotIn("Unrelated sibling introduction.", selected)
        self.assertNotIn("Unrelated child introduction.", selected)

    def test_missing_duplicate_or_empty_selectors_expand_whole_file(self):
        for text, selectors in (("# A\n## B\nx\n", ["## missing"]),
                                ("# A\n## B\nx\n## B\ny\n", ["## B"]),
                                ("# A\n## B\nx\n", [])):
            with self.subTest(selectors=selectors):
                row = self.describe(text, headings=selectors)
                self.assertEqual(row["resolution"], "whole_file_fallback")
                self.assertEqual(row["planned_bytes"], row["source_bytes"])

    def test_yaml_exact_subtree_and_parent_keys(self):
        text = "version: 1\nparent:\n  chosen:\n    a: 中文\n  other: 2\n"
        row = self.describe(text, yaml_paths=["parent.chosen"])
        selected = "".join("".join(text.splitlines(keepends=True)[a-1:b]) for a, b in row["ranges"])
        self.assertIn("parent:", selected)
        self.assertIn("a: 中文", selected)
        self.assertNotIn("other", selected)

    def test_yaml_alias_duplicates_and_bad_paths_expand(self):
        for text in ("a: &a {x: 1}\nb: *a\n", "a: 1\na: 2\n", "a: [1, 2]\n"):
            with self.subTest(text=text):
                row = self.describe(text, yaml_paths=["a.x"])
                self.assertEqual(row["resolution"], "whole_file_fallback")

    def test_backend_selector_duplicate_key_reads_whole_existing_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "core/user_execution_contract.yaml"
            path.parent.mkdir()
            path.write_text("solver_backends: {}\nsolver_backends: {}\n", encoding="utf-8")
            row = READING.SourceReader(root).describe({
                "path": "core/user_execution_contract.yaml", "yaml_paths": ["solver_backends"],
            })
        self.assertEqual(row["resolution"], "whole_file_fallback")
        self.assertIn("Duplicate YAML mapping keys", row["fallback_reason"])
        self.assertEqual(row["planned_bytes"], row["source_bytes"])

    def test_invalid_utf8_backend_authority_is_not_an_empty_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "core/user_execution_contract.yaml"
            path.parent.mkdir()
            path.write_bytes(b"solver_backends: \xff\n")
            with self.assertRaises(UnicodeDecodeError):
                READING.SourceReader(root).describe({
                    "path": "core/user_execution_contract.yaml", "yaml_paths": ["solver_backends"],
                })

    def test_crlf_unicode_and_overlap_count_actual_utf8_union(self):
        text = "# A\r\n## B\r\n中文\r\n### C\r\n文\r\n## D\r\nx\r\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_bytes(text.encode("utf-8"))
            reader = READING.SourceReader(root)
            rows = reader.consolidate([reader.describe({"path": "a.md", "headings": [h]})
                                       for h in ("## B", "### C", "## B")])
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["planned_bytes"], len(text.split("## D")[0].encode("utf-8")))

    def test_missing_or_escaping_sources_never_become_empty_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            outside = Path(tmp) / "outside"
            outside.write_text("not in repo")
            reader = READING.SourceReader(root)
            with self.assertRaises(FileNotFoundError):
                reader.describe({"path": "missing"})
            with self.assertRaises(ValueError):
                reader.describe({"path": "../outside"})

    def test_symlink_escape_never_becomes_an_inside_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            outside = Path(tmp) / "outside"
            outside.write_text("not in repo")
            try:
                (root / "link").symlink_to(outside)
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Windows account lacks symbolic-link privilege")
                raise
            reader = READING.SourceReader(root)
            with self.assertRaises(ValueError):
                reader.describe({"path": "link"})


class ChunkCoverageTests(unittest.TestCase):
    @staticmethod
    def chunk(start, end, text, *, sha="a" * 64, blob="blob-a", commit="commit-a", path="core/example.md"):
        return {
            "path": path,
            "source_commit": commit,
            "source_sha256": sha,
            "source_blob_sha": blob,
            "start_line": start,
            "end_line": end,
            "text": text,
        }

    def test_complete_split_and_disjoint_ranges_pass(self):
        result = READING.validate_chunk_coverage(
            [[1, 4], [8, 10]],
            [
                self.chunk(1, 2, "one\ntwo"),
                self.chunk(3, 4, "three\nfour"),
                self.chunk(8, 10, "eight\nnine\nten"),
            ],
        )
        self.assertTrue(result["complete"])
        self.assertEqual(result["missing_ranges"], [])
        self.assertEqual(result["issues"], [])

    def test_two_argument_reads_exact_historical_git_object_and_retry_range(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args]).decode().strip()
            git("init", "-q")
            git("config", "user.name", "test")
            git("config", "user.email", "test@example.invalid")
            git("config", "core.autocrlf", "false")
            git("config", "commit.gpgsign", "false")
            path = "条件.md"
            original = "假设\r\n界限 123\r\n第三行\r\n最后适用条件".encode()
            (root / path).write_bytes(original)
            git("add", "--", path)
            git("commit", "-qm", "old source")
            pin = git("rev-parse", "HEAD")
            blob = git("rev-parse", f"{pin}:{path}")
            (root / path).write_bytes(original.replace(b"123", b"456"))
            git("commit", "-qam", "new source")
            new_pin = git("rev-parse", "HEAD")
            (root / path).write_bytes(b"uncommitted replacement")
            digest = hashlib.sha256(original).hexdigest()
            lines = original.decode().splitlines(keepends=True)
            first = self.chunk(1, 2, "".join(lines[:2]), sha=digest, blob=blob, commit=pin, path=path)
            last = self.chunk(4, 4, lines[-1], sha=digest, blob=blob, commit=pin, path=path)
            ranges = [[1, 2], [4, 4]]
            with patch.object(READING, "_SOURCE_ROOT", root):
                result = READING.validate_chunk_coverage(ranges, [first, last])
                self.assertTrue(result["complete"], result)
                self.assertEqual(result["byte_verification"], "verified")
                for reported_hash in (None, digest.upper()):
                    checked = READING.validate_chunk_coverage([[1, 2]], [dict(first, source_sha256=reported_hash)])
                    self.assertTrue(checked["complete"], checked)
                    self.assertEqual(checked["byte_verification"], "verified")
                for text in (lines[-1][:-1], lines[-1][:-1] + "假"):
                    result = READING.validate_chunk_coverage(ranges, [first, dict(last, text=text)])
                    self.assertFalse(result["complete"], result)
                    self.assertEqual(result["missing_ranges"], [[4, 4]])
                    self.assertEqual(result["byte_verification"], "failed")
                for change in ({"path": "不存在.md"}, {"path": "../条件.md"}, {"source_blob_sha": "b" * 40},
                               {"source_sha256": "0" * 64}, {"source_commit": new_pin},
                               {"source_commit": blob}):
                    with self.subTest(change=change):
                        result = READING.validate_chunk_coverage([[1, 2]], [dict(first, **change)])
                        self.assertFalse(result["complete"], result)
                        self.assertEqual(result["byte_verification"], "failed")
                        self.assertEqual(result["missing_ranges"], [[1, 2]])
                truncated = dict(first, text=lines[0])
                forged = dict(last, text=lines[-1][:-1] + "假")
                self.assertEqual(len(forged["text"].encode()), len(last["text"].encode()))
                for options in ({}, {"expected_source": original}):
                    for returned, missing in (
                        ([truncated, last], [[1, 2]]),
                        ([first, forged], [[4, 4]]),
                        ([truncated, forged], ranges),
                        ([truncated], ranges),
                        ([dict(first, source_commit=None), last], [[1, 2]]),
                    ):
                        with self.subTest(options=bool(options), missing=missing, returned=returned):
                            checked = READING.validate_chunk_coverage(ranges, returned, **options)
                            self.assertFalse(checked["complete"], checked)
                            self.assertEqual(checked["missing_ranges"], missing)
                            self.assertEqual(checked["byte_verification"], "failed")
                mixed = READING.validate_chunk_coverage(
                    ranges, [truncated, dict(last, source_commit=new_pin)])
                self.assertFalse(mixed["complete"], mixed)
                self.assertIn("source identity differs across chunks", mixed["issues"])
                unknown_chunks = [dict(chunk, source_commit="0" * 40) for chunk in (first, last)]
                intact = READING.validate_chunk_coverage(ranges, unknown_chunks)
                self.assertTrue(intact["complete"], intact)
                self.assertEqual(intact["byte_verification"], "unavailable")
                unknown_chunks[0]["text"] = lines[0]
                damaged = READING.validate_chunk_coverage(ranges, unknown_chunks)
                self.assertFalse(damaged["complete"], damaged)
                self.assertEqual(damaged["missing_ranges"], [[1, 2]])
                self.assertEqual(damaged["byte_verification"], "unavailable")
                unknown = READING.validate_chunk_coverage([[1, 2]], [dict(first, source_commit="0" * 40)])
                self.assertTrue(unknown["complete"], unknown)
                self.assertEqual(unknown["byte_verification"], "unavailable")

    def test_original_bytes_distinguish_equal_line_counts_and_report_exact_retry(self):
        raw = "first\r\n最末条件 ≥ 3".encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        first = self.chunk(1, 1, "first\r\n", sha=digest)
        for last, missing in (("最末条件 ≥ 3", []), ("最末条件 ≥ 4", [[2, 2]]),
                              ("最末条件", [[2, 2]]), ("最末条件 ≥ 3\n", [[2, 2]])):
            with self.subTest(last=last):
                result = READING.validate_chunk_coverage(
                    [[1, 2]], [first, self.chunk(2, 2, last, sha=digest)], expected_source=raw)
                self.assertEqual(result["missing_ranges"], missing)
                self.assertEqual(result["complete"], not missing)

    def test_missing_chunk_reports_exact_missing_range(self):
        result = READING.validate_chunk_coverage(
            [[1, 6]], [self.chunk(1, 2, "one\ntwo"), self.chunk(5, 6, "five\nsix")]
        )
        self.assertFalse(result["complete"])
        self.assertEqual(result["missing_ranges"], [[3, 4]])

    def test_truncated_chunk_fails_even_when_declared_ranges_cover_source(self):
        result = READING.validate_chunk_coverage([[1, 3]], [self.chunk(1, 3, "one\ntwo")])
        self.assertFalse(result["complete"])
        self.assertTrue(any("line count mismatch" in issue for issue in result["issues"]))
        self.assertEqual(result["missing_ranges"], [[1, 3]])
        self.assertEqual(result["byte_verification"], "unavailable")

    def test_overlapping_chunks_are_not_silently_counted_as_complete(self):
        result = READING.validate_chunk_coverage(
            [[1, 4]], [self.chunk(1, 3, "one\ntwo\nthree"),
                       self.chunk(3, 4, "three\nfour")]
        )
        self.assertFalse(result["complete"])
        self.assertTrue(any("overlapping chunk range" in issue for issue in result["issues"]))

    def test_mixed_source_identity_fails_closed(self):
        result = READING.validate_chunk_coverage(
            [[1, 4]], [self.chunk(1, 2, "one\ntwo"),
                       self.chunk(3, 4, "three\nfour", sha="b" * 64)]
        )
        self.assertFalse(result["complete"])
        self.assertTrue(any("source identity differs" in issue for issue in result["issues"]))

    def test_unavailable_sha256_is_not_replaced_with_blob_id(self):
        result = READING.validate_chunk_coverage(
            [[1, 2]], [self.chunk(1, 2, "one\ntwo", sha=None, blob="blob-a")]
        )
        self.assertTrue(result["complete"])
        self.assertEqual(result["issues"], [])

    def test_empty_or_malformed_ranges_never_pass(self):
        self.assertFalse(READING.validate_chunk_coverage([], [])["complete"])
        result = READING.validate_chunk_coverage(
            [[0, 2]], [self.chunk(1, 2, "one\ntwo")]
        )
        self.assertFalse(result["complete"])
        self.assertTrue(result["issues"])


class ReadingPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = {}
        for identifier, intent, request, fixture in CASES:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                kwargs = {"competition": "CUMCM", "request": request}
                if fixture:
                    build_project(ROOT, root, fixture)
                    before = tree_hashes(root)
                    kwargs.update(project_root=root, question="Q1")
                plan = resolve_runtime(intent, **kwargs)
                if fixture and before != tree_hashes(root):
                    raise AssertionError("Resolver wrote to synthetic project")
                cls.plans[identifier] = plan

    def consume_rule_source(self, plan, path, surface="read_now", condition=None, heading=None):
        commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        raw = (ROOT / path).read_bytes()
        self.assertEqual(raw, subprocess.check_output(["git", "-C", str(ROOT), "show", f"{commit}:{path}"]))
        rows, _ = read_stage.select_sources(plan, ROOT, surface, condition=condition)
        matching = [row for row in rows if row["path"] == path]
        self.assertEqual(len(matching), 1)
        row = matching[0]
        self.assertEqual(row["resolution"], "exact")
        self.assertIsNone(row["fallback_reason"])
        first = read_stage.extract(plan, ROOT, commit, surface, path, condition=condition, heading=heading, chunk_lines=2048)
        required_ranges = row["ranges"]
        planned_bytes = row["planned_bytes"]
        if heading is not None:
            self.assertEqual(first["selected_heading"], heading)
            required_ranges = first["required_ranges"]
            planned_bytes = first["planned_bytes"]
        parts = [first] + [
            read_stage.extract(plan, ROOT, commit, surface, path, condition=condition, heading=heading,
                               chunk_lines=2048, chunk_index=index)
            for index in range(1, first["chunk_count"])
        ]
        for part in parts:
            self.assertEqual(part["source_identity"], {
                "path": path, "selected_commit": commit, "sha256": hashlib.sha256(raw).hexdigest(), "blob_id": None,
            })
            self.assertEqual(part["resolution"], "exact")
            self.assertIsNone(part["fallback_reason"])
            self.assertEqual(part["gate_status"], "not_executed_by_reader")
            self.assertEqual(part["required_ranges"], required_ranges)
        coverage = READING.validate_chunk_coverage(
            required_ranges, [part["returned_chunk"] for part in parts], expected_source=raw,
        )
        self.assertTrue(coverage["complete"], coverage)
        self.assertEqual(coverage["byte_verification"], "verified")
        selected = "".join(part["returned_chunk"]["text"] for part in parts)
        self.assertEqual(len(selected.encode("utf-8")), planned_bytes)
        return selected

    def test_verified_facts_and_style_are_narrow(self):
        for case, profile in (("facts_current", "framework_result_sync"), ("style_current", "figure_style")):
            with self.subTest(case=case):
                reading = self.plans[case]["reading_plan"]
                self.assertEqual(reading["profile"], profile)
                self.assertEqual(reading["status"], "planned")
                self.assertGreater(reading["metrics"]["planned_project_read_bytes"], 0)

    def test_unscoped_ambiguous_changed_and_stale_never_take_shortcut(self):
        for case in ("facts_unscoped", "facts_model_change", "facts_ambiguous", "facts_stale_framework",
                     "facts_hash_drift", "facts_identity_drift", "facts_stale_dependency", "style_unscoped",
                     "style_data_change", "style_figure_drift", "style_no_approval", "mixed"):
            with self.subTest(case=case):
                self.assertEqual(self.plans[case]["reading_plan"]["profile"], "full")

    def check_matlab_style_section(self, plan):
        catalogue = self.consume_rule_source(plan, MATLAB_README, "conditional", MATLAB_PLOT_API)
        self.assertIn("## MATLAB 配色与排版参数", catalogue)
        self.assertNotIn("```matlab", catalogue)
        heading = "## MATLAB 配色与排版参数"
        selected = self.consume_rule_source(plan, MATLAB_README, "conditional", MATLAB_PLOT_API, heading)
        raw = (ROOT / MATLAB_README).read_text(encoding="utf-8")
        intro = raw[:raw.index("\n## ") + 1]
        start = raw.index(heading + "\n")
        end = raw.index("\n## ", start) + 1
        self.assertEqual(selected, intro + raw[start:end])
        return len(selected.encode("utf-8"))

    def test_mixed_style_and_new_figure_reads_both_actual_authorities(self):
        request = "只修改现有图的配色，另外补充一张新图，保持数据和坐标口径不变。"
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "current")
            plan = resolve_runtime(
                "figures", competition="CUMCM", request=request,
                project_root=project, question="Q1",
            )
        reading = plan["reading_plan"]
        self.assertEqual(reading["profile"], "figure_style_and_design")
        self.assertEqual(reading["status"], "planned")
        figures = [row for row in reading["read_now"]
                   if row["path"] == "modules/04_figure_evidence.md"]
        self.assertEqual(len(figures), 1)
        source = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        source_lines = source.splitlines(keepends=True)
        selected = "".join(
            "".join(source_lines[start - 1:end])
            for start, end in figures[0]["ranges"]
        )
        self.assertIn("只改样式时保留原模型与数据绑定", selected)
        self.assertIn("## 选择图型和版式", selected)
        paths = {row["path"] for row in reading["read_now"]}
        self.assertIn("templates/figure/result_figure_contract.md", paths)
        self.assertIn("templates/figure/result_figure_qa.md", paths)
        self.assertIn("模型论文框架.md", paths)
        self.assertIn("state/project_state.yaml", paths)
        self.assertIn("问题一求解/q1_plot.m", {path.replace("\\", "/") for path in paths})
        for path in ("templates/figure/chart_selection.md",
                     "templates/figure/figure_enhancement_patterns.md"):
            self.assertTrue(any(row["path"] == path and row["when"]
                                for row in reading["conditional"]))
        matlab = [row for row in reading["conditional"] if row["path"] == MATLAB_README]
        self.assertEqual(len(matlab), 1)
        self.assertEqual(matlab[0]["when"], MATLAB_PLOT_API)
        self.assertEqual(matlab[0]["selectors"], {"section_index": True})
        section_bytes = self.check_matlab_style_section(plan)
        print(json.dumps({"matlab_api_consumption": [{
            "case": "style_and_design", "condition": MATLAB_PLOT_API,
            "source_sha256": matlab[0]["sha256"], "actual_bytes": section_bytes,
            "complete": True, "whole_file_fallback": False,
        }]}, ensure_ascii=False, separators=(",", ":")))
        self.assertEqual(
            [tool["name"] for tool in reading["tool_interfaces"]],
            [gate["name"] for gate in plan["pre_delivery_gates"]],
        )

    def test_mixed_figure_unapproved_old_figure_keeps_new_design_readable(self):
        request = "只修改现有图的配色，另外补充一张新图，保持数据和坐标口径不变。"
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "no_figure_approval")
            plan = resolve_runtime(
                "figures", competition="CUMCM", request=request,
                project_root=project, question="Q1",
            )
        reading = plan["reading_plan"]
        self.assertEqual(reading["profile"], "figure_design")
        self.assertEqual(reading["status"], "evidence_required")
        self.assertTrue(any("approval" in reason for reason in reading["reasons"]))
        paths = {row["path"] for row in reading["read_now"]}
        self.assertIn("modules/04_figure_evidence.md", paths)
        self.assertIn("templates/figure/result_figure_contract.md", paths)
        self.assertNotIn("问题一求解/q1_plot.m", paths)

    def test_mixed_figure_with_real_semantic_change_stays_full(self):
        request = "只修改现有图的配色，新增模型约束，并补充一张新图。"
        plan = resolve_runtime("figures", competition="CUMCM", request=request)
        self.assertEqual(plan["reading_plan"]["profile"], "full")

    def test_machine_closure_and_gates_preserved_exactly(self):
        for identifier, plan in self.plans.items():
            with self.subTest(case=identifier):
                reading = plan["reading_plan"]
                self.assertEqual(reading["schema_version"], "1.1.0")
                self.assertEqual(reading["machine_dependencies"], plan["assurance"]["dependency_closure"])
                self.assertEqual(reading["authority_fingerprint"], plan["assurance"]["authority_fingerprint"])
                tools = {row["name"]: row for row in reading["tool_interfaces"]}
                for gate in plan["pre_delivery_gates"]:
                    self.assertEqual({k: tools[gate["name"]][k] for k in gate}, gate)
                self.assertIsNone(reading["metrics"]["actual_read_tokens"])
                self.assertIsNone(reading["metrics"]["actual_read_bytes"])

    def test_g17_multi_formal_intents_preserve_gate_sequence_and_distinct_inputs(self):
        plan = resolve_runtime(["figures", "full_submission"], competition="CUMCM")
        expected = [
            "semantic_governance",
            "project_sync",
            "submission_package_validation",
        ]
        gate_names = [gate["name"] for gate in plan["pre_delivery_gates"]]
        reading_names = [
            tool["name"] for tool in plan["reading_plan"]["tool_interfaces"]
        ]

        self.assertEqual(gate_names, expected)
        self.assertEqual(reading_names, expected)
        self.assertEqual(len(gate_names), len(set(gate_names)))
        self.assertEqual(plan["delivery_scope"], "submission")

        tools = {tool["name"]: tool for tool in plan["reading_plan"]["tool_interfaces"]}
        for gate in plan["pre_delivery_gates"]:
            with self.subTest(gate=gate["name"]):
                self.assertEqual(
                    {key: tools[gate["name"]][key] for key in gate},
                    gate,
                )
        project_sync = next(
            gate for gate in plan["pre_delivery_gates"]
            if gate["name"] == "project_sync"
        )
        package_validation = next(
            gate for gate in plan["pre_delivery_gates"]
            if gate["name"] == "submission_package_validation"
        )
        self.assertNotEqual(project_sync["inputs"], package_validation["inputs"])
        self.assertNotEqual(project_sync["path"], package_validation["path"])

    def test_consumer_protocol_uses_existing_authorities_without_parallel_stage_registry(self):
        contract = yaml.safe_load(
            (ROOT / "core/runtime_assurance_contract.yaml").read_text(encoding="utf-8")
        )
        protocol = contract["reading_plan"]["consumer_protocol"]
        self.assertEqual(
            protocol["writing_stage_sequence_authority"],
            "core/writing_runtime_contract.yaml#template_first_progressive_authoring.stages",
        )
        self.assertEqual(protocol["selection_authority"], "core/workflow_router.yaml#reading_policy")
        self.assertIn("cross_chat_resume", protocol["re_read_triggers"])
        self.assertIn("paper_chapter_change", protocol["re_read_triggers"])
        self.assertEqual(protocol["source_consumption"]["unknown_condition"], "unresolved_not_false")
        self.assertEqual(protocol["source_consumption"]["applicability_context"], "reading_plan.applicability_context")
        self.assertEqual(protocol["source_consumption"]["selector_failure"], "reading_plan.selector_failure")
        self.assertEqual(protocol["source_consumption"]["missing_source"], "reading_plan.missing_source")
        self.assertEqual(protocol["ranged_or_chunked_reads"]["source_identity"], "same_reading_plan.source_identity_for_every_chunk")
        self.assertTrue(protocol["source_consumption"]["plan_or_hash_is_not_consumption_evidence"])
        self.assertEqual(
            contract["reading_plan"]["fields"],
            ["schema_version", "profile", "status", "reasons", "read_now", "conditional",
             "tool_interfaces", "project_backend_navigation", "project_sources", "machine_dependencies",
             "authority_fingerprint", "metrics"],
        )
        self.assertNotIn("stages", protocol)
        writing = yaml.safe_load(
            (ROOT / "core/writing_runtime_contract.yaml").read_text(encoding="utf-8")
        )
        self.assertTrue(writing["template_first_progressive_authoring"]["stages"])

    def test_distinct_conditional_triggers_for_same_source_are_preserved(self):
        plan = deepcopy(self.plans["new_field"])
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        path = "templates/figure/figure_enhancement_patterns.md"
        router["reading_policy"]["profiles"]["figure_design"]["conditional"] = [
            {"path": path, "when": "trigger_alpha"},
            {"path": path, "when": "trigger_beta"},
        ]
        reading = READING.build_reading_plan(ROOT, plan, router, manifest)
        rows = [row for row in reading["conditional"] if row["path"] == path]
        triggers = {row["when"] for row in rows}
        self.assertTrue({"trigger_alpha", "trigger_beta"}.issubset(triggers))

    def test_tool_routes_do_not_preload_implementation(self):
        for case in ("project_sync", "receipt"):
            reading = self.plans[case]["reading_plan"]
            self.assertTrue(reading["tool_interfaces"])
            self.assertFalse(any(r["path"].endswith(".py") for r in reading["read_now"]))
            self.assertTrue(any(r["path"].endswith(".py") for r in reading["conditional"]))
        plan = self.plans["project_sync"]
        path = "core/state_transition_contract.yaml"
        rows = plan["reading_plan"]["read_now"]
        paths = [row["path"] for row in rows]
        index = paths.index(path)
        self.assertEqual(paths[index - 1:index + 2],
                         ["core/output_contract.yaml", path, "core/user_execution_contract.yaml"])
        row = rows[index]
        raw = (ROOT / path).read_bytes()
        self.assertEqual(row["selectors"], {})
        self.assertEqual(row["resolution"], "exact")
        self.assertEqual(row["ranges"], [[1, len(raw.splitlines())]])
        self.assertEqual(row["planned_bytes"], len(raw))
        commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        returned = read_stage.extract(plan, ROOT, commit, "read_now", path, chunk_lines=len(raw.splitlines()))
        self.assertEqual(returned["chunk_count"], 1)
        self.assertEqual(returned["returned_chunk"]["text"].encode("utf-8"), raw)

    def test_python_time_series_uses_only_its_backend_and_relevant_manual_sections(self):
        chart = "templates/figure/chart_selection.md"
        enhancement = "templates/figure/figure_enhancement_patterns.md"
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            build_project(ROOT, project, "current")
            state_path = project / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            state["plotting"] = {"backend": "python", "selection_reason": "时间序列图采用 Matplotlib"}
            for question in state["subproblems"].values():
                question.pop("matlab_script", None)
                for field in ("artifact_hashes", "validated_artifact_hashes"):
                    question.get(field, {}).pop("matlab_script", None)
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            plan = resolve_runtime("figures", competition="CUMCM", request="补一张时间序列图并局部放大",
                                   project_root=project, question="Q1")
            reading = plan["reading_plan"]
            paths = {row["path"] for surface in ("read_now", "conditional") for row in reading[surface]}
            self.assertNotIn(MATLAB_README, paths)
            self.assertIn("templates/plot/python/README.md", paths)
            selected = [self.consume_rule_source(plan, chart)]
            sections = (
                (chart, "candidate_visual_structure_is_being_selected", "## 时间与状态轨迹"),
                (enhancement, "selected_enhancement_requires_an_implementation_pattern", "## 局部放大"),
            )
            for path, condition, heading in sections:
                selected.append(self.consume_rule_source(plan, path, "conditional", condition))
                body = self.consume_rule_source(plan, path, "conditional", condition, heading)
                self.assertIn(heading, body)
                self.assertNotIn("## 三维视图", body)
                self.assertNotIn("## 空间与网络", body)
                selected.append(body)
            self.assertLessEqual(sum(len(text.encode("utf-8")) for text in selected), 6000)

    def test_new_figure_keeps_selection_and_enhancement_available(self):
        reading = self.plans["new_field"]["reading_plan"]
        paths = {r["path"] for r in reading["read_now"]}
        self.assertNotIn("templates/figure/figure_enhancement_patterns.md", paths)
        for path in ("templates/figure/chart_selection.md", "templates/figure/figure_enhancement_patterns.md"):
            self.assertTrue(any(r["path"] == path and r["when"] for r in reading["conditional"]))
        measurements = []
        for case in ("new_field", "style_current"):
            with self.subTest(case=case):
                plan = self.plans[case]
                selected = plan["reading_plan"]
                self.assertNotIn(MATLAB_README, {row["path"] for row in selected["read_now"]})
                rows = [row for row in selected["conditional"] if row["path"] == MATLAB_README]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["when"], MATLAB_PLOT_API)
                self.assertEqual(rows[0]["selectors"], {"section_index": True})
                unresolved, symbolic = read_stage.select_sources(plan, ROOT, "conditional")
                self.assertEqual(unresolved, [])
                self.assertEqual(symbolic[0]["status"], "unresolved_condition")
                # Explicit condition selection proves source consumption, not automatic eligibility.
                section_bytes = self.check_matlab_style_section(plan)
                measurements.append({
                    "case": case, "condition": MATLAB_PLOT_API, "source_sha256": rows[0]["sha256"],
                    "actual_bytes": section_bytes, "complete": True, "whole_file_fallback": False,
                })
        print(json.dumps({"matlab_api_consumption": measurements}, ensure_ascii=False, separators=(",", ":")))

    def test_review_profile_reads_delegated_authorities_and_preserves_competition_pack(self):
        commit = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True,
        ).strip()
        raw = (ROOT / PROTOCOL).read_bytes()
        self.assertEqual(raw, subprocess.check_output(["git", "-C", str(ROOT), "show", f"{commit}:{PROTOCOL}"]))
        digest = hashlib.sha256(raw).hexdigest()
        lines = raw.decode("utf-8").splitlines(keepends=True)
        titles = [line.rstrip("\r\n") for line in lines]
        section_heading, next_heading = "## 让图表参与论证", "## 统一术语并规范引用和行文"
        self.assertEqual(titles.count(section_heading), 1)
        self.assertEqual(titles.count(next_heading), 1)
        figure_section = "".join(lines[titles.index(section_heading):titles.index(next_heading)])
        preface = "".join(lines[:next(i for i, line in enumerate(lines) if line.startswith("## "))])
        figure_raw = (ROOT / FIGURE).read_bytes()
        figure_lines = figure_raw.decode("utf-8").splitlines(keepends=True)
        figure_titles = [line.rstrip("\r\n") for line in figure_lines]
        boundaries = [i for i, line in enumerate(figure_lines) if line.startswith("## ")]
        figure_preface = "".join(figure_lines[:boundaries[0]])

        def section(heading):
            self.assertEqual(figure_titles.count(heading), 1)
            start = figure_titles.index(heading)
            end = next((i for i in boundaries if i > start), len(figure_lines))
            return "".join(figure_lines[start:end])

        publication, mechanism = section(PUBLICATION_HEADING), section(MECHANISM_HEADING)

        def consume(plan):
            rows = [row for row in plan["reading_plan"]["read_now"] if row["path"] == PROTOCOL]
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row["resolution"], "exact")
            self.assertIsNone(row["fallback_reason"])
            first = read_stage.extract(plan, ROOT, commit, "read_now", PROTOCOL, chunk_lines=2048)
            parts = [first] + [
                read_stage.extract(plan, ROOT, commit, "read_now", PROTOCOL,
                                   chunk_lines=2048, chunk_index=index)
                for index in range(1, first["chunk_count"])
            ]
            for part in parts:
                self.assertEqual(part["source_identity"], {
                    "path": PROTOCOL, "selected_commit": commit, "sha256": digest, "blob_id": None,
                })
                self.assertEqual(part["resolution"], "exact")
                self.assertEqual(part["gate_status"], "not_executed_by_reader")
                self.assertEqual(part["required_ranges"], row["ranges"])
            coverage = READING.validate_chunk_coverage(
                row["ranges"], [part["returned_chunk"] for part in parts], expected_source=raw,
            )
            self.assertTrue(coverage["complete"], coverage)
            self.assertEqual(coverage["byte_verification"], "verified")
            selected = "".join(part["returned_chunk"]["text"] for part in parts)
            self.assertEqual(len(selected.encode("utf-8")), row["planned_bytes"])
            return selected

        def assert_complete_protocol(selected):
            self.assertIn(preface, selected)
            self.assertIn(figure_section, selected)
            for rule in (
                "活动模板确定一级标题", "Word 查标题、题注与交叉引用",
                "按原精度判断", "百分点",
            ):
                self.assertIn(rule, selected)

        cases = (
            ("cumcm", "review", "CUMCM", "packs/competition/cumcm.md", None),
            ("mcm", "review", "MCM", "packs/competition/mcm_icm.md", None),
            ("unknown", "review", "Synthetic Contest", "packs/competition/auto.md", None),
            ("unspecified", "review", None, "packs/competition/auto.md", None),
            ("word_readonly", None, "CUMCM", "packs/competition/cumcm.md", "只审查 Word 论文，不修改任何文件"),
        )
        measurements = []
        for case_id, intent, competition, competition_pack, request in cases:
            with self.subTest(case=case_id):
                plan = resolve_runtime(intent, competition=competition, request=request)
                self.assertEqual(plan["intents"], ["review"])
                reading = plan["reading_plan"]
                self.assertEqual(reading["profile"], "review")
                paths = {row["path"] for row in reading["read_now"]}
                self.assertTrue({
                    "modules/06_review_delivery.md",
                    "modules/06_review/content_review.md",
                    "modules/06_review/final_delivery.md",
                    "modules/05_writing/paper_writing_protocol.md",
                    "modules/04_figure_evidence.md",
                    "core/writing_reasoning_contract.yaml",
                    "core/output_contract.yaml",
                    "core/workbook_schema.yaml",
                    "config/competition_profiles.yaml",
                    competition_pack,
                }.issubset(paths))
                self.assertNotIn("templates/latex/cumcm/hsk/template_manifest.yaml", paths)
                source = next(row for row in reading["read_now"] if row["path"] == PROTOCOL)
                self.assertEqual(source["selectors"], {"headings": REVIEW_PROTOCOL_HEADINGS})
                self.assertIsNone(source["when"])
                reasoning = next(row for row in reading["read_now"]
                                 if row["path"] == "core/writing_reasoning_contract.yaml")
                self.assertEqual(reasoning["selectors"], {})
                self.assertEqual(reasoning["planned_bytes"], reasoning["source_bytes"])
                conditional = reading["conditional"]
                self.assertTrue(any(row["path"] == "templates/latex/cumcm/hsk/template_manifest.yaml"
                                    and row["when"] == "current_shared_modular_latex_review"
                                    for row in conditional))
                self.assertTrue(any(row["path"] == "modules/05_latex_compile_quality.md"
                                    and row["when"] == "final_latex_pdf_review"
                                    for row in conditional))
                self.assertTrue(any(row["path"] == "modules/05_writing/paper_writing_protocol.md"
                                    and row["when"] == "current_shared_modular_latex_review"
                                    and row["selectors"] == {"headings": ["### 核对装配后的章节交接"]}
                                    for row in conditional))
                self.assertFalse(any(row["when"] == "current_cumcm_review" for row in conditional))
                self.assertEqual(reading["machine_dependencies"], plan["assurance"]["dependency_closure"])
                self.assertEqual(reading["authority_fingerprint"], plan["assurance"]["authority_fingerprint"])
                gate_names = [row["name"] for row in plan["pre_delivery_gates"]]
                tool_names = [row["name"] for row in reading["tool_interfaces"]]
                self.assertEqual(tool_names, gate_names)
                selected = consume(plan)
                assert_complete_protocol(selected)
                actual_figure_section = selected[selected.index(section_heading):selected.index(next_heading)]
                self.assertEqual(actual_figure_section, figure_section)
                figure_row = next(row for row in reading["read_now"] if row["path"] == FIGURE)
                self.assertEqual(figure_row["selectors"], {"headings": REVIEW_FIGURE_HEADINGS})
                self.assertIsNone(figure_row["when"])
                figure_text = self.consume_rule_source(plan, FIGURE)
                self.assertIn(figure_preface, figure_text)
                self.assertIn(publication, figure_text)
                self.assertNotIn(mechanism, figure_text)
                branch = [row for row in conditional if row["when"] == MECHANISM_REVIEW]
                self.assertEqual([row["path"] for row in branch], [FIGURE, MECHANISM_QA])
                self.assertEqual([row["selectors"] for row in branch],
                                 [{"headings": [MECHANISM_HEADING]}, {}])
                unresolved, _ = read_stage.select_sources(plan, ROOT, "conditional")
                self.assertEqual(unresolved, [])
                mechanism_text = self.consume_rule_source(plan, FIGURE, "conditional", MECHANISM_REVIEW)
                self.assertIn(figure_preface, mechanism_text)
                self.assertIn(mechanism, mechanism_text)
                qa = self.consume_rule_source(plan, MECHANISM_QA, "conditional", MECHANISM_REVIEW)
                self.assertEqual(qa.encode("utf-8"), (ROOT / MECHANISM_QA).read_bytes())
                measurements.append({
                    "case": case_id, "competition": competition,
                    "carrier": "Word" if case_id == "word_readonly" else "review",
                    "actual_protocol_bytes": len(selected.encode("utf-8")),
                    "actual_figure_section_bytes": len(actual_figure_section.encode("utf-8")),
                    "actual_figure_bytes": len(figure_text.encode("utf-8")),
                    "actual_publication_bytes": len(publication.encode("utf-8")),
                    "explicit_mechanism_condition_bytes": len((mechanism_text + qa).encode("utf-8")),
                    "whole_file_fallback": False, "complete": True,
                })

        self.assertEqual(len(measurements), len(cases))
        # The old conditional-only layout still returns text, but omits a whole rule section.
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_bytes())
        profile = router["reading_policy"]["profiles"]["review"]
        declared = next(row for row in profile["read_now"] if row["path"] == PROTOCOL)
        declared["headings"].remove(section_heading)
        profile["conditional"].insert(1, {
            "path": PROTOCOL, "headings": [section_heading],
            "when": "current_cumcm_review",
        })
        legacy = deepcopy(plan)
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_bytes())
        legacy["reading_plan"] = READING.build_reading_plan(ROOT, legacy, router, manifest)
        selected = consume(legacy)
        self.assertIn("### 连接段落与各问", selected)
        self.assertTrue(any(row["when"] == "current_cumcm_review"
                            for row in legacy["reading_plan"]["conditional"]))
        with self.assertRaises(AssertionError):
            assert_complete_protocol(selected)
        figure_declared = next(row for row in profile["read_now"] if row["path"] == FIGURE)
        figure_declared["headings"].remove(PUBLICATION_HEADING)
        legacy["reading_plan"] = READING.build_reading_plan(ROOT, legacy, router, manifest)
        old_figure = self.consume_rule_source(legacy, FIGURE)
        self.assertIn("## 将批准图片写入论文", old_figure)
        self.assertNotIn(publication, old_figure)
        print(json.dumps({"review_protocol_consumption": measurements, "source_commit": commit,
                          "source_sha256": digest, "figure_source_sha256": hashlib.sha256(figure_raw).hexdigest(),
                          "mechanism_qa_sha256": hashlib.sha256((ROOT / MECHANISM_QA).read_bytes()).hexdigest()},
                         ensure_ascii=False, separators=(",", ":")))

    def test_progressive_writing_delegates_existing_preflight(self):
        plan = self.plans["cumcm_writing"]
        self.assertEqual(plan["reading_plan"]["delegated_writing_sequence"], plan["writing_runtime"])
        self.assertEqual(plan["runtime_plan"]["writing_runtime"], plan["writing_runtime"])
        authority = yaml.safe_load((ROOT / RUNTIME).read_bytes())["template_first_progressive_authoring"]["stages"]
        self.assertEqual(plan["writing_runtime"]["authoring_sequence"], authority)
        self.assertEqual(plan["writing_runtime"]["execution_mode"], "template_first_progressive_authoring")

    def test_all_configured_selectors_match_current_sources(self):
        for identifier, plan in self.plans.items():
            with self.subTest(case=identifier):
                for row in plan["reading_plan"]["read_now"] + plan["reading_plan"]["conditional"]:
                    self.assertEqual(row["resolution"], "exact", row["fallback_reason"])

    def test_read_projection_does_not_mutate_input_plan(self):
        plan = deepcopy(self.plans["new_field"])
        before = deepcopy(plan)
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text())
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text())
        READING.build_reading_plan(ROOT, plan, router, manifest)
        self.assertEqual(plan, before)

    def test_missing_profile_falls_back_and_unknown_schema_errors(self):
        plan = self.plans["new_field"]
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text())
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text())
        del router["reading_policy"]["profiles"]["figure_design"]
        self.assertEqual(READING.build_reading_plan(ROOT, plan, router, manifest)["profile"], "full")
        router["reading_policy"]["schema_version"] = "999"
        with self.assertRaises(ValueError):
            READING.build_reading_plan(ROOT, plan, router, manifest)

    def test_legacy_name_declarations_never_qualify_as_verified(self):
        plan = resolve_runtime("framework_sync", request="仅同步已验收结果摘要，不修改模型。",
                               available_artifacts=["locked_model_spec", "accepted_solution_workbook"])
        self.assertEqual(plan["reading_plan"]["profile"], "full")

    def test_historical_accepted_labels_without_project_policy_stay_unqualified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_project(ROOT, root, "current")
            path = root / "state/project_state.yaml"
            state = yaml.safe_load(path.read_text(encoding="utf-8"))
            state.pop("execution")
            question = state["subproblems"]["Q1"]
            for field in ("code", "primary_code_sha256", "result_analysis_code",
                          "analysis_code_sha256", "data_hash", "validated_data_hash", "solver_execution"):
                question.pop(field, None)
            for field in ("artifact_hashes", "validated_artifact_hashes"):
                for layer in ("data", "primary_code", "analysis_code"):
                    question.get(field, {}).pop(layer, None)
            path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
            before = tree_hashes(root)
            plan = resolve_runtime("framework_sync", request="仅同步已验收结果摘要，不修改模型。",
                                   project_root=root, question="Q1", competition="CUMCM")
            self.assertEqual(tree_hashes(root), before)
            self.assertEqual(plan["assurance"]["status"], "review_required")
            self.assertEqual(plan["assurance"]["context"]["backend_policy"]["kind"], "legacy_unresolved")
            self.assertNotIn("validated_results", plan["assurance"]["artifact_assurance"]["effective_artifacts"])
            self.assertEqual(plan["reading_plan"]["profile"], "full")

    def test_backend_authority_is_precise_for_numeric_entry_routes(self):
        for intent in ("model_selection", "advanced_method"):
            with self.subTest(intent=intent):
                plan = resolve_runtime(intent, objective="optimization", structures=["network"],
                                       solver_backend="auto")
                self.assertIsInstance(plan["runtime_plan"]["solver_backend"], dict)
                rows = [row for row in plan["reading_plan"]["read_now"]
                        if row["path"] == "core/user_execution_contract.yaml"]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["selectors"], {"yaml_paths": ["solver_backends"]})
                self.assertEqual(rows[0]["resolution"], "exact")
                self.assertLess(rows[0]["planned_bytes"], rows[0]["source_bytes"])
                line_count = len((ROOT / "core/user_execution_contract.yaml").read_text(encoding="utf-8").splitlines())
                self.assertLess(sum(end - start + 1 for start, end in rows[0]["ranges"]), line_count)
                self.assertIsNone(plan["reading_plan"]["project_backend_navigation"])
        for intent in ("project_sync", "returned_workbook_validation"):
            with self.subTest(intent=intent):
                plan = resolve_runtime(intent)
                rows = [row for row in plan["reading_plan"]["read_now"]
                        if row["path"] == "core/user_execution_contract.yaml"]
                self.assertEqual(len(rows), 1)
                self.assertIn("solver_backends", rows[0]["selectors"]["yaml_paths"])
                self.assertEqual(rows[0]["resolution"], "exact")

    def test_backend_navigation_is_project_only_and_never_a_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_project(ROOT, root, "current")
            original = tree_hashes(root)
            router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
            manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
            for requested, expect_navigation in ((None, False), ("matlab", True)):
                with self.subTest(requested=requested):
                    plan = resolve_runtime("code_and_solution", project_root=root, question="Q1",
                                           solver_backend=requested)
                    self.assertEqual(tree_hashes(root), original)
                    before_projection = deepcopy(plan)
                    READING.build_reading_plan(ROOT, plan, router, manifest)
                    self.assertEqual(plan, before_projection)
                    self.assertEqual(plan["reading_plan"]["machine_dependencies"],
                                     plan["assurance"]["dependency_closure"])
                    self.assertEqual([tool["name"] for tool in plan["reading_plan"]["tool_interfaces"]],
                                     [gate["name"] for gate in plan["pre_delivery_gates"]])
                    navigation = plan["reading_plan"]["project_backend_navigation"]
                    self.assertEqual(navigation is not None, expect_navigation)
                    self.assertFalse(any(gate["name"] == "project_solver_backend"
                                         for gate in plan["pre_delivery_gates"]))
                    if navigation:
                        authority = next(row for row in plan["reading_plan"]["read_now"]
                                         if row["path"] == "core/user_execution_contract.yaml")
                        self.assertEqual(navigation["path"], "scripts/project_solver_backend.py")
                        self.assertEqual(navigation["operations"], ["inspect", "select", "migrate"])
                        self.assertIs(navigation["execute"], False)
                        self.assertIs(navigation["pre_delivery_gate"], False)
                        self.assertIn("navigation_only", navigation["boundary"])
                        self.assertEqual(len(navigation["source_sha256"]), 64)
                        self.assertEqual(navigation["authority"]["sha256"], authority["sha256"])
                        self.assertEqual(plan["assurance"]["status"], "review_required")
                        self.assertEqual(authority["planned_bytes"], authority["source_bytes"])

            design = resolve_runtime("model_selection", project_root=root, question="Q1")
            self.assertEqual(tree_hashes(root), original)
            authority = next(row for row in design["reading_plan"]["read_now"]
                             if row["path"] == "core/user_execution_contract.yaml")
            self.assertEqual(authority["resolution"], "exact")
            self.assertLess(authority["planned_bytes"], authority["source_bytes"])

            state_path = root / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            state.pop("execution")
            for stage, backend in (("primary", "python"), ("analysis", "matlab")):
                state["subproblems"]["Q1"]["solver_execution"][stage].update(
                    backend=backend, selection_reason="historical declaration",
                )
            state["subproblems"]["Q1"]["result_analysis_code"] = "问题一求解/q1_analysis.m"
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            historical = tree_hashes(root)
            plan = resolve_runtime("code_and_solution", project_root=root, question="Q1")
            self.assertEqual(tree_hashes(root), historical)
            self.assertEqual(plan["assurance"]["context"]["backend_policy"]["kind"], "legacy_mixed")
            self.assertEqual(plan["assurance"]["status"], "review_required")
            self.assertIs(plan["reading_plan"]["project_backend_navigation"]["execute"], False)
            self.assertFalse(any(tool["name"] == "project_solver_backend"
                                 for tool in plan["reading_plan"]["tool_interfaces"]))
            authority = next(row for row in plan["reading_plan"]["read_now"]
                             if row["path"] == "core/user_execution_contract.yaml")
            self.assertEqual(authority["planned_bytes"], authority["source_bytes"])

    def test_missing_or_ambiguous_backend_selector_never_becomes_empty_rule(self):
        plan = resolve_runtime("model_selection", objective="optimization", structures=["network"],
                               solver_backend="auto")
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        for selector in (["missing_backend_selector"], [], ["solver_backends"]):
            with self.subTest(selector=selector):
                changed = deepcopy(router)
                authority = changed["reading_policy"]["project_backend_navigation"]["authority_read"]
                authority["yaml_paths"] = selector
                if selector == ["solver_backends"]:
                    authority["headings"] = ["## impossible for YAML"]
                row = next(row for row in READING.build_reading_plan(ROOT, plan, changed, manifest)["read_now"]
                           if row["path"] == "core/user_execution_contract.yaml")
                self.assertEqual(row["resolution"], "whole_file_fallback")
                self.assertTrue(row["fallback_reason"])
                self.assertEqual(row["planned_bytes"], row["source_bytes"])
        missing = deepcopy(router)
        del missing["reading_policy"]["project_backend_navigation"]
        with self.assertRaisesRegex(ValueError, "project backend reading navigation is missing"):
            READING.build_reading_plan(ROOT, plan, missing, manifest)
        missing = deepcopy(router)
        del missing["reading_policy"]["project_backend_navigation"]["decision_intents"]
        with self.assertRaisesRegex(ValueError, "project backend decision intents are missing"):
            READING.build_reading_plan(ROOT, plan, missing, manifest)
        missing = deepcopy(router)
        missing["reading_policy"]["project_backend_navigation"]["authority_read"]["path"] = "core/missing_backend_contract.yaml"
        with self.assertRaises(FileNotFoundError):
            READING.build_reading_plan(ROOT, plan, missing, manifest)


if __name__ == "__main__":
    unittest.main()
