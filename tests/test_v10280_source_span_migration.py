"""Exercise today's source selections against original rule text and delivered bytes."""
import hashlib
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from read_stage import select_sources, source_chunks
from reading_plan import validate_chunk_coverage
from resolve_runtime import resolve_runtime
from rule_corpus import REGISTRY_PATH, build_corpus


class CurrentSourceSpanTests(unittest.TestCase):
    def select(self, plan, path, surface="read_now", **options):
        rows, _ = select_sources(plan, ROOT, surface, **options)
        matches = [row for row in rows if row["path"] == path and row["origin"] == "skill"]
        self.assertEqual(len(matches), 1, path)
        return matches[0]

    def returned_bytes(self, row):
        raw = (ROOT / row["path"]).read_bytes()
        self.assertEqual(row["sha256"], hashlib.sha256(raw).hexdigest())
        chunks = source_chunks(ROOT, row, None, chunk_lines=64)
        returned = "".join(chunk["text"] for chunk in chunks).encode("utf-8")
        self.assertEqual(row["planned_bytes"], len(returned))
        return returned

    def test_formal_corpus_returns_every_registered_whole_source_in_full(self):
        registry = yaml.safe_load((ROOT / REGISTRY_PATH).read_bytes())
        required = {item for item in registry["public_reading"] if isinstance(item, str)}
        starters = {"templates/code/starter/README.md", "templates/code/matlab/README.md"}
        self.assertTrue(starters <= set(registry["sources"]["conditional"]))
        catalog, volumes = build_corpus(ROOT)
        sources = {row["path"]: row for row in catalog["sources"]}
        self.assertTrue(starters.isdisjoint(sources))
        for path in sorted(required):
            with self.subTest(path=path):
                parts = sources[path]["parts"]
                delivered = b"".join(volumes[p["volume"]][p["volume_start"]:p["volume_end"]] for p in parts)
                self.assertEqual(delivered, (ROOT / path).read_bytes())

    def test_model_design_selects_full_rules_and_scopes_literature_intake(self):
        model = resolve_runtime(request="请先给出建模思路", competition="CUMCM")
        literature = {"core/literature_research_contract.yaml", "packs/artifact/literature_research.md"}
        for path in sorted(literature | {
            "modules/01_problem_audit.md", "modules/02_model_design.md",
            "core/model_approval_contract.yaml", "core/user_execution_contract.yaml",
            "core/project_state.schema.yaml",
        }):
            with self.subTest(path=path):
                self.assertEqual(self.returned_bytes(self.select(model, path)), (ROOT / path).read_bytes())
        figures = resolve_runtime(request="请使用 Python 绘图", competition="CUMCM")
        rows, _ = select_sources(figures, ROOT, "read_now")
        self.assertTrue(literature.isdisjoint(row["path"] for row in rows))
        self.assertTrue(literature.isdisjoint(figures["load_order"]))

    def test_word_review_selects_entire_yaml_mapping_and_only_expands_it_on_condition(self):
        review = resolve_runtime(request="只审查 Word 论文，不修改任何文件", competition="CUMCM")
        path = "core/output_contract.yaml"
        raw = (ROOT / path).read_bytes()
        # Extract the text between actual sibling keys, independently of the YAML selector.
        start = raw.index(b"\nper_question:\n") + 1
        end = raw.index(b"\nmatlab_figure_contract:\n", start) + 1
        section = self.select(review, path)
        self.assertEqual(section["selectors"], {"yaml_paths": ["per_question"]})
        self.assertEqual(self.returned_bytes(section), raw[start:end])
        pack = "packs/artifact/review.md"
        self.assertEqual(self.returned_bytes(self.select(review, pack)), (ROOT / pack).read_bytes())

        rows, unresolved = select_sources(review, ROOT, "conditional")
        self.assertEqual(rows, [])
        self.assertTrue(unresolved)
        full = self.select(review, path, "conditional", condition="current_delivery_scope_or_file_layout_requires_definition")
        self.assertEqual(self.returned_bytes(full), raw)

    def test_restatement_returns_intro_parent_and_entire_section_before_next_sibling(self):
        path = "modules/05_writing/paper_writing_protocol.md"
        writing = resolve_runtime("latex", competition="CUMCM")
        row = self.select(writing, path, "writing_stage", stage_id="problem_restatement")
        raw = (ROOT / path).read_bytes()
        first_section = raw.index(b"\n## ") + 1
        parent = raw.index("\n## 写好前置章节\n".encode()) + 1
        sibling = raw.index("\n### 问题分析\n".encode(), parent) + 1
        self.assertEqual(row["selectors"], {"headings": ["### 问题重述"]})
        self.assertEqual(self.returned_bytes(row), raw[:first_section] + raw[parent:sibling])

        # An explicitly supplied original verifies transport without consulting local Git history.
        chunks = source_chunks(ROOT, row, "test-source", chunk_lines=4)
        self.assertTrue(validate_chunk_coverage(row["ranges"], chunks, expected_source=raw)["complete"])
        index = next(i for i, chunk in enumerate(chunks) if "### 问题重述" in chunk["text"])
        target = chunks[index]
        truncated = dict(target, text=target["text"].replace("问题重述", "", 1))
        wrong = dict(target, text=target["text"].replace("问题重述", "问题分析", 1))
        self.assertEqual(len(wrong["text"].encode()), len(target["text"].encode()))
        for label, replacements in (("missing", []), ("truncated", [truncated]), ("same length", [wrong])):
            with self.subTest(label=label):
                forged = chunks[:index] + replacements + chunks[index + 1:]
                checked = validate_chunk_coverage(row["ranges"], forged, expected_source=raw)
                self.assertFalse(checked["complete"])
                self.assertTrue(checked["missing_ranges"])


if __name__ == "__main__":
    unittest.main()
