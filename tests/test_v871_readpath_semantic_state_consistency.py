from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml


ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = ROOT / "core" / "bootstrap.yaml"
REASONING = ROOT / "core" / "writing_reasoning_contract.yaml"
RUNTIME = ROOT / "core" / "writing_runtime_contract.yaml"
MODEL_DESIGN = ROOT / "modules" / "02_model_design.md"
FRAMEWORK = ROOT / "templates" / "model" / "model_paper_framework.md"
FINAL_REVIEW_TEMPLATE = ROOT / "templates" / "review" / "final_review_matrix.yaml"
FORMULA_TRACE_HEADER = (
    "| Formula ID | 对应小问 | Role | Source | Depends on | Derivation | "
    "Destination | 代码/证据锚点 | 状态 |"
)


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class TestV871ReadPathSemanticStateConsistency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bootstrap = load_yaml(BOOTSTRAP)
        cls.reasoning = load_yaml(REASONING)
        cls.runtime = load_yaml(RUNTIME)
        cls.model_design = read(MODEL_DESIGN)
        cls.framework = read(FRAMEWORK)
        cls.review_template = load_yaml(FINAL_REVIEW_TEMPLATE)
        cls.scorer = load_module("score_submission_v871", ROOT / "scripts" / "score_submission.py")
        cls.framework_validator = load_module(
            "validate_model_paper_framework_v871", ROOT / "scripts" / "validate_model_paper_framework.py"
        )
        cls.review_config = json.loads((ROOT / "config" / "review_weights.json").read_text(encoding="utf-8"))

    def _hydrated_review_report(self) -> dict:
        report = copy.deepcopy(self.review_template)
        context = report["review_context"]
        context.update(
            skill_version=str(self.bootstrap["skill_version"]),
            competition_profile="demo",
            edition="2026",
            rule_verification_status="verified",
            rule_verified_at="2026-09-05",
            rule_source="https://example.invalid/official-rules",
            delivery_mode="reproducibility",
            source_bundle_sha256="a" * 64,
            compiled_pdf_sha256="b" * 64,
        )
        for entry in report["coverage"]:
            entry["status"] = "passed"
            entry["evidence"] = f"review evidence for {entry['check_family']}"
        report["scores"] = {name: 80 for name in self.review_config["dimensions"]}
        report["evidence"] = {name: f"evidence:{name}" for name in self.review_config["dimensions"]}
        return report

    @staticmethod
    def _v08_framework(
        *,
        formula_roles: str = "F1 final",
        summary: str = "inline",
        proposition: str = "not_assessed",
        algorithm: str = "not_needed",
        reasoning: str = "no",
        preflight_status: str = "current",
        include_preflight: bool = True,
        formula_role: str = "final_model_relation",
        formula_status: str = "closed",
    ) -> str:
        preflight = ""
        if include_preflight:
            preflight = f"""
### 逐问写作能力预检

| 小问 | Formula Roles | Core Model Summary | Proposition / Proof | Algorithm Presentation | 需加载的条件资源 | Full Reasoning | Preflight Status |
|---|---|---|---|---|---|---|---|
| Q1 | {formula_roles} | {summary} | {proposition} | {algorithm} |  | {reasoning} | {preflight_status} |
"""
        algorithm_trace = ""
        if algorithm in {"stepwise", "pseudocode"}:
            algorithm_trace = """
### Algorithm Trace

| Algorithm ID | 小问 | 角色 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | Python 锚点 | 呈现模式 | 状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
"""
        return f"""# 模型论文框架

> 本文件只保留当前有效项目事实。
- 框架版本：v0.8-project-memory
- 框架模式: compact
- 当前状态: current

## 当前有效口径

- 核心答案是否属于高精度评分项：no

### Terminology Registry

### Numeric Profile
{preflight}
### 核心公式 Trace

| Formula ID | 对应小问 | Role | Source | Depends on | Derivation | Destination | 代码/证据锚点 | 状态 |
|---|---|---|---|---|---|---|---|---|
| F1 | Q1 | {formula_role} | prompt |  | direct derivation | solver |  | {formula_status} |
{algorithm_trace}
## 各问模型与结果

### Q1：测试问题

- 核心模型收束：{summary}
- 算法流程呈现：{algorithm}
- 关联 Algorithm ID：

#### 当前模型口径
模型。

#### 结果摘要
pending

## 图表证据链

## 待办与缺口
"""

    @staticmethod
    def _v08_state(*, proposition_status: str = "not_assessed", propositions=None) -> dict:
        return {
            "paper_framework": {
                "version": "v0.8-project-memory",
                "mode": "compact",
                "sync_status": "current",
                "proposition_status": proposition_status,
                "propositions": list(propositions or []),
            }
        }

    @staticmethod
    def _formula_table(row: str, *, local: bool = False) -> str:
        header = ("| Formula ID | Role | Source | Depends on | Derivation | Destination | 状态 |"
                  if local else FORMULA_TRACE_HEADER)
        return "#### 核心公式 Trace\n\n" + header + "\n|" + "---|" * (7 if local else 9) + "\n" + row + "\n\n"

    @staticmethod
    def _algorithm_table(row: str) -> str:
        return (
            "### Algorithm Trace\n\n"
            "| Algorithm ID | 小问 | 角色 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | 代码锚点 | 呈现模式 | 状态 |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
            + row + "\n\n"
        )

    @classmethod
    def _three_question_framework(cls) -> str:
        sections = []
        for number in (2, 3):
            sections.append(
                f"### Q{number}：测试问题\n\n"
                "- 核心模型收束：inline\n- 算法流程呈现：not_needed\n- 关联 Algorithm ID：\n\n"
                "#### 当前模型口径\n模型。\n\n"
                + cls._formula_table(
                    f"| F{number} | final_model_relation | prompt |  | direct derivation | solver | closed |",
                    local=True,
                )
                + "#### 逐问写作能力预检\n\n"
                "| 小问 | Formula Roles | Core Model Summary | Proposition / Proof | Algorithm Presentation | 需加载的条件资源 | Full Reasoning | Preflight Status |\n"
                "|---|---|---|---|---|---|---|---|\n"
                f"| Q{number} | F{number} final | inline | not_assessed | not_needed |  | no | current |\n\n"
                "#### 结果摘要\npending\n\n"
            )
        return cls._v08_framework().replace("## 图表证据链", "".join(sections) + "## 图表证据链")

    def _validate_three_questions(self, text: str, *, scope=None, state=None) -> list[str]:
        return self.framework_validator.validate_framework_text(
            text, state=self._v08_state() if state is None else state,
            strict=True, mode="compact", question_scope=scope,
        )

    def test_active_review_template_does_not_pin_historical_skill_release(self):
        self.assertIsNone(self.review_template["review_context"]["skill_version"])
        text = read(FINAL_REVIEW_TEMPLATE)
        self.assertNotIn("skill_version: 8.3.0", text)

    def test_unhydrated_review_template_cannot_be_scored_as_final(self):
        report = self._hydrated_review_report()
        report["review_context"]["skill_version"] = None
        with self.assertRaisesRegex(ValueError, "review_context.skill_version is required"):
            self.scorer.score_submission(self.review_config, report)

    def test_review_template_hydrates_from_current_bootstrap_and_scores(self):
        report = self._hydrated_review_report()
        from pypdf import PdfWriter

        with TemporaryDirectory() as temporary:
            pdf = Path(temporary) / "current.pdf"
            writer = PdfWriter()
            writer.add_blank_page(300, 300)
            writer.write(pdf)
            digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
            report["review_context"]["compiled_pdf_sha256"] = digest
            surface = next(row for row in report["coverage"] if row["check_family"] == "rendered_page_surface")
            surface["page_review"].update(method="assistant_visual", pdf_sha256=digest, page_count=1,
                                          viewed_ranges=[[1, 1]], uncovered_ranges=[])
            result = self.scorer.score_submission(self.review_config, report, pdf_path=pdf)
        self.assertEqual(report["review_context"]["skill_version"], str(self.bootstrap["skill_version"]))
        self.assertEqual(result["review_status"], "passed")

    def test_module02_formula_trace_producer_matches_current_framework_columns(self):
        self.assertIn(FORMULA_TRACE_HEADER, self.framework)
        section = self.model_design.split("### 核心公式和命题", 1)[1].split("\n### ", 1)[0]
        for requirement in ("按模板填写", "公式角色", "前提和来源", "依赖", "推导", "后续模型、代码或验证"):
            self.assertIn(requirement, section)

    def test_module02_formula_trace_covers_reasoning_required_fields(self):
        required = set(self.reasoning["formula_reasoning_chain"]["internal_trace"]["required_fields"])
        field_map = {
            "formula_id": "Formula ID",
            "question": "对应小问",
            "role": "Role",
            "source": "Source",
            "derivation": "Derivation",
            "destination": "Destination",
            "status": "状态",
        }
        self.assertTrue(required.issubset(field_map))
        for field in required:
            self.assertIn(field_map[field], FORMULA_TRACE_HEADER)

    def test_formula_role_semantics_remain_single_sourced(self):
        taxonomy = self.reasoning["formula_reasoning_chain"]["formula_role_taxonomy"]
        self.assertEqual(
            [
                "final_model_relation",
                "key_bridge_relation",
                "supporting_derivation",
                "routine_algebra",
            ],
            taxonomy["values"],
        )
        section = self.model_design.split("### 核心公式和命题", 1)[1].split("\n### ", 1)[0]
        self.assertIn("core/writing_reasoning_contract.yaml#formula_reasoning_chain", section)
        self.assertIn("常规代数", section)
        self.assertNotIn("final_model_relation =", section)
        self.assertNotIn("key_bridge_relation =", section)

    def test_proposition_preflight_has_question_scoped_derivation_sources(self):
        proposition = self.runtime["per_question_writing_capability_preflight"]["activation"]["proposition_proof"]
        self.assertEqual("derived_current_question_proposition_state", proposition["state_source"])
        derivation = proposition["state_derivation"]
        self.assertIn("paper_framework.proposition_status", derivation["global_plan_source"])
        self.assertIn("related_question=current_question", derivation["item_source"])
        self.assertIn("逐问写作能力预检", derivation["framework_projection_source"])
        self.assertEqual("current_question_proposition_plan", derivation["output"])

    def test_proposition_state_derivation_preserves_missing_stale_and_question_scope(self):
        proposition = self.runtime["per_question_writing_capability_preflight"]["activation"]["proposition_proof"]
        derivation = proposition["state_derivation"]
        rules = "\n".join(derivation["rules"])
        self.assertIn("派生为 missing", rules)
        self.assertIn("related_question", rules)
        self.assertIn("其他小问", rules)
        self.assertIn("存在 stale 命题项", rules)
        self.assertIn("存在 current 命题项", rules)
        self.assertIn("仅有 candidate", rules)
        self.assertIn("显式 removed", rules)
        self.assertIn("review_required", rules)
        self.assertIn("不能覆盖 stale/missing/review_required", rules)
        self.assertEqual("needs_adjudication", proposition["rules"]["missing"]["status"])
        self.assertEqual("review_required", proposition["rules"]["stale"]["status"])

    def test_proposition_state_vocabularies_are_explicitly_separated(self):
        derivation = self.runtime["per_question_writing_capability_preflight"]["activation"]["proposition_proof"]["state_derivation"]
        self.assertEqual(
            ["candidate", "current", "stale", "removed"],
            derivation["item_status_values"],
        )
        self.assertEqual(
            ["not_assessed", "planned", "current", "stale"],
            derivation["global_plan_status_values"],
        )
        self.assertIn("planned", derivation["projection_status_values"])
        self.assertIn("removed", derivation["projection_status_values"])
        self.assertIn("missing", derivation["projection_status_values"])

    def test_v08_strict_framework_accepts_closed_preflight(self):
        issues = self.framework_validator.validate_framework_text(
            self._v08_framework(), state=self._v08_state(), strict=True, mode="compact"
        )
        self.assertEqual([], issues)

    def test_all_real_local_formula_and_preflight_tables_share_one_view(self):
        text = self._three_question_framework()
        self.assertEqual([], self._validate_three_questions(text))
        extended = "\n".join(line + (" --- |" if line.startswith("|---") else " 附注 |")
                             if line.startswith("|") else line for line in text.splitlines())
        self.assertEqual([], self._validate_three_questions(extended))
        for old, new in (("| Source | Depends on | Derivation |", "| Derivation | Depends on | Source |"),
                         ("| Core Model Summary | Proposition / Proof |", "| Proposition / Proof | Core Model Summary |")):
            with self.subTest(header=old):
                issues = self._validate_three_questions(text.replace(old, new, 1), scope={"Q2"})
                self.assertTrue(any("header" in issue for issue in issues), issues)
        changed = text.replace("| F2 | final_model_relation |", "| F2 | key_bridge_relation |")
        issues = self._validate_three_questions(changed, scope={"Q2"})
        self.assertTrue(any("Q2 Formula Roles do not match" in issue for issue in issues), issues)

    def test_only_matching_global_nine_and_local_seven_field_projections_coalesce(self):
        text = self._three_question_framework()
        local = "| F1 | final_model_relation | prompt |  | direct derivation | solver | closed |"
        matching = text.replace("#### 当前模型口径\n模型。", "#### 当前模型口径\n模型。\n\n" + self._formula_table(local, local=True), 1)
        self.assertEqual([], self._validate_three_questions(matching))
        for old, new in (("final_model_relation", "key_bridge_relation"),
                         ("direct derivation", "another derivation"), ("closed", "stale")):
            with self.subTest(field=old):
                conflicting = text.replace("#### 当前模型口径\n模型。", "#### 当前模型口径\n模型。\n\n" + self._formula_table(local.replace(old, new), local=True), 1)
                issues = self._validate_three_questions(conflicting, scope={"Q2"})
                self.assertTrue(any("F1" in issue or "duplicate Formula" in issue for issue in issues), issues)
        wrong_owner = text.replace("### Q3：测试问题\n", "### Q3：测试问题\n\n" + self._formula_table(local, local=True))
        self.assertTrue(self._validate_three_questions(wrong_owner, scope={"Q2"}))

    def test_duplicate_rows_and_second_table_conflicts_are_global(self):
        text = self._three_question_framework()
        row = "| F1 | Q1 | final_model_relation | prompt |  | direct derivation | solver |  | closed |"
        algorithm = "| A3 | Q3 | solver | x | update x | loop | F3 | converged | y | solve_q3() | stepwise | current |"
        candidates = {
            "same formula table": text.replace(row, row + "\n" + row),
            "second formula table": text.replace("## 图表证据链", "## 图表证据链\n\n" + self._formula_table(row)),
            "same algorithm table": text.replace("## 各问模型与结果", self._algorithm_table(algorithm + "\n" + algorithm) + "## 各问模型与结果"),
            "second algorithm conflict": text.replace("## 各问模型与结果", self._algorithm_table(algorithm) + self._algorithm_table(algorithm.replace("update x", "change y")) + "## 各问模型与结果"),
        }
        for case, candidate in candidates.items():
            with self.subTest(case=case):
                issues = self._validate_three_questions(candidate, scope={"Q2"})
                self.assertTrue(any("duplicate" in issue or "conflict" in issue for issue in issues), issues)

    def test_invalid_ids_questions_and_explicit_missing_bindings_remain_global(self):
        text = self._three_question_framework()
        bad_algorithm = "| Ax | Q3 | solver | x | update | loop | F3 | stop | y | solve_q3() | stepwise | current |"
        empty_algorithm = "| A1 |  |  |  |  |  |  |  |  |  |  |  |"
        template_formula = "| F1 |  | final_model_relation / key_bridge_relation / supporting_derivation |  |  |  |  |  | closed / gap / stale |"
        for table in (self._algorithm_table(empty_algorithm), self._formula_table(template_formula)):
            candidate = text.replace("## 图表证据链", "## 图表证据链\n\n" + table)
            self.assertEqual([], self._validate_three_questions(candidate))
        cases = (
            (text.replace("| F3 | final_model_relation |", "| Fx | final_model_relation |"), "Fx"),
            (text.replace("| F1 | Q1 |", "| F1 | Q99 |"), "Q99"),
            (text.replace("## 各问模型与结果", self._algorithm_table(bad_algorithm) + "## 各问模型与结果"), "Ax"),
            (text.replace("## 各问模型与结果", self._algorithm_table(empty_algorithm.replace("A1", "Ax")) + "## 各问模型与结果"), "Ax"),
            (text.replace("## 图表证据链", "## 图表证据链\n\n" + self._formula_table(
                template_formula.replace("F1", "Fx"))), "Fx"),
            (text.replace("### Q3：测试问题\n", "### Q3：测试问题\n- 关联 Algorithm ID：A99\n"), "A99"),
            (text.replace("| Q3 | F3 final |", "| Q3 | F99 final |"), "F99"),
            (text.replace("| F3 | final_model_relation |", "| F3 | unregistered_role |"), "F3"),
            (text.replace("| F3 | final_model_relation | prompt |  | direct derivation | solver | closed |",
                          "| F3 | final_model_relation | prompt |"), "F3"),
        )
        for candidate, identifier in cases:
            with self.subTest(identifier=identifier):
                issues = self._validate_three_questions(candidate, scope={"Q2"})
                self.assertTrue(any(identifier in issue for issue in issues), issues)

    def test_unrelated_formula_readiness_is_scoped_in_global_and_local_tables(self):
        base = self._three_question_framework()
        local_row = "| F3 | final_model_relation | prompt |  | direct derivation | solver | closed |"
        global_row = "| F3 | Q3 | final_model_relation | prompt |  | direct derivation | solver |  | closed |"
        for placement in ("local", "global"):
            text, row = base, local_row
            if placement == "global":
                text = text.replace(self._formula_table(local_row, local=True), "")
                text = text.replace("## 各问模型与结果", self._formula_table(global_row) + "## 各问模型与结果")
                row = global_row
            for old, new in (("prompt", ""), ("direct derivation", ""),
                             ("closed", "gap"), ("closed", "stale"),
                             ("direct derivation", "__Q3_DERIVATION__")):
                with self.subTest(placement=placement, field=old, value=new):
                    candidate = text.replace(row, row.replace(old, new))
                    self.assertEqual([], self._validate_three_questions(candidate, scope={"Q2"}))
                    self.assertTrue(self._validate_three_questions(candidate))
        local_nine = self._formula_table(global_row.replace("| F3 | Q3 |", "| F3 |  |"))
        candidate = base.replace(self._formula_table(local_row, local=True), local_nine)
        self.assertEqual([], self._validate_three_questions(candidate, scope={"Q2"}))
        for scope in (None, {"Q3"}):
            issues = self._validate_three_questions(candidate, scope=scope)
            self.assertTrue(any("F3" in issue and "missing required fields" in issue and "question" in issue for issue in issues), issues)

    def test_algorithm_readiness_and_strict_preflight_gaps_follow_current_question(self):
        base = self._three_question_framework()
        q3_prefix, q3 = base.split("### Q3：测试问题", 1)
        q3 = q3.replace("算法流程呈现：not_needed", "算法流程呈现：stepwise")
        q3 = q3.replace("关联 Algorithm ID：\n", "关联 Algorithm ID：A3\n")
        q3 = q3.replace("| not_assessed | not_needed |", "| not_assessed | stepwise |")
        row = "| A3 | Q3 | solver | x | update | loop | F3 | stop | y | solve_q3() | stepwise | current |"
        local = self._algorithm_table(row.replace("| A3 | Q3 |", "| A3 |  |")).replace("### Algorithm Trace", "#### Algorithm Trace", 1)
        missing_owner_field = (q3_prefix + "### Q3：测试问题" + q3).replace(
            "### Q3：测试问题\n", "### Q3：测试问题\n\n" + local)
        self.assertEqual([], self._validate_three_questions(missing_owner_field, scope={"Q2"}))
        for scope in (None, {"Q3"}):
            issues = self._validate_three_questions(missing_owner_field, scope=scope)
            self.assertTrue(any("A3" in issue and "missing required fields" in issue and "question" in issue for issue in issues), issues)
        for broken in (row.replace("| solver | x |", "|  |  |"), row.replace("| current |", "| stale |")):
            with self.subTest(row=broken):
                text = (q3_prefix + "### Q3：测试问题" + q3).replace("## 各问模型与结果", self._algorithm_table(broken) + "## 各问模型与结果")
                self.assertEqual([], self._validate_three_questions(text, scope={"Q2"}))
                self.assertTrue(any("A3" in issue for issue in self._validate_three_questions(text)))
        for text in (
            base.replace("| Q3 | F3 final | inline | not_assessed | not_needed |  | no | current |", ""),
            base.replace("### Q3：测试问题\n", "### Q3：测试问题\n\n__Q3_PENDING__\n"),
        ):
            self.assertEqual([], self._validate_three_questions(text, scope={"Q2"}))
            self.assertTrue(self._validate_three_questions(text))

    def test_shared_formula_readiness_is_checked_for_each_declared_consumer(self):
        text = self._three_question_framework().replace("| F1 | Q1 |", "| F1 | Q1/Q2 |")
        text = text.replace("| Q2 | F2 final |", "| Q2 | F1 final; F2 final |")
        self.assertEqual([], self._validate_three_questions(text, scope={"Q2"}))
        text = text.replace("| F1 | Q1/Q2 | final_model_relation | prompt |  | direct derivation | solver |  | closed |",
                            "| F1 | Q1/Q2 | final_model_relation | prompt |  | direct derivation | solver |  | gap |")
        issues = self._validate_three_questions(text, scope={"Q2"})
        self.assertTrue(any("gap/stale" in issue for issue in issues), issues)

    def test_public_tail_after_last_question_keeps_global_tables_and_placeholders(self):
        text = self._three_question_framework()
        row = "| F4 | Q2 | key_bridge_relation | prompt |  | derivation | solver |  | closed |"
        text = text.replace("## 图表证据链", "## 图表证据链\n\n" + self._formula_table(row))
        text = text.replace("| Q2 | F2 final |", "| Q2 | F2 final; F4 bridge |")
        self.assertEqual([], self._validate_three_questions(text, scope={"Q2"}))
        for heading in ("## 当前有效口径", "## 图表证据链"):
            with self.subTest(heading=heading):
                issues = self._validate_three_questions(text.replace(heading, heading + "\n\n__PUBLIC_PENDING__"), scope={"Q2"})
                self.assertTrue(any("unresolved framework placeholders" in issue for issue in issues), issues)
        text = text.replace("## 待办与缺口", "## 待办与缺口\n\n`__CODE_EXAMPLE__` prefix__EMBEDDED__")
        self.assertEqual([], self._validate_three_questions(text, scope={"Q2"}))

    def test_fenced_trace_examples_and_unheaded_unrelated_pipe_rows_are_not_facts(self):
        text = self._three_question_framework()
        fake = "| Fx | Q99 | invalid | prompt |  | derivation | solver |  | invalid |"
        for fence in ("```", "~~~"):
            with self.subTest(fence=fence):
                example = fence + "markdown\n### Q99：示例\n" + self._formula_table(fake) + fence + "\n\n"
                candidate = text.replace("## 图表证据链", "## 图表证据链\n\n" + example + "#### 普通备忘\n\n" + fake + "\n")
                self.assertEqual([], self._validate_three_questions(candidate))

    def test_legacy_exact_formula_and_preflight_headings_accept_headerless_rows(self):
        text = self._v08_framework()
        text = "\n".join(line for line in text.splitlines()
                         if not line.startswith(("| Formula ID |", "| 小问 |", "|---")))
        self.assertEqual([], self._validate_three_questions(text))

    def test_proposition_completion_follows_owner_or_explicit_consumer(self):
        text = self._three_question_framework()
        plan = (
            "### 命题与证明规划\n\n- 当前计划命题数：1\n\n"
            "| 命题ID | 对应小问 | 名称与类型 | 前提/定义域 | 核心结论 | 证明等级 | 下游模型/计算作用 | 失效边界 | 状态 |\n"
            "|---|---|---|---|---|---|---|---|---|\n"
            "| P1 | Q3 |  | domain | conclusion | A | solver | boundary | current |\n\n"
        )
        text = text.replace("## 各问模型与结果", plan + "## 各问模型与结果")
        text = text.replace("| Q3 | F3 final | inline | not_assessed |", "| Q3 | F3 final | inline | current |")
        state = self._v08_state(proposition_status="current", propositions=[{"id": "P1", "related_question": "Q3", "status": "current"}])
        state["paper_framework"]["proposition_count"] = 1
        state["subproblems"] = {"Q2": {"status": "designed", "framework_section": "### Q2：测试问题", "proposition_refs": []}}
        self.assertEqual([], self._validate_three_questions(text, scope={"Q2"}, state=state))
        self.assertTrue(any("P1 current proposition has empty" in issue for issue in self._validate_three_questions(text, state=state)))
        state["subproblems"]["Q2"]["proposition_refs"] = ["P1"]
        issues = self._validate_three_questions(text, scope={"Q2"}, state=state)
        self.assertTrue(any("P1 current proposition has empty" in issue for issue in issues), issues)
        placeholder = text.replace("| P1 | Q3 |  | domain |", "| P1 | Q3 | __Q3_LEMMA__ | domain |")
        state["subproblems"]["Q2"]["proposition_refs"] = []
        self.assertEqual([], self._validate_three_questions(placeholder, scope={"Q2"}, state=state))
        state["subproblems"]["Q2"]["proposition_refs"] = ["P1"]
        issues = self._validate_three_questions(placeholder, scope={"Q2"}, state=state)
        self.assertTrue(any("unresolved framework placeholders" in issue and "__Q3_LEMMA__" in issue for issue in issues), issues)
        state["subproblems"]["Q2"]["proposition_refs"] = []
        state["subproblems"]["Q3"] = {
            "status": "designed", "framework_section": "### Q3：测试问题", "proposition_refs": ["P99"],
        }
        issues = self._validate_three_questions(text, scope={"Q2"}, state=state)
        self.assertTrue(any("Q3.proposition_refs" in issue and "P99" in issue for issue in issues), issues)

    def test_proposition_id_count_and_body_limit_remain_global_under_question_scope(self):
        base = self._three_question_framework()
        row = "| P1 | Q3 | lemma | domain | conclusion | A | solver | boundary | candidate |"
        for count, rows, expected in (
            (1, row.replace("P1", "P0"), "proposition IDs"),
            (2, row, "does not match proposition table rows"),
            (1, row + "\n" + row, "duplicate proposition IDs"),
            (5, "\n".join(row.replace("P1", f"P{number}") for number in range(1, 6)), "exceeds full-paper body limit"),
        ):
            with self.subTest(expected=expected):
                plan = f"### 命题与证明规划\n\n- 当前计划命题数：{count}\n\n{rows}\n\n"
                text = base.replace("## 各问模型与结果", plan + "## 各问模型与结果")
                issues = self._validate_three_questions(text, scope={"Q2"})
                self.assertTrue(any(expected in issue for issue in issues), issues)

    def test_v08_strict_framework_requires_preflight_row(self):
        issues = self.framework_validator.validate_framework_text(
            self._v08_framework(include_preflight=False), state=self._v08_state(), strict=True, mode="compact"
        )
        self.assertTrue(any("逐问写作能力预检" in issue for issue in issues))

    def test_preflight_formula_roles_must_match_formula_trace(self):
        issues = self.framework_validator.validate_framework_text(
            self._v08_framework(formula_roles="F1 bridge"), state=self._v08_state(), strict=True, mode="compact"
        )
        self.assertTrue(any("Formula Roles do not match current Formula Trace" in issue for issue in issues))

    def test_preflight_proposition_state_is_derived_per_question(self):
        state = self._v08_state(
            proposition_status="current",
            propositions=[{
                "id": "P1", "related_question": "Q1", "status": "candidate",
            }],
        )
        issues = self.framework_validator.validate_framework_text(
            self._v08_framework(proposition="not_assessed"), state=state, strict=True, mode="compact"
        )
        self.assertTrue(any("question-scoped project state (candidate)" in issue for issue in issues))

    def test_preflight_stale_proposition_cannot_be_current(self):
        state = self._v08_state(
            proposition_status="stale",
            propositions=[{
                "id": "P1", "related_question": "Q1", "status": "stale",
            }],
        )
        issues = self.framework_validator.validate_framework_text(
            self._v08_framework(proposition="stale", preflight_status="current"),
            state=state,
            strict=True,
            mode="compact",
        )
        self.assertTrue(any("stale Proposition / Proof cannot use preflight status current" in issue for issue in issues))

    def test_preflight_stepwise_requires_current_matching_algorithm_trace(self):
        issues = self.framework_validator.validate_framework_text(
            self._v08_framework(algorithm="stepwise"), state=self._v08_state(), strict=True, mode="compact"
        )
        self.assertTrue(any("no current matching Algorithm Trace exists" in issue for issue in issues))

    def test_legacy_framework_without_v08_marker_keeps_read_compatibility(self):
        text = """# 模型论文框架
只保留当前有效版本
## 当前有效口径
## 各问模型与结果
## 图表证据链
## 待办与缺口
"""
        self.assertEqual([], self.framework_validator.validate_framework_text(text, mode="compact"))


if __name__ == "__main__":
    unittest.main()
