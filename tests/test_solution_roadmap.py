"""A roadmap must represent every approved question and only actual transfers."""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]

import audit_paper_prose
import generate_mechanism_drawio as generator
import semantic_identity
import sync_project
from drawio_case import base_spec, roadmap_spec
from test_sync_project import framework_text, write_state
from test_v900_semantic_identity_binding import framework, identity, structured_question
from validate_drawio_figure import validate_drawio_bytes


def project(root, questions):
    write_state(root)
    path = root / "state/project_state.yaml"
    state = yaml.safe_load(path.read_bytes())
    state["preprocessing"] = {"decision": "not_needed", "status": "not_applicable"}
    template = state["subproblems"].pop("Q1")
    sections = []
    for i, q in enumerate(questions):
        deps = [{"question": questions[0], "kind": "model"}] if i == 1 else []
        model = dict(identity(), question=q, dependencies=deps, preprocessing_decision="not_needed")
        heading = f"### {q}：第{q[1:]}问"
        section = framework(model).split("# 模型论文框架\n\n", 1)[1]
        section = section.replace("### Q1：第一问", heading).replace(" Q1 -->", f" {q} -->")
        sections.append(section)
        entry = deepcopy(template)
        entry.update(structured_question(), framework_section=heading, depends_on=deps)
        entry["semantic_text_hash"] = semantic_identity.inspect_question_semantics(section, q)["semantic_text_hash"]
        for field in ("semantic_identity_hash", "validated_semantic_identity_hash", "approved_semantic_identity_hash"):
            entry[field] = semantic_identity.semantic_identity_hash(model)
        state["subproblems"][q] = entry
    text = framework_text().replace("### Q1\n", "\n".join(sections))
    (root / "模型论文框架.md").write_text(text, encoding="utf-8")
    state["paper_framework"]["sha256"] = sync_project.sha256_text(text)
    spec = roadmap_spec(state["subproblems"])
    state["artifacts"]["approved_figures"] = spec["artifact"]["final_exports"]
    path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
    return state, spec


def write_spec(root, spec):
    artifact = spec["artifact"]
    artifact["spec_sha256"] = generator.canonical_spec_sha256(spec)
    drawing = generator.generate_drawio(spec)
    preview = b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="10" height="10"/></svg>'
    artifact.update(preview="figures/preview/solution_roadmap.svg", validation_status="passed",
                    visual_review_status="approved_for_paper", drawio_sha256=hashlib.sha256(drawing).hexdigest(),
                    preview_sha256=hashlib.sha256(preview).hexdigest())
    for relative, raw in ((artifact["editable_source"], drawing), (artifact["preview"], preview),
                          (artifact["final_exports"][0], preview)):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_bytes(raw)
    (root / artifact["spec_source"]).write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")


class SolutionRoadmapTests(unittest.TestCase):
    def test_color_and_inspectable_transfers(self):
        spec = roadmap_spec()
        raw = generator.generate_drawio(spec)
        self.assertIn(b"fillColor=#D6EAF5", raw)
        self.assertNotIn(b"fillColor=#D6EAF5", generator.generate_drawio(base_spec()))
        cells = {cell.get("id"): cell for cell in ET.fromstring(raw).iter("mxCell")}
        self.assertEqual(cells["nQ3"].get("hskQuestion"), "Q3")
        self.assertEqual(cells["transfer0"].get("hskDependencyKind"), "model")
        self.assertFalse([f for f in validate_drawio_bytes(raw, spec=spec) if f.severity == "blocking"])

    def test_multiple_steps_layered_layout_and_named_locations(self):
        spec = roadmap_spec()
        spec["layout_mode"] = "layered_lr"
        spec["nodes"].append(dict(spec["nodes"][0], id="dispatch", label="分配 A 站车辆"))
        step = dict(spec["edges"][0], id="within", target="dispatch", label="K-means 聚类")
        del step["dependency_kind"]
        spec["edges"].append(step)
        for node in spec["nodes"]:
            del node["geometry"]
        spec["artifact"]["spec_sha256"] = generator.canonical_spec_sha256(spec)
        normalized = generator.validate_spec(spec)
        self.assertEqual(generator.canonical_spec_sha256(normalized), spec["artifact"]["spec_sha256"])
        raw = generator.generate_drawio(normalized)
        self.assertFalse([f for f in validate_drawio_bytes(raw, spec=normalized) if f.severity == "blocking"])

    def test_bad_bindings_labels_and_direction_are_rejected_before_rendering(self):
        spec = roadmap_spec()
        spec["groups"].append(dict(id="cluster", label="区域划分", source_anchor="题面",
                                   geometry={"x": 5, "y": 5, "width": 300, "height": 250}))
        for group, field, value in (
            ("nodes", "label", "半径 r"), ("groups", "label", r"\(x\)"),
            ("edges", "label", "x=3"), ("edges", "label", ""),
            ("nodes", "question_id", "Q2"), ("edges", "direction", "backward"),
            ("edges", "dependency_kind", "other"),
        ):
            with self.subTest(group=group, field=field, value=value):
                changed = deepcopy(spec)
                changed[group][0][field] = value
                with self.assertRaises(generator.SpecError):
                    generator.generate_drawio(changed)
        for revision in (True, 0, "1"):
            spec["question_models"]["Q3"]["semantic_revision"] = revision
            with self.assertRaises(generator.SpecError):
                generator.validate_spec(spec)

    def test_editable_xml_cannot_change_transfers_by_refreshing_the_file_hash(self):
        spec = roadmap_spec()
        raw = generator.generate_drawio(spec)
        for old, new in (("配送区域边界", "$x=1$"), ("endArrow=block", "endArrow=none"),
                         ('hskQuestion="Q3"', 'hskQuestion="Q1"'), ('hskSpecSha256="', 'hskSpecSha256="7')):
            with self.subTest(old=old):
                edited = raw.replace(old.encode(), new.encode())
                spec["artifact"]["drawio_sha256"] = hashlib.sha256(edited).hexdigest()
                self.assertTrue(any(f.severity == "blocking" and f.code.startswith("roadmap_")
                                    for f in validate_drawio_bytes(edited, spec=spec)))

    def test_actual_ids_independent_questions_and_removal(self):
        for questions in (["Q1"], ["Q1", "Q3"], ["Q1", "Q2", "Q3", "Q4", "Q5"]):
            with self.subTest(questions=questions), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                state, spec = project(root, questions)
                write_spec(root, spec)
                before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
                report = sync_project.synchronize(root, delivery_scope="mechanism", write=True)
                self.assertEqual(report["status"], "passed", report["issues"])
                self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
                if len(questions) > 2:
                    del state["subproblems"]["Q3"]
                    (root / "state/project_state.yaml").write_text(yaml.safe_dump(state), encoding="utf-8")
                    failed = sync_project.synchronize(root, delivery_scope="mechanism")
                    self.assertTrue(any("Q3" in i and "题号" in i for i in failed["issues"]), failed)

    def test_non_owner_lost_approval_or_newly_approved_revision_requires_new_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            original, spec = project(root, ["Q1", "Q3"])
            write_spec(root, spec)
            for change in ({"human_model_approval_status": "pending"},
                           {"semantic_revision": 4, "approved_semantic_revision": 4, "validated_semantic_revision": 4}):
                state = deepcopy(original)
                state["subproblems"]["Q3"].update(change)
                (root / "state/project_state.yaml").write_text(yaml.safe_dump(state), encoding="utf-8")
                for scope in ("mechanism", "figures"):
                    with self.subTest(change=change, scope=scope):
                        report = sync_project.synchronize(root, delivery_scope=scope)
                        self.assertTrue(any("Q3" in i and "路线图" in i for i in report["issues"]), report["issues"])

    def test_state_model_digest_and_cross_question_transfer_rechecked_after_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            state, spec = project(root, ["Q1", "Q3"])
            spec["question_models"]["Q3"]["semantic_identity_hash"] = "9" * 64
            write_spec(root, spec)
            report = sync_project.synchronize(root, delivery_scope="mechanism")
            self.assertTrue(any("Q3" in i and "模型已变化" in i for i in report["issues"]), report["issues"])
            spec = roadmap_spec(state["subproblems"])
            write_spec(root, spec)
            state["subproblems"]["Q3"]["depends_on"].clear()
            (root / "state/project_state.yaml").write_text(yaml.safe_dump(state), encoding="utf-8")
            report = sync_project.synchronize(root, delivery_scope="mechanism")
            self.assertTrue(any("跨问依赖" in i for i in report["issues"]), report["issues"])

    def test_edges_agree_with_state_even_after_a_fresh_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            _, original = project(root, ["Q1", "Q3", "Q4"])
            for change in (None, {"target": "nQ4"}, {"dependency_kind": "data"}, {"source": "nQ3", "target": "nQ1"}):
                spec = deepcopy(original)
                if change is None:
                    spec["edges"].clear()
                else:
                    spec["edges"][0].update(change)
                write_spec(root, spec)
                report = sync_project.synchronize(root, delivery_scope="mechanism")
                self.assertTrue(any("跨问依赖" in i for i in report["issues"]), report["issues"])


class RoadmapPaperTests(unittest.TestCase):
    header = r"\section{问题分析}\subsection{问题一的分析}划分配送区域。\subsection{问题二的分析}按区域分配车辆。"
    graphic = (r"各问的衔接见图~\ref{fig:solution-roadmap}。"
               r"\begin{figure}[H]\centering\includegraphics[width=0.8\linewidth]{../figures/q1_solution_roadmap.pdf}"
               r"\caption{全题技术路线图}\label{fig:solution-roadmap}\end{figure}")
    rest = r"\section{模型假设}假设。\section{问题一模型建立及求解}正文。\section{问题二模型建立及求解}正文。"

    def findings(self, body):
        return {f.code for f in audit_paper_prose.audit_text(r"\begin{document}" + body + r"\end{document}")
                if f.code.startswith(("solution_roadmap", "formula_in_problem", "figure_caption"))}

    def test_active_caption_and_analysis_text_exclude_graphic_options_and_references(self):
        self.assertFalse(self.findings(self.header + self.graphic + self.rest))
        for formula in ("$x_i$", r"\(x\)", r"\ensuremath{z}", "温度=3"):
            graphic = self.graphic.replace("技术路线图", "技术路线图" + formula)
            self.assertIn("formula_in_problem_analysis", self.findings(self.header + graphic + self.rest))
        self.assertFalse(self.findings(self.header + "% $a=2$\n" + self.graphic + self.rest))

    def test_modular_assembly_audits_the_actual_inserted_figure(self):
        with tempfile.TemporaryDirectory() as tmp:
            main = Path(tmp) / "main.tex"
            figure = main.with_name("route.tex")
            main.write_text(r"\begin{document}" + self.header + r"\input{route}" + self.rest + r"\end{document}",
                            encoding="utf-8")
            figure.write_text(self.graphic, encoding="utf-8")
            self.assertFalse([f for f in audit_paper_prose.audit_file(main) if f.code.startswith("solution_roadmap")])
            figure.write_text(self.graphic.replace("技术路线图", "技术路线图 $x^2$"), encoding="utf-8")
            self.assertIn("formula_in_problem_analysis", {f.code for f in audit_paper_prose.audit_file(main)})

    def test_placement_duplicate_caption_intro_and_missing_only_for_full_multiple_questions(self):
        self.assertFalse(self.findings(self.header))
        self.assertFalse(self.findings(self.header.split(r"\subsection{问题二")[0]
                                       + self.rest.split(r"\section{问题二")[0]))
        self.assertIn("solution_roadmap_missing", self.findings(self.header + self.rest))
        self.assertIn("solution_roadmap_position", self.findings(self.header + self.rest + self.graphic))
        self.assertIn("solution_roadmap_position", self.findings(
            self.header.replace(r"\subsection{问题二", self.graphic + r"\subsection{问题二") + self.rest))
        self.assertIn("solution_roadmap_duplicate", self.findings(self.header + self.graphic + self.rest + self.graphic))
        self.assertIn("solution_roadmap_intro", self.findings(
            self.header + self.graphic.replace(r"\ref{fig:solution-roadmap}", "") + self.rest))
        misplaced = self.graphic.replace(r"\caption{全题技术路线图}", "").replace(
            r"\centering", r"\centering\caption{全题技术路线图}")
        self.assertIn("figure_caption_before_graphic", self.findings(self.header + misplaced + self.rest))
