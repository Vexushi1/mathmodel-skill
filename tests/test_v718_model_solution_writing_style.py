import sys
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from read_stage import source_chunks
from reading_plan import SourceReader


class TestV718ModelSolutionWritingStyle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        cls.cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")
        cls.module02 = (ROOT / "modules/02_model_design.md").read_text(encoding="utf-8")
        cls.taxonomy = (ROOT / "core/task_taxonomy.yaml").read_text(encoding="utf-8")
        cls.numerical = (ROOT / "core/numerical_verification_contract.yaml").read_text(encoding="utf-8")
        cls.approval = (ROOT / "core/model_approval_contract.yaml").read_text(encoding="utf-8")
        cls.workbook = (ROOT / "core/workbook_schema.yaml").read_text(encoding="utf-8")
        cls.project_state = (ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8")
        cls.router = (ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8")

    def read_author_section(self, path, *headings):
        row = SourceReader(ROOT).describe({"path": path, "headings": list(headings)})
        self.assertEqual(row["resolution"], "exact", (path, headings))
        return "".join(chunk["text"] for chunk in source_chunks(ROOT, row, None, 17))

    def test_direct_answer_and_bridge_relation_remain_distinct(self):
        guide = "modules/05_writing/paper_writing_protocol.md"
        example = "modules/05_writing/references/model_construction_solution_rationale_examples.md"
        body = self.read_author_section(guide, "### 从条件推出关键公式")
        self.assertIn("关键桥接关系", body)
        self.assertIn("常规代数", body)
        self.assertNotIn("## 说明算法和求解前提", body)
        example_body = self.read_author_section(example, "## 建立能回答问题的关系")
        # One thermodynamic balance determines an unknown directly. Exposure duration
        # needs a distinct threshold indicator and the time integral on the stated window.
        self.assertIn(r"Q_{\mathrm{in}}=Q_{\mathrm{out}}+\Delta S", example_body)
        self.assertIn(r"I(t)=\mathbf 1\{T(t)>T_{\max}\}", example_body)
        self.assertIn(r"\int_0^H I(t)\,dt", example_body)

    def test_summary_reads_its_complete_rules_without_the_solver_manual(self):
        body = self.read_author_section("modules/05_writing/paper_writing_protocol.md", "## 撰写固定格式摘要")
        for requirement in ("摘要与关键词合计不超过一页", "3–4 句话", "不超过 4 行", "以“针对问题X”开头",
                            "所优化的现实量", "非优化题", "已实施检验", "修正或否决", "两位小数", "3–6 个"):
            self.assertIn(requirement, body)
        self.assertNotIn("## 说明算法和求解前提", body)

    def test_one_question_handoff_does_not_request_an_assembled_file_boundary(self):
        guide = "modules/05_writing/paper_writing_protocol.md"
        local = self.read_author_section(guide, "### 连接段落与各问")
        assembled = self.read_author_section(guide, "### 核对装配后的章节交接")
        self.assertIn("独立小问", local)
        self.assertIn("新增判据或约束", local)
        self.assertNotIn("### 核对装配后的章节交接", local)
        self.assertIn("实际装配顺序", assembled)
        self.assertNotIn("### 连接段落与各问", assembled)

    def test_cleanup_risks_are_review_or_warning_not_new_blocking_semantics(self):
        audit = self.contract["machine_audit_boundary"]
        narrative_risks = {
            "report_like_model_listing",
            "formula_without_need_or_consequence",
            "solver_first_narrative",
            "management_transition",
            "detached_result_interpretation",
            "repeated_problem_analysis_in_model_section",
            "model_construction_rationale_missing",
            "solver_precondition_missing_for_declared_dependency",
        }
        review_or_warn = set(audit["may_review"]) | set(audit["may_warn"])
        self.assertTrue(narrative_risks <= review_or_warn)
        self.assertTrue(narrative_risks.isdisjoint(set(audit["may_block"])))
        self.assertNotIn("generic_heading_density", review_or_warn | set(audit["may_block"]))
        self.assertIn("以下内容均逐字保留，包括显示格式与既定位置", self.cleanup)
        self.assertIn("已被当前结果、图表或引用支持的结果说明", self.cleanup)
        self.assertNotIn("仅编辑**不承担定义、证明、约束、数值、事实或证据功能**的句子", self.cleanup)
        self.assertIn("narrative_quality_from_connector_words_only", audit["must_not_claim"])
        self.assertIn("heading_quality_from_character_count_only", audit["must_not_claim"])

    def test_no_modeling_or_runtime_gate_schema_expansion(self):
        forbidden_tokens = (
            "model_solution_narrative_gate",
            "requires_model_solution_narrative",
            "requires_professional_heading_semantics",
            "requires_result_adjacent_interpretation",
        )
        protected = "\n".join(
            [
                self.taxonomy,
                self.numerical,
                self.approval,
                self.workbook,
                self.project_state,
                self.router,
                self.module02,
            ]
        )
        for token in forbidden_tokens:
            self.assertNotIn(token, protected)
        self.assertIn("core/model_approval_contract.yaml#human_approval", self.module02)
        self.assertIn("逐项修复后再通过语义核对", self.module02)
        self.assertNotIn("model_establishment_solution_narrative:", self.module02)


if __name__ == "__main__":
    unittest.main()
