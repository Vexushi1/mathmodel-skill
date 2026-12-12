from __future__ import annotations

from copy import deepcopy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from xml.sax.saxutils import escape
import zipfile

import yaml

from tests.current_package_fixture import complete_project
from tests.current_paper_fixture import add_sync_metadata
from tests.test_b2c_total_acceptance import CONTENT_TYPES, DOCX_VALID_DRAWING, ROOT_RELS
from tests.test_sync_project import ROOT, load_syncer

SYNC = load_syncer()
SPEC = importlib.util.spec_from_file_location("audit_reading_plan", ROOT / "scripts/reading_plan.py")
READING = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(READING)


def write_state(root, state):
    (root / "state/project_state.yaml").write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")


def figure_table(rows):
    text = "| 图号 | 绘图程序 | 导出文件 |\n|---|---|---|\n"
    return text + "".join(f"| {identifier} | {script} | {output} |\n" for identifier, script, output in rows)


def _selected_docx(root, state):
    """Build a literal DOCX carrier for the actual scalar workbook results."""
    relative = "draft_docx/paper.docx"
    path = root / relative
    path.parent.mkdir()
    paper = state["paper_framework"]
    policy = paper["claim_consumption_policy"]
    policy["paper_source"] = {"format": "docx", "entrypoint": relative}
    framework = root / "模型论文框架.md"
    text = framework.read_text(encoding="utf-8")
    paragraphs, relationships, images = [], [], []
    for index, binding in enumerate(policy["figure_bindings"], 1):
        fragments = [item for item in paper["paper_fragments"] if item["scope"] == f"Q{index}"]
        fragment = next(item for item in fragments if item["kind"] == "figure_or_table_claim")
        caption = ("First" if index == 1 else "Second") + " scalar result 3 无量纲."
        text = text.replace(f"final_latex/figure_q{index}.tex:7", f"{relative}:p{4 * index}")
        text = text.replace(f"| Q{index}_F01 | Scalar result 3 无量纲. |", f"| Q{index}_F01 | {caption} |")
        fragment["anchor"] = caption.removesuffix(" 3 无量纲.")
        text = text.replace(f"| {fragment['id']} | figure_or_table_claim | Q{index} | claim:{'answer_claim' if index == 1 else 'answer_claim_q2'} | Scalar result |",
                            f"| {fragment['id']} | figure_or_table_claim | Q{index} | claim:{'answer_claim' if index == 1 else 'answer_claim_q2'} | {fragment['anchor']} |")
        bookmark = f"figure_q{index}"
        reference = ("First" if index == 1 else "Second") + " accepted result figure."
        binding["carrier_locator"] = {"kind": "docx_bookmark", "value": bookmark, "body_reference": reference}
        for kind in ("abstract_claim", "question_result_text"):
            item = next(item for item in fragments if item["kind"] == kind)
            paragraphs.append(f"<w:p><w:r><w:t>{escape(item['anchor'])} 3.</w:t></w:r></w:p>")
        drawing = DOCX_VALID_DRAWING.replace("rImg1", f"rImg{index}")
        paragraphs.append(f'<w:p><w:bookmarkStart w:id="{index}" w:name="{bookmark}"/>'
                          f'<w:r>{drawing}</w:r><w:r><w:t>{escape(caption)}</w:t></w:r>'
                          f'<w:bookmarkEnd w:id="{index}"/></w:p>')
        paragraphs.append(f'<w:p><w:hyperlink w:anchor="{bookmark}"><w:r><w:t>{reference}</w:t></w:r></w:hyperlink></w:p>')
        relationships.append(f'<Relationship Id="rImg{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/figure{index}.png"/>')
        images.append((f"word/media/figure{index}.png", (root / binding["image_path"]).read_bytes()))
    for fragment in paper["paper_fragments"]:
        text = text.replace(f"`{fragment['source_file']}`", f"`{relative}`")
        fragment["source_file"] = relative
    document = ('<?xml version="1.0" encoding="UTF-8"?><w:document '
                'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>'
                + "".join(paragraphs) + '<w:sectPr/></w:body></w:document>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", ROOT_RELS)
        archive.writestr("word/document.xml", document)
        archive.writestr("word/_rels/document.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(relationships) + '</Relationships>')
        for name, contents in images:
            archive.writestr(name, contents)
    framework.write_text(text, encoding="utf-8")
    state["artifacts"]["docx"] = [relative]


def make_current_project(root, *, root_figure=False, questions=1, result_dependency=False):
    state = complete_project(root, analysis="passed", questions=questions, result_dependency=result_dependency)
    add_sync_metadata(root, state)
    state["project"]["current_phase"] = "writing_docx"
    framework = root / "模型论文框架.md"
    text = framework.read_text(encoding="utf-8")
    figures = []
    for number, chinese in enumerate(("一", "二")[:questions], 1):
        entry = state["subproblems"][f"Q{number}"]
        entry.update(status="validated", result_summary_status="current",
                     evidence=[entry["solution_workbook"], entry["result_analysis_workbook"]])
        old_relative = f"figures/q{number}_f01.png"
        relative = "figures/当前图.png" if root_figure and number == 1 else f"问题{chinese}求解/当前图.png"
        figure = root / relative
        (root / old_relative).rename(figure)
        figures.append(figure)
        text = text.replace(old_relative, relative)
        script = root / entry["matlab_script"]
        export = "../" + relative if relative.startswith("figures/") else "当前图.png"
        script.write_text(f'readcell("问题{chinese}求解结果.xlsx");\nexportgraphics(gcf, "{export}");\n', encoding="utf-8")
        state["paper_framework"]["claim_consumption_policy"]["figure_bindings"][number - 1]["image_path"] = relative
    state["artifacts"]["approved_figures"] = [path.relative_to(root).as_posix() for path in figures]
    state["artifacts"]["figures"] = list(state["artifacts"]["approved_figures"])
    framework.write_text(text, encoding="utf-8")
    _selected_docx(root, state)
    state["paper_framework"]["sha256"] = SYNC.sha256_text(framework.read_text(encoding="utf-8"))
    write_state(root, state)
    snapshots = SYNC.synchronize(root, delivery_scope="docx")["questions"]
    for question, snapshot in snapshots.items():
        entry = state["subproblems"][question]
        for role in ("data", "primary_code", "analysis_code", "solution_workbook", "result_analysis_workbook"):
            assert snapshot["artifact_hashes"][role] == entry["validated_artifact_hashes"][role]
        entry["artifact_hashes"] = deepcopy(snapshot["artifact_hashes"])
        entry["validated_artifact_hashes"] = deepcopy(snapshot["artifact_hashes"])
    write_state(root, state)
    return state, figures[0]


class CurrentArtifactTests(unittest.TestCase):
    def test_first_source_change_fails_same_formal_check_in_read_and_write_modes(self):
        reports = []
        for write in (False, True):
            with self.subTest(write=write), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                state, _ = make_current_project(root)
                self.assertEqual(SYNC.synchronize(root, strict=True, delivery_scope="docx")["status"], "passed")
                (root / "问题一求解/问题一求解.py").write_text("# changed\n", encoding="utf-8")
                before = (root / "state/project_state.yaml").read_bytes()
                report = SYNC.synchronize(root, write=write, strict=True, delivery_scope="docx")
                reports.append((report["status"], report["issues"], report["stale_questions"]))
                self.assertEqual(report["status"], "failed")
                self.assertIn("Q1", report["stale_questions"])
                if not write:
                    self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
                else:
                    saved = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
                    self.assertTrue(saved["subproblems"]["Q1"]["artifacts_stale"])
                    self.assertEqual(saved["subproblems"]["Q1"]["validated_artifact_hashes"],
                                     state["subproblems"]["Q1"]["validated_artifact_hashes"])
        self.assertEqual(reports[0], reports[1])

    def test_root_figure_mapping_is_hashed_and_changes_invalidate_without_reapproval(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, figure = make_current_project(root, root_figure=True)
            baseline = SYNC.synchronize(root, delivery_scope="docx")
            snapshot = baseline["questions"]["Q1"]
            self.assertEqual(baseline["status"], "passed", baseline["issues"])
            self.assertEqual(snapshot["figures"], ["figures/当前图.png"])
            self.assertEqual(READING._figure_binding(root, state, "Q1"), [])
            figure.write_bytes(b"%PDF synthetic figure v2")
            changed = SYNC.synchronize(root, delivery_scope="docx")
            self.assertEqual(changed["status"], "failed")
            self.assertIn("Q1", changed["stale_questions"])
            self.assertTrue(READING._figure_binding(root, state, "Q1"))
            self.assertEqual(yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8")), state)

    def test_equivalent_root_spelling_preserves_approved_binding_and_hash_check(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state, figure = make_current_project(root, root_figure=True)
            (root / "nested").mkdir()
            alias = root / "nested" / ".."
            # As with Windows long/short aliases, discovery returns canonical paths.
            self.assertNotEqual(alias, alias.resolve())
            self.assertEqual(READING._figure_binding(alias, state, "Q1"), [])
            figure.write_bytes(b"%PDF changed after approval")
            self.assertEqual(READING._figure_binding(alias, state, "Q1"),
                             ["current figure bundle is not bound to its validated hash"])

    def test_canonical_figure_root_still_rejects_existing_outside_approved_file(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp).resolve()
            root = parent / "project"
            root.mkdir()
            state, _ = make_current_project(root, root_figure=True)
            (root / "nested").mkdir()
            (parent / "outside.pdf").write_bytes(b"%PDF outside project")
            state["artifacts"]["approved_figures"].append("../outside.pdf")
            issues = READING._figure_binding(root / "nested" / "..", state, "Q1")
            self.assertTrue(any("escapes its root" in issue for issue in issues), issues)

    def test_approved_root_figure_without_mapping_is_diagnosed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, figure = make_current_project(root)
            target = root / "figures/q1.pdf"
            target.parent.mkdir(exist_ok=True)
            figure.rename(target)
            state["artifacts"]["approved_figures"] = ["figures/q1.pdf"]
            write_state(root, state)
            report = SYNC.synchronize(root, delivery_scope="docx")
            self.assertTrue(any("映射" in item for item in report["warnings"]), report["warnings"])

    def test_scoped_discovery_shared_files_deduplicates_and_does_not_guess_names(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "figures").mkdir()
            for name in ("shared.pdf", "same.pdf", "q1_unregistered.pdf"):
                (root / "figures" / name).write_bytes(name.encode())
            scripts = []
            for number in (1, 2):
                folder = root / f"question{number}"
                folder.mkdir()
                script = folder / "plot.m"
                script.write_text("% fixture\n")
                scripts.append(script)
            (root / "模型论文框架.md").write_text("## 图表证据链\n" + figure_table([
                ("shared", "question1/plot.m; question2/plot.m", "figures/shared.pdf"),
                ("one", "question1/plot.m", "figures/same.pdf; figures/shared.pdf"),
            ]), encoding="utf-8")
            first, issues = SYNC.PROJECT_SNAPSHOT.scoped_figure_files(root, scripts[0])
            second, second_issues = SYNC.PROJECT_SNAPSHOT.scoped_figure_files(root, scripts[1])
            self.assertEqual(issues + second_issues, [])
            self.assertEqual({p.name for p in first}, {"same.pdf", "shared.pdf"})
            self.assertEqual([p.name for p in second], ["shared.pdf"])

    def test_declared_export_deletion_and_escape_are_diagnosed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, figure = make_current_project(root, root_figure=True)
            figure.unlink()
            report = SYNC.synchronize(root, delivery_scope="docx")
            self.assertEqual(report["status"], "failed")
            self.assertIn("Q1", report["stale_questions"])
            framework = root / "模型论文框架.md"
            framework.write_text("## 图表证据链\n" + figure_table([
                ("F1", "问题一求解/q1_plot.m", "../outside.pdf")
            ]), encoding="utf-8")
            _, issues = SYNC.PROJECT_SNAPSHOT.scoped_figure_files(root, root / "问题一求解/q1_plot.m")
            self.assertTrue(any("越出" in item for item in issues))

    def test_independent_global_figure_is_reported_without_blocking_question_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, _ = make_current_project(root)
            global_figure = root / "独立机理图.svg"
            global_figure.write_text("<svg/>", encoding="utf-8")
            state["artifacts"]["approved_figures"].append(global_figure.name)
            write_state(root, state)
            report = SYNC.synchronize(root, delivery_scope="docx")
            self.assertEqual(report["status"], "passed", report["issues"])
            self.assertTrue(any(global_figure.name in item for item in report["warnings"]))
            self.assertNotIn(global_figure.name, report["questions"]["Q1"]["figures"])

    def test_newly_discovered_approved_bundle_requires_existing_manual_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, _ = make_current_project(root, root_figure=True)
            state["subproblems"]["Q1"]["validated_artifact_hashes"].pop("figure_bundle")
            write_state(root, state)
            report = SYNC.synchronize(root, write=True, delivery_scope="docx")
            self.assertTrue(any("需人工复核绑定" in issue for issue in report["issues"]))
            saved = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
            self.assertNotIn("figure_bundle", saved["subproblems"]["Q1"]["validated_artifact_hashes"])
            self.assertEqual(saved["artifacts"]["approved_figures"], state["artifacts"]["approved_figures"])

    def test_literal_exports_and_exact_figure_id_support_non_matlab_carriers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "问题一求解"
            folder.mkdir()
            (root / "figures").mkdir()
            script = folder / "q1_plot.m"
            script.write_text("exportgraphics(gcf, '../figures/line.pdf');\n", encoding="utf-8")
            (root / "figures/line.pdf").write_bytes(b"line")
            (root / "figures/mechanism.svg").write_bytes(b"mechanism")
            (root / "模型论文框架.md").write_text(
                "### Q1\n| Figure ID | MATLAB 脚本 |\n|---|---|\n| mechanism | |\n"
                "## 图表证据链\n" + figure_table([
                    ("mechanism", "figures/mechanism.drawio", "figures/mechanism.svg")
                ]), encoding="utf-8")
            figures, issues = SYNC.PROJECT_SNAPSHOT.scoped_figure_files(root, script, {"framework_section": "### Q1"})
            self.assertEqual(issues, [])
            self.assertEqual({path.name for path in figures}, {"line.pdf", "mechanism.svg"})
            mechanism, issues = SYNC.PROJECT_SNAPSHOT.scoped_figure_files(
                root, None, {"framework_section": "### Q1"})
            self.assertEqual(issues, [])
            self.assertEqual({path.name for path in mechanism}, {"mechanism.svg"})

    def test_same_filename_in_other_directory_and_unrelated_picture_do_not_change_bundle(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, figure = make_current_project(root, root_figure=True)
            (root / "unrelated").mkdir()
            other = root / "unrelated" / figure.name
            other.write_bytes(b"different unrelated figure")
            report = SYNC.synchronize(root, delivery_scope="docx")
            self.assertEqual(report["status"], "passed", report["issues"])
            self.assertEqual(report["stale_questions"], [])
            self.assertEqual(report["questions"]["Q1"]["individual_figure_hashes"],
                             {"figures/当前图.png": SYNC.sha256_file(figure)})

    def test_invalid_current_mapping_warns_in_discovery_but_blocks_formal_figure_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, figure = make_current_project(root, root_figure=True)
            figure.unlink()
            ordinary = SYNC.synchronize(root)
            formal = SYNC.synchronize(root, delivery_scope="figures")
            diagnostic = "图表映射声明的文件不存在"
            self.assertTrue(any(diagnostic in message for message in ordinary["warnings"]))
            self.assertFalse(any(diagnostic in message for message in ordinary["issues"]))
            self.assertTrue(any(diagnostic in message for message in formal["issues"]))

    def test_read_only_sync_propagates_fragment_stale_without_writing_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state, figure = make_current_project(root)
            paper = state["paper_framework"]
            abstract = next(item for item in paper["paper_fragments"] if item["kind"] == "abstract_claim")
            abstract.update(scope="global", depends_on=["claim:answer_claim", "paper.result.q1"])
            paper["paper_fragments"].append({
                "id": "paper.unrelated", "kind": "paper_section", "scope": "Q2", "depends_on": [],
                "anchor": "Background note", "source_file": "draft_docx/paper.docx", "status": "current",
            })
            framework = root / "模型论文框架.md"
            text = framework.read_text(encoding="utf-8").replace(
                "| paper.abstract.q1 | abstract_claim | Q1 | claim:answer_claim |",
                "| paper.abstract.q1 | abstract_claim | global | claim:answer_claim;paper.result.q1 |")
            text = text.replace("\n## 图表证据链", "\n| paper.unrelated | paper_section | Q2 |  | Background note | `draft_docx/paper.docx` | current |\n\n## 图表证据链")
            framework.write_text(text, encoding="utf-8")
            paper["sha256"] = SYNC.sha256_text(text)
            docx = root / "draft_docx/paper.docx"
            with zipfile.ZipFile(docx) as archive:
                parts = {name: archive.read(name) for name in archive.namelist()}
            parts["word/document.xml"] = parts["word/document.xml"].replace(
                b"<w:sectPr/>", b"<w:p><w:r><w:t>Background note</w:t></w:r></w:p><w:sectPr/>")
            with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, data in parts.items():
                    archive.writestr(name, data)
            write_state(root, state)
            baseline = SYNC.synchronize(root, delivery_scope="docx")
            self.assertEqual(baseline["status"], "passed", baseline["issues"])
            figure.write_bytes(b"changed")
            before = (root / "state/project_state.yaml").read_bytes()
            report = SYNC.synchronize(root, delivery_scope="docx")
            self.assertEqual(report["stale_paper_fragments"],
                             ["paper.abstract.q1", "paper.figure.q1", "paper.result.q1"])
            self.assertTrue(any("stale paper fragments" in item for item in report["issues"]))
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)

    def test_source_change_propagates_to_result_dependency_but_not_independent_question(self):
        for dependent in (True, False):
            with self.subTest(dependent=dependent), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                state, _ = make_current_project(root, questions=2, result_dependency=dependent)
                snapshots = SYNC.synchronize(root, delivery_scope="docx")["questions"]
                for key, snapshot in snapshots.items():
                    state["subproblems"][key]["artifact_hashes"] = deepcopy(snapshot["artifact_hashes"])
                    state["subproblems"][key]["validated_artifact_hashes"] = deepcopy(snapshot["artifact_hashes"])
                write_state(root, state)
                baseline = SYNC.synchronize(root, delivery_scope="docx")
                self.assertEqual(baseline["status"], "passed", baseline["issues"])
                (root / "问题一求解/问题一求解.py").write_text("# current source changed\n", encoding="utf-8")
                changed = SYNC.synchronize(root, delivery_scope="docx")
                self.assertEqual(changed["status"], "failed")
                self.assertEqual(changed["stale_questions"], ["Q1", "Q2"] if dependent else ["Q1"])


if __name__ == "__main__":
    unittest.main()
