import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_runtime_module():
    path = ROOT / "scripts" / "resolve_runtime.py"
    spec = importlib.util.spec_from_file_location("resolve_runtime_v800", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.path.insert(0, str(ROOT / "scripts"))
    spec.loader.exec_module(module)
    return module


class TestV800WritingRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_runtime_module()
        cls.bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8"))
        cls.contract = yaml.safe_load(
            (ROOT / "core/writing_runtime_contract.yaml").read_text(encoding="utf-8")
        )
        cls.protocol = (ROOT / "modules/05_writing/paper_writing_protocol.md").read_text(
            encoding="utf-8"
        )
        cls.adapter = (ROOT / "modules/05_writing/latex.md").read_text(encoding="utf-8")

    def test_contract_declares_template_first_runtime(self):
        self.assertEqual(str(self.contract["version"]), str(self.bootstrap["skill_version"]))
        self.assertEqual(
            self.contract["canonical_template"]["manifest"],
            "templates/latex/cumcm/hsk/template_manifest.yaml",
        )
        self.assertEqual(
            self.contract["writing_module"]["protocol"],
            "modules/05_writing/paper_writing_protocol.md",
        )
        self.assertIn("主工作簿", self.contract["runtime_vocabulary_firewall"]["do_not_surface_as_paper_vocabulary"])
        self.assertEqual(self.contract["document_length_profile"]["default"], "adaptive_coverage_diagnostic")
        self.assertEqual(self.contract["template_override_provenance"]["default"], "none")
        self.assertIn("official_compliance_impact", self.contract["template_override_provenance"]["required_fields"])
        framework = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        self.assertIn("Template Override（无则写 `none`）", framework)

    def test_pure_latex_runtime_does_not_preload_full_reasoning_authority(self):
        plan = self.runtime.resolve_runtime("latex", competition="CUMCM")
        self.assertIn("core/writing_runtime_contract.yaml", plan["load_order"])
        self.assertIn("templates/latex/cumcm/hsk/template_manifest.yaml", plan["load_order"])
        self.assertIn("modules/05_writing/paper_writing_protocol.md", plan["load_order"])
        self.assertNotIn("core/writing_reasoning_contract.yaml", plan["load_order"])
        self.assertEqual(plan["writing_runtime"]["mode"], "compact")
        self.assertFalse(plan["writing_runtime"]["full_reasoning_authority_preloaded"])

    def test_mixed_or_review_routes_keep_full_reasoning_authority(self):
        review = self.runtime.resolve_runtime("review", competition="CUMCM")
        self.assertIn("core/writing_reasoning_contract.yaml", review["load_order"])
        self.assertEqual(review["writing_runtime"]["mode"], "full_authority")
        self.assertTrue(review["writing_runtime"]["full_reasoning_authority_preloaded"])
        self.assertIn("templates/latex/cumcm/hsk/template_manifest.yaml", review["load_order"])

    def test_figure_handoff_is_dispatched_before_each_question_body(self):
        handoff = "modules/05_writing/paper_writing_protocol.md#让图表参与论证"
        expected_stage = next(
            stage
            for stage in self.contract["template_first_progressive_authoring"]["stages"]
            if stage["id"] == "question_model_solution_result_validation"
        )
        for intent, mode in (("latex", "compact"), ("review", "full_authority")):
            with self.subTest(intent=intent):
                plan = self.runtime.resolve_runtime(intent, competition="CUMCM")
                writing = plan["writing_runtime"]
                self.assertEqual(writing["mode"], mode)
                stage = next(
                    item for item in writing["authoring_sequence"]
                    if item["id"] == "question_model_solution_result_validation"
                )
                self.assertEqual(stage, expected_stage)
                self.assertTrue(stage["repeat_for_each_question_in_template_order"])
                before = stage["before_write_preflight"]
                self.assertTrue(before["required_before_write_now"])
                self.assertTrue(before["dispatch_from_project_state"])
                self.assertIn("current_question_evidence_bundle", before["read_now"])
                self.assertIn(handoff, before["read_now"])
                self.assertIn("current_question_section_file", stage["write_now"])
                self.assertEqual((before["read_now"] + stage["read_now"]).count(handoff), 1)
                if intent == "latex":
                    self.assertEqual(
                        plan["reading_plan"]["delegated_writing_sequence"], writing
                    )
        bundle = self.contract["current_question_evidence_bundle"]
        self.assertIn("current_question_figure_map", bundle["includes"])
        self.assertIn(
            "current_question_figure_map_has_been_reconciled_for_writing_scope",
            self.contract["per_question_writing_capability_preflight"]["before_write_gate"],
        )

    def test_actual_handoff_section_is_reachable_without_whole_protocol_fallback(self):
        # This checks real selector coverage, not the semantic correctness of a placement.
        from reading_plan import SourceReader

        path = "modules/05_writing/paper_writing_protocol.md"
        heading = "## 让图表参与论证"
        lines = self.protocol.splitlines(keepends=True)
        start = lines.index(heading + "\n")
        end = lines.index("## 统一术语并规范引用和行文\n", start)
        preamble = next(index for index, line in enumerate(lines) if line.startswith("## "))
        row = SourceReader(ROOT).describe({"path": path, "headings": [heading]})
        self.assertEqual(row["resolution"], "exact", row)
        selected = "".join("".join(lines[a - 1:b]) for a, b in row["ranges"])
        self.assertEqual(selected, "".join(lines[:preamble] + lines[start:end]))
        self.assertLess(row["planned_bytes"], row["source_bytes"])

    def test_candidate_opening_reuses_chapter_gates_and_reads_the_actual_handoff(self):
        import read_stage

        commit = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True,
        ).strip()
        default = self.runtime.resolve_runtime("latex", competition="CUMCM")
        default_semantics = default["writing_runtime"]["resource_order_semantics"]
        candidate_semantics = self.contract["candidate_formal_reading"]["stage_reading"]
        for event, expected in (("formal_single_question", candidate_semantics),
                                ("cross_chat_formal_resume", candidate_semantics),
                                ("field_explanation", default_semantics)):
            with self.subTest(event=event):
                plan = self.runtime.resolve_runtime("latex", competition="CUMCM",
                                                    candidate_startup_event=event, source_commit=commit)
                writing = plan["writing_runtime"]
                self.assertEqual(writing["resource_order_semantics"], expected)
                self.assertEqual(plan["reading_plan"]["delegated_writing_sequence"], writing)
                self.assertEqual(writing["authoring_sequence"], default["writing_runtime"]["authoring_sequence"])
                self.assertEqual(plan["pre_delivery_gates"], default["pre_delivery_gates"])
                self.assertEqual(plan["startup_reading"]["status"], "selection_only")
        self.assertNotEqual(default_semantics, candidate_semantics)

        # The same handoff must reach the chapter author on the active carrier, including
        # an explicit DOCX request and a contest using the shared template with full reasoning.
        protocol = "modules/05_writing/paper_writing_protocol.md"
        for intent, competition, progressive in (("latex", "CUMCM", True),
                                                  ("latex", "certification cup", True),
                                                  ("docx", "certification cup", False)):
            with self.subTest(intent=intent, competition=competition):
                plan = self.runtime.resolve_runtime(intent, competition=competition,
                                                    candidate_startup_event="formal_single_question",
                                                    source_commit=commit)
                surface = "writing_stage" if progressive else "read_now"
                stage = "question_model_solution_result_validation" if progressive else None
                manifest = "templates/latex/cumcm/hsk/template_manifest.yaml"
                if progressive:
                    self.assertIn(manifest, plan["templates"])
                    if competition == "certification cup":
                        self.assertTrue(plan["writing_runtime"]["full_reasoning_authority_preloaded"])
                        reasoning = "core/writing_reasoning_contract.yaml"
                        rows = [r for r in plan["reading_plan"]["read_now"] if r["path"] == reasoning]
                        self.assertEqual(len(rows), 1)
                        self.assertEqual(rows[0]["planned_bytes"], (ROOT / reasoning).stat().st_size)
                else:
                    self.assertNotIn(manifest, plan["templates"])
                args = (plan, ROOT, commit, surface, protocol)
                first = read_stage.extract(*args, stage_id=stage, chunk_lines=4096)
                texts = [first["returned_chunk"]["text"]]
                for index in range(1, first["chunk_count"]):
                    more = read_stage.extract(*args, stage_id=stage, chunk_lines=4096, chunk_index=index)
                    texts.append(more["returned_chunk"]["text"])
                body = "".join(texts)
                figure_heading = "## 让图表参与论证\n"
                figure_section = self.protocol.split(figure_heading, 1)[1].split("\n## ", 1)[0]
                self.assertIn(figure_heading + figure_section, body)
                self.assertEqual(first["gate_status"], "not_executed_by_reader")

    def test_latex_is_adapter_not_structure_authority(self):
        self.assertIn("LaTeX Adapter", self.adapter)
        self.assertIn("Template-First", self.adapter)
        self.assertIn("本模块负责把已确定的论文内容放入当前 LaTeX 模板", self.adapter)
        self.assertIn("modules/05_writing/paper_writing_protocol.md", self.adapter)
        self.assertIn("一级骨架、二三级标题与正文组织由上述 Authority 确定", self.adapter)
        self.assertIn("目标函数不得为了大括号整齐而塞进约束系统", self.adapter)
        self.assertIn("template_id / instruction_source / override_scope", self.adapter)

    def test_v7_migration_is_manual_dry_run_and_never_overwrites_body(self):
        reasoning = yaml.safe_load(
            (ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8")
        )
        migration = reasoning["v8_compatibility"]["project_migration"]
        self.assertFalse(migration["automatic_rewrite"])
        self.assertFalse(migration["overwrite_filled_body"])
        guide = (ROOT / migration["guide"]).read_text(encoding="utf-8")
        self.assertIn("默认 dry-run", guide)
        self.assertIn("任何冲突均停止", guide)


if __name__ == "__main__":
    unittest.main()
