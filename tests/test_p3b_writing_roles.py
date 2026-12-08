from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

from module06_sources import (
    CANONICAL_PATHS, CONTENT, ENTRY, FINAL, review_text,
)

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = str(ROOT / "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import reading_plan as READING
import read_stage
from read_stage import select_sources
from shared_template_expectations import (
    FIGURE, MECHANISM_HEADING, MECHANISM_QA, MECHANISM_REVIEW,
    MECHANISM_REVIEW_BRANCH, PUBLICATION_HEADING, REVIEW_FIGURE_HEADINGS,
)


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def load_yaml(relative: str):
    return yaml.safe_load(read(relative))


def load_runtime_module():
    path = ROOT / "scripts" / "resolve_runtime.py"
    spec = importlib.util.spec_from_file_location("resolve_runtime_p3b", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load resolve_runtime.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["resolve_runtime_p3b"] = module
    spec.loader.exec_module(module)
    return module


class P3BWritingRoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime_contract = load_yaml("core/writing_runtime_contract.yaml")
        cls.cleanup = read("modules/05_writing/ai_cleanup.md")
        cls.review_entry = read(ENTRY)
        cls.review = review_text(ROOT)
        cls.protocol = read("modules/05_writing/paper_writing_protocol.md")
        cls.fixture = load_yaml("tests/fixtures/p3b_writing_role_source_map.yaml")
        cls.resolver = load_runtime_module()

    def review_read_bytes(self, rows):
        """Measure the actual selected range union, including compatibility reads."""
        selected = {}
        contents = {}
        for row in rows:
            if row.get("origin") != "skill" or row["path"] not in CANONICAL_PATHS:
                continue
            path = row["path"]
            if path not in contents:
                raw = (ROOT / path).read_bytes()
                contents[path] = raw, raw.decode("utf-8").splitlines(keepends=True)
            raw, lines = contents[path]
            self.assertEqual(row["sha256"], hashlib.sha256(raw).hexdigest())
            indices = selected.setdefault(path, set())
            row_indices = set()
            for start, end in row["ranges"]:
                self.assertGreaterEqual(start, 1)
                self.assertLessEqual(start, end)
                self.assertLessEqual(end, len(lines))
                indices.update(range(start - 1, end))
                row_indices.update(range(start - 1, end))
            self.assertEqual(row["planned_bytes"], len("".join(lines[i] for i in sorted(row_indices)).encode("utf-8")))
        return sum(
            len("".join(contents[path][1][i] for i in sorted(indices)).encode("utf-8"))
            for path, indices in selected.items()
        )

    def test_review_stage_budgets_measure_real_source_unions_and_full_compatibility(self):
        plan = self.resolver.resolve_runtime("latex", competition="CUMCM")
        draft, _ = select_sources(plan, ROOT, "writing_stage", stage_id="draft_semantic_review")
        final, _ = select_sources(plan, ROOT, "writing_stage", stage_id="final_review_and_delivery")
        review_paths = lambda rows: {row["path"] for row in rows if row["path"] in CANONICAL_PATHS}
        self.assertEqual(review_paths(draft), {ENTRY, CONTENT})
        self.assertEqual(review_paths(final), set(CANONICAL_PATHS))
        self.assertNotIn(FINAL, review_paths(draft))

        # Old no-scope whole-file requests must expand to all canonical review
        # sources. They cannot report the small stub entry as the full cost.
        legacy = READING.describe_resources(READING.SourceReader(ROOT), {"path": ENTRY})
        self.assertEqual(review_paths(legacy), set(CANONICAL_PATHS))
        draft_bytes = self.review_read_bytes(draft)
        final_bytes = self.review_read_bytes(final)
        legacy_bytes = self.review_read_bytes(legacy)
        self.assertGreater(draft_bytes, 0)
        self.assertLess(draft_bytes, final_bytes)
        self.assertLess(final_bytes, legacy_bytes)
        self.assertGreater(legacy_bytes, len(self.review_entry.encode("utf-8")))
        # Adding duplicate rows changes neither the actual selected set nor its
        # byte measure. No planned/token-savings claim comes from file sizes.
        self.assertEqual(self.review_read_bytes(final + final), final_bytes)

    def selected_source_text(self, rows, relative):
        matching = [row for row in rows if row.get("origin") == "skill" and row["path"] == relative]
        self.assertTrue(matching, relative)
        raw = (ROOT / relative).read_bytes()
        lines = raw.decode("utf-8").splitlines(keepends=True)
        selected = set()
        for row in matching:
            self.assertEqual(row["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(row["resolution"], "exact")
            row_indices = set()
            for start, end in row["ranges"]:
                self.assertGreaterEqual(start, 1)
                self.assertLessEqual(start, end)
                self.assertLessEqual(end, len(lines))
                selected.update(range(start - 1, end))
                row_indices.update(range(start - 1, end))
            self.assertEqual(row["planned_bytes"], len("".join(lines[i] for i in sorted(row_indices)).encode("utf-8")))
        return "".join(lines[index] for index in sorted(selected))

    def consume_stage_source(self, plan, stage_id, path, condition=None):
        commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        raw = (ROOT / path).read_bytes()
        self.assertEqual(raw, subprocess.check_output(["git", "-C", str(ROOT), "show", f"{commit}:{path}"]))
        rows, _ = select_sources(plan, ROOT, "writing_stage", stage_id=stage_id, condition=condition)
        matching = [row for row in rows if row["path"] == path]
        self.assertEqual(len(matching), 1)
        row = matching[0]
        self.assertEqual(row["resolution"], "exact")
        self.assertIsNone(row["fallback_reason"])
        first = read_stage.extract(plan, ROOT, commit, "writing_stage", path,
                                   stage_id=stage_id, condition=condition, chunk_lines=2048)
        parts = [first] + [
            read_stage.extract(plan, ROOT, commit, "writing_stage", path, stage_id=stage_id,
                               condition=condition, chunk_lines=2048, chunk_index=index)
            for index in range(1, first["chunk_count"])
        ]
        for part in parts:
            self.assertEqual(part["source_identity"], {
                "path": path, "selected_commit": commit, "sha256": hashlib.sha256(raw).hexdigest(), "blob_id": None,
            })
            self.assertEqual(part["resolution"], "exact")
            self.assertIsNone(part["fallback_reason"])
            self.assertEqual(part["gate_status"], "not_executed_by_reader")
            self.assertEqual(part["required_ranges"], row["ranges"])
        coverage = READING.validate_chunk_coverage(
            row["ranges"], [part["returned_chunk"] for part in parts], expected_source=raw,
        )
        self.assertTrue(coverage["complete"], coverage)
        self.assertEqual(coverage["byte_verification"], "verified")
        text = "".join(part["returned_chunk"]["text"] for part in parts)
        self.assertEqual(len(text.encode("utf-8")), row["planned_bytes"])
        return text

    def test_review_stages_consume_delegated_authorities_and_final_pdf_rules(self):
        plan = self.resolver.resolve_runtime("latex", competition="CUMCM")
        draft, _ = select_sources(plan, ROOT, "writing_stage", stage_id="draft_semantic_review")
        final, _ = select_sources(plan, ROOT, "writing_stage", stage_id="final_review_and_delivery")
        draft_paths = {row["path"] for row in draft}
        final_paths = {row["path"] for row in final}
        protocol = "modules/05_writing/paper_writing_protocol.md"
        figure = "modules/04_figure_evidence.md"
        manifest = "templates/latex/cumcm/hsk/template_manifest.yaml"
        pdf_rules = "modules/05_latex_compile_quality.md"
        common = {protocol, figure, manifest, "core/output_contract.yaml", "core/workbook_schema.yaml"}
        self.assertTrue(common.issubset(draft_paths))
        self.assertTrue(common.issubset(final_paths))
        self.assertNotIn(pdf_rules, draft_paths)
        self.assertIn(pdf_rules, final_paths)
        source_lines = (ROOT / protocol).read_bytes().decode("utf-8").splitlines(keepends=True)
        titles = [line.rstrip("\r\n") for line in source_lines]
        figure_section = "".join(source_lines[titles.index("## 让图表参与论证"):titles.index("## 统一术语并规范引用和行文")])
        preface = "".join(source_lines[:next(i for i, line in enumerate(source_lines) if line.startswith("## "))])
        figure_lines = (ROOT / FIGURE).read_bytes().decode("utf-8").splitlines(keepends=True)
        figure_titles = [line.rstrip("\r\n") for line in figure_lines]
        boundaries = [i for i, line in enumerate(figure_lines) if line.startswith("## ")]
        figure_preface = "".join(figure_lines[:boundaries[0]])

        def section(heading):
            self.assertEqual(figure_titles.count(heading), 1)
            start = figure_titles.index(heading)
            end = next((i for i in boundaries if i > start), len(figure_lines))
            return "".join(figure_lines[start:end])

        publication, mechanism = section(PUBLICATION_HEADING), section(MECHANISM_HEADING)
        measurements = []
        for stage, rows in (("draft_semantic_review", draft), ("final_review_and_delivery", final)):
            with self.subTest(stage=stage):
                protocol_text = self.selected_source_text(rows, protocol)
                self.assertIn(preface, protocol_text)
                self.assertIn(figure_section, protocol_text)
                # Both stages inspect the assembled LaTeX paper. Separate ordinary prose and the
                # cross-file rules are checked against complete, physically adjacent source sections.
                for start, stop in (("### 核对装配后的章节交接", "## 解释模型如何建立"),
                                    ("### 从条件推出关键公式", "### 说明化简和核心模型"),
                                    ("### 说明化简和核心模型", "### 用变量表达优化目标与约束")):
                    self.assertIn("".join(source_lines[titles.index(start):titles.index(stop)]), protocol_text)
                figure_row = next(row for row in rows if row["path"] == FIGURE)
                self.assertEqual(figure_row["selectors"], {"headings": REVIEW_FIGURE_HEADINGS})
                figure_text = self.consume_stage_source(plan, stage, figure)
                expected = figure_preface + "".join(section(heading) for heading in figure_titles
                                                   if heading in REVIEW_FIGURE_HEADINGS)
                self.assertEqual(figure_text, expected)
                self.assertIn("每一条核心结论能否在图或表中找到证据", figure_text)
                self.assertIn("只在确有证据缺口且能取得真实来源时补图", figure_text)
                self.assertIn(publication, figure_text)
                self.assertNotIn(mechanism, figure_text)
                self.assertNotIn(MECHANISM_QA, {row["path"] for row in rows})
                current = next(row for row in self.runtime_contract["template_first_progressive_authoring"]["stages"]
                               if row["id"] == stage)
                self.assertEqual(current["conditional_reads_before_relevant_passage"][MECHANISM_REVIEW],
                                 MECHANISM_REVIEW_BRANCH)
                conditional_rows, symbolic = select_sources(
                    plan, ROOT, "writing_stage", stage_id=stage, condition=MECHANISM_REVIEW,
                )
                self.assertTrue(any(row["status"] == "requires_current_project_fact_adjudication" for row in symbolic))
                selected_figure = next(row for row in conditional_rows if row["path"] == FIGURE)
                self.assertEqual(selected_figure["selectors"],
                                 {"headings": REVIEW_FIGURE_HEADINGS + [MECHANISM_HEADING]})
                mechanism_text = self.consume_stage_source(plan, stage, FIGURE, MECHANISM_REVIEW)
                all_headings = [*REVIEW_FIGURE_HEADINGS, MECHANISM_HEADING]
                self.assertEqual(mechanism_text, figure_preface + "".join(
                    section(heading) for heading in figure_titles if heading in all_headings))
                self.assertIn(publication, mechanism_text)
                self.assertIn(mechanism, mechanism_text)
                qa = self.consume_stage_source(plan, stage, MECHANISM_QA, MECHANISM_REVIEW)
                self.assertEqual(qa.encode("utf-8"), (ROOT / MECHANISM_QA).read_bytes())
                measurements.append({
                    "stage": stage, "condition": MECHANISM_REVIEW,
                    "actual_base_figure_bytes": len(figure_text.encode("utf-8")),
                    "actual_condition_figure_bytes": len(mechanism_text.encode("utf-8")),
                    "actual_condition_qa_bytes": len(qa.encode("utf-8")),
                    "figure_source_sha256": figure_row["sha256"],
                    "qa_source_sha256": hashlib.sha256((ROOT / MECHANISM_QA).read_bytes()).hexdigest(),
                    "complete": True, "whole_file_fallback": False,
                })
                self.assertIn("paper_skeleton:", self.selected_source_text(rows, manifest))
        pdf_text = self.selected_source_text(final, pdf_rules)
        self.assertIn("按实际页序检查当前 PDF 的全部页面", pdf_text)
        self.assertIn("rendered_page_surface", pdf_text)
        final_stage = next(row for row in self.runtime_contract["template_first_progressive_authoring"]["stages"]
                           if row["id"] == "final_review_and_delivery")
        self.assertIn("assembled_seam_sweep", final_stage.get("run_now", []))
        self.assertIn("config/competition_profiles.yaml", final_paths)
        self.assertIn("packs/competition/cumcm.md", final_paths)
        self.assertIn("core/compile_profiles.yaml", final_paths)
        print(json.dumps({"writing_figure_consumption": measurements,
                          "source_commit": subprocess.check_output(
                              ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()},
                         ensure_ascii=False, separators=(",", ":")))

    def test_source_map_markers_remain_reachable(self):
        texts = {"cleanup": self.cleanup, "review": self.review, "protocol": self.protocol}
        for group, markers in self.fixture["protected_markers"].items():
            for marker in markers:
                with self.subTest(group=group, marker=marker):
                    self.assertIn(marker, texts[group])

    def test_fw05_planned_proposition_and_pseudocode_auto_activate_without_prompt_keyword(self):
        activation = self.runtime_contract["per_question_writing_capability_preflight"]["activation"]
        proposition = activation["proposition_proof"]["rules"]["planned"]["activate"]
        algorithm = activation["algorithm_presentation"]["rules"]["pseudocode"]["activate"]
        self.assertIn("core/writing_reasoning_contract.yaml", proposition)
        self.assertIn("packs/artifact/proposition_proof.md", proposition)
        self.assertIn("packs/artifact/algorithm_flow.md", algorithm)
        self.assertIn("modules/05_writing/latex.md#5-图表命题和算法环境", algorithm)

        reasoning = "core/writing_reasoning_contract.yaml"
        plan = self.resolver.resolve_runtime("latex", competition="CUMCM", question="Q1")
        body = self.consume_stage_source(
            plan, "question_model_solution_result_validation", reasoning, condition="stepwise_or_pseudocode",
        )
        self.assertEqual(body.encode("utf-8"), (ROOT / reasoning).read_bytes())

    def test_fw06_missing_state_requires_adjudication(self):
        activation = self.runtime_contract["per_question_writing_capability_preflight"]["activation"]
        for family in ("core_model_summary", "proposition_proof", "algorithm_presentation"):
            with self.subTest(family=family):
                self.assertEqual("needs_adjudication", activation[family]["rules"]["missing"]["status"])
                self.assertIn("silently", activation[family]["rules"]["missing"]["prohibition"])

    def test_fw07_cleanup_cannot_delete_required_bridge_or_expand_local_scope(self):
        self.assertIn("以下内容均逐字保留，包括显示格式与既定位置", self.cleanup)
        self.assertIn("四类公式 `final_model_relation`、`key_bridge_relation`、`supporting_derivation`、`routine_algebra` 同样保留", self.cleanup)
        self.assertIn("局部修改默认只读当前目标 fragment 与直接依赖", self.cleanup)
        self.assertIn("只写一问时，读取该问及其真实上游", self.protocol)

    def test_fw08_mcm_and_docx_consume_their_actual_carriers(self):
        mcm = self.resolver.resolve_runtime("latex", competition="MCM")
        docx = self.resolver.resolve_runtime("docx", competition="CUMCM")
        manifest = "templates/latex/cumcm/hsk/template_manifest.yaml"
        full = "core/writing_reasoning_contract.yaml"
        self.assertIn(manifest, mcm["load_order"])
        self.assertIn(full, mcm["load_order"])
        self.assertEqual(mcm["writing_runtime"]["full_reasoning_authority_fallback"], full)
        self.assertNotIn(manifest, docx["load_order"])
        self.assertIn(full, docx["load_order"])

    def test_fw09_final_review_may_batch_but_must_cover_every_active_scope(self):
        self.assertIn("可按 physical file / question / check family 分批读取", self.review)
        self.assertIn("coverage ledger", self.review)
        self.assertIn("不得抽样几个章节就宣称全文通过", self.review)
        stages = [s["id"] for s in self.runtime_contract["template_first_progressive_authoring"]["stages"]]
        self.assertLess(stages.index("draft_semantic_review"), stages.index("ai_cleanup"))
        self.assertLess(stages.index("ai_cleanup"), stages.index("final_review_and_delivery"))

    def test_local_scope_expands_only_for_real_dependencies_or_full_review(self):
        self.assertIn("只写一问时，读取该问及其真实上游", self.protocol)
        self.assertIn("局部修改默认只读当前目标 fragment 与直接依赖", self.cleanup)
        self.assertIn("只有跨问依赖、Title/Abstract、assembled seam、真实 Terminology/Numeric/Claim 冲突或 final review 需要时才扩大范围", self.cleanup)

    def test_cleanup_and_review_are_consumers_not_second_math_authorities(self):
        for text in (self.cleanup, self.review):
            self.assertIn("core/writing_reasoning_contract.yaml", text)
            self.assertIn("paper_writing_protocol.md", text)
            self.assertNotIn("formula_role_taxonomy:", text)
            self.assertNotIn("claim_strength_calibration:", text)


if __name__ == "__main__":
    unittest.main()
