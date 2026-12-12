"""Current project writes reject ambiguous or retired State before any mutation."""
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import project_transaction as TX
import project_solver_backend as BACKEND
import sync_project as SYNC
import artifact_identity as IDENTITY


def tree_bytes(root):
    return {path.relative_to(root).as_posix():
            ("link", os.readlink(path)) if path.is_symlink() else
            ("file", path.read_bytes()) if path.is_file() else ("directory",)
            for path in root.rglob("*")}


def current_state():
    return {"project": {"evidence_format": "2.0.0", "state_generation": 0}, "subproblems": {}}


class CurrentProjectWriteTests(unittest.TestCase):
    def test_current_marker_does_not_allow_retired_or_ambiguous_nested_state(self):
        snippets = (
            ("subproblems: {Q1: {model_hash: null}}\n", IDENTITY.ArtifactIdentityError),
            ("subproblems: {Q1: {classification: {capabilities: {}}}}\n", IDENTITY.ArtifactIdentityError),
            ("subproblems: {Q1: {depends_on: [Q2]}}\n", IDENTITY.ArtifactIdentityError),
            ("subproblems: {Q1: {matlab_script: null}}\n", IDENTITY.ArtifactIdentityError),
            ("paper_framework: {version: v0.7}\n", IDENTITY.ArtifactIdentityError),
            ("subproblems: {Q1: {model_hash: null}, Q1: {}}\n", TX.ProjectFormatError),
            ("metadata: &entry\n  artifact_hashes: {model: null}\n  'artifact_hashes': {}\nsubproblems:\n  Q1: *entry\n", TX.ProjectFormatError),
            ("subproblems: {Q1: {depends_on: [{question: Q2, kind: old, 'kind': data}]}}\n", TX.ProjectFormatError),
        )
        for snippet, expected in snippets:
            with self.subTest(snippet=snippet), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                state_path = root / TX.STATE_RELATIVE_PATH
                state_path.parent.mkdir()
                state_path.write_text("project:\n  evidence_format: 2.0.0\n" + snippet, encoding="utf-8")
                (root / TX.FRAMEWORK_RELATIVE_PATH).write_text("existing framework", encoding="utf-8")
                before = tree_bytes(root)
                for operation in (
                    lambda: TX.commit_project_state(root, current_state(), expected_generation=0),
                    lambda: TX.load_state_for_update(root),
                    lambda: TX.recover_project_transaction(root),
                    lambda: TX.prepare_history_archive(root, "state/history/test", expected_generation=0,
                        expected_file_hashes={TX.STATE_RELATIVE_PATH: TX.sha256_file(state_path)}),
                ):
                    with self.assertRaises(expected):
                        operation()
                    self.assertEqual(tree_bytes(root), before)

    def test_rejected_formats_do_not_lock_recover_archive_or_write_sync_report(self):
        sources = (
            None, "project: {}\n", "project:\n  evidence_format: 1.4.0\n",
            "project:\n  evidence_format: 9.0.0\n",
            "project:\n  evidence_format: 1.4.0\nproject:\n  evidence_format: 2.0.0\n",
            "project:\n  evidence_format: 1.4.0\n  'evidence_format': 2.0.0\n",
            "project:\n  evidence_format: 2.0.0\n'project':\n  evidence_format: 1.4.0\n",
            "project: {evidence_format: 2.0.0}\n",
            "project:\n  nested:\n    evidence_format: 2.0.0\n",
            "defaults: &p\n  evidence_format: 2.0.0\nproject: *p\n",
            "project:\n  <<: {evidence_format: 1.4.0}\n  evidence_format: 2.0.0\n",
            "project:\n  evidence_format: 2.0.0\n---\nproject:\n  evidence_format: 1.4.0\n",
        )
        for source in sources:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / TX.STATE_RELATIVE_PATH
                if source is not None:
                    path.parent.mkdir()
                    path.write_text(source, encoding="utf-8")
                (root / TX.FRAMEWORK_RELATIVE_PATH).write_text("existing framework\n", encoding="utf-8")
                before = tree_bytes(root)
                calls = (
                    lambda: TX.commit_project_state(root, current_state(), expected_generation=0),
                    lambda: TX.load_state_for_update(root),
                    lambda: TX.recover_project_transaction(root),
                    lambda: TX.prepare_history_archive(root, "state/history/test", expected_generation=0,
                        expected_file_hashes={TX.STATE_RELATIVE_PATH: TX.sha256_file(path) if path.is_file() else None}),
                    lambda: SYNC.synchronize(root, write=True),
                    lambda: BACKEND.select_project_backend(root, backend="python", reason="Synthetic selection",
                        expected_generation=0),
                    lambda: BACKEND.migrate_project_backend(root, target_backend="matlab", reason="Synthetic migration",
                        expected_generation=0, expected_state_sha256="a" * 64,
                        confirmed_preview_sha256="b" * 64, confirmed_effects_sha256="c" * 64,
                        confirm_migration=True),
                )
                for call in calls:
                    with self.assertRaises(TX.ProjectFormatError):
                        call()
                    self.assertEqual(tree_bytes(root), before)

    def test_formal_paper_writers_reject_before_reports_cleanup_or_compiler(self):
        import audit_latex_project as audit
        import instantiate_model_paper_framework as framework
        import latex_delivery as delivery
        import render_paper as render

        profile = {"engine": "xelatex", "bibliography": "none", "sequence": ["xelatex"]}
        for source in (None, "project:\n  evidence_format: 1.0.0\n",
                       "project:\n  evidence_format: 1.0.0\n  'evidence_format': 2.0.0\n"):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                final = root / "final_latex"
                final.mkdir()
                main = final / "main.tex"
                main.write_text("\\documentclass{article}\\begin{document}x\\end{document}", encoding="utf-8")
                main.with_suffix(".pdf").write_bytes(b"existing PDF")
                main.with_suffix(".fls").write_bytes(b"existing dependency evidence")
                (root / TX.FRAMEWORK_RELATIVE_PATH).write_text("existing project framework", encoding="utf-8")
                if source is not None:
                    (root / "state").mkdir()
                    (root / TX.STATE_RELATIVE_PATH).write_text(source, encoding="utf-8")
                before = tree_bytes(root)
                for operation in (
                    lambda: audit.write_audit_report(main_file=main, findings=[]),
                    lambda: delivery.write_compile_report(project=final, main=main, profile="test",
                        engine="xelatex", bibliography="none", sequence=["xelatex"]),
                    lambda: render.compile_project(final, main, profile, None, None, None),
                    lambda: framework._write_or_print("new framework", root / TX.FRAMEWORK_RELATIVE_PATH),
                    lambda: audit.write_audit_report(main_file=main, findings=[], mode="template_smoke"),
                ):
                    with self.assertRaises(TX.ProjectFormatError):
                        operation()
                    self.assertEqual(tree_bytes(root), before)
                with patch.object(sys, "argv", ["render_paper.py", str(final), "--profile", "test", "--clean"]), \
                        patch.object(render, "load_profiles", return_value={"test": profile}), \
                        patch.object(render, "run") as compiler:
                    with self.assertRaises(SystemExit):
                        render.main()
                compiler.assert_not_called()
                self.assertEqual(tree_bytes(root), before)

    def test_current_machine_yaml_variants_keep_normal_commit(self):
        for text in (
            "project:\n  evidence_format: 2.0.0\nsubproblems: {}\n",
            "project:\n  evidence_format: '2.0.0'\n  note: '[literal # text]'\nsubproblems: {}\n",
            "\ufeffproject:\r\n  evidence_format: \"2.0.0\"\r\ncapabilities: {}\r\nitems: []\r\n",
        ):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / TX.STATE_RELATIVE_PATH
                path.parent.mkdir()
                path.write_bytes(text.encode("utf-8"))
                state = TX.require_current_project(root)
                self.assertEqual(tree_bytes(root), {"state": ("directory",), TX.STATE_RELATIVE_PATH: ("file", text.encode("utf-8"))})
                TX.commit_project_state(root, state, expected_generation=0)
                self.assertEqual(TX.require_current_project(root)["project"]["state_generation"], 1)

    def test_staged_self_check_and_live_generation_check_keep_raw_mapping_rules(self):
        for location in ("staged", "live"):
            with self.subTest(location=location), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = root / TX.STATE_RELATIVE_PATH
                path.parent.mkdir()
                path.write_text(yaml.safe_dump(current_state()), encoding="utf-8")
                (root / TX.LOCK_RELATIVE_PATH).write_bytes(b"\0")
                expected = tree_bytes(root)

                def inject(point):
                    if point != "after_stage":
                        return
                    target = next(path.parent.glob(".project_state.yaml.txn-*.stage")) if location == "staged" else path
                    raw = target.read_bytes() + b"\nsubproblems: {Q1: {artifact_hashes: {model: null}}}\n"
                    target.write_bytes(raw)
                    if location == "live":
                        expected[TX.STATE_RELATIVE_PATH] = ("file", raw)

                with self.assertRaisesRegex(TX.ProjectFormatError, "subproblems.*duplicate"):
                    TX.commit_project_state(root, current_state(), expected_generation=0, failure_hook=inject)
                self.assertEqual(tree_bytes(root), expected)

    def test_current_paper_writers_reject_retired_records_and_wrong_selection_before_recovery(self):
        import audit_latex_project as audit
        import latex_delivery as delivery
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            original = prepare(root)
            main = root / "final_latex/main.tex"
            main.with_name("other.tex").write_bytes(main.read_bytes())
            for suffix in (".pdf", ".log", ".fls"):
                main.with_suffix(suffix).write_bytes(b"existing current evidence")
            for name in ("latex_audit_report.yaml", "compile_report.yaml"):
                (main.parent / name).write_bytes(b"existing proof bytes")
            current = original["paper_framework"]["claim_consumption_policy"]
            retired = (
                ("1.0.0", "observe"), ("1.1.0", "propagate"),
                ("1.2.0", "enforce_latex_text"),
                ("1.3.0", "enforce_latex_text_and_figure_chain"),
                ("1.4.0", "enforce_latex_text_and_figure_chain"),
                ("1.5.0", "enforce_selected_paper_claim_chain"),
            )
            cases = [(version, {**current, "protocol_version": version, "mode": mode})
                     for version, mode in retired]
            cases.extend((f"mode-{mode}", {**current, "mode": mode})
                         for mode in (None, "observe", "propagate", "enforce_latex_text",
                                      "enforce_latex_text_and_figure_chain", "enforce_selected_paper_claim_chain"))
            cases.extend([
                ("missing", None), ("null", None), ("partial", {}),
                ("unknown", {**current, "protocol_version": "9.0.0"}),
                ("other-main", {**current, "paper_source": {
                    "format": "latex", "entrypoint": "final_latex/other.tex"}}),
                ("other-carrier", {**current, "paper_source": {
                    "format": "docx", "entrypoint": "draft_docx/paper.docx"}}),
            ])
            for label, policy in cases:
                state = deepcopy(original)
                if label == "missing":
                    state["paper_framework"].pop("claim_consumption_policy")
                else:
                    state["paper_framework"]["claim_consumption_policy"] = policy
                (root / TX.STATE_RELATIVE_PATH).write_text(
                    yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
                before = tree_bytes(root)
                operations = (
                    ("audit", lambda: audit.write_audit_report(main_file=main, findings=[])),
                    ("compile", lambda: delivery.write_compile_report(
                        project=main.parent, main=main, profile="cumcm", engine="xelatex",
                        bibliography="biber", sequence=["xelatex", "biber", "xelatex", "xelatex"])),
                )
                with patch.object(TX, "_check_recovery_identity") as recovery:
                    for writer, operation in operations:
                        with self.subTest(policy=label, writer=writer):
                            with self.assertRaises(TX.ProjectFormatError):
                                operation()
                            self.assertEqual(tree_bytes(root), before)
                    recovery.assert_not_called()

    def test_current_business_failures_can_persist_audit_and_compile_diagnostics(self):
        import audit_latex_project as audit
        import latex_delivery as delivery
        import render_paper as render
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            prepare(root)
            main = root / "final_latex/main.tex"
            render.prepare_profile_files(main.parent, "cumcm")
            report = audit.write_audit_report(main_file=main,
                findings=[audit.Finding("blocking", "synthetic_content_issue", "Review this content")],
                framework_path=root / TX.FRAMEWORK_RELATIVE_PATH)
            self.assertEqual(report["audit_schema_version"], "2.0.0")
            self.assertEqual(report["claim_figure_gate"]["status"], "passed", report)
            self.assertEqual(report["status"], "failed")
            self.assertTrue((main.parent / "latex_audit_report.yaml").is_file())
            main.with_suffix(".pdf").write_bytes(b"synthetic PDF for failed compile diagnostic")
            profile = delivery.current_profile_config("cumcm")
            compiled = delivery.write_compile_report(project=main.parent, main=main, profile="cumcm",
                engine="xelatex", bibliography="biber", sequence=profile["sequence"], profile_config=profile)
            self.assertEqual(compiled["report_schema_version"], "5.0.0")
            self.assertEqual(compiled["status"], "failed")
            self.assertTrue(any("latex_audit_report未通过" in issue for issue in compiled["audit_issues"]), compiled)
            self.assertTrue((main.parent / "compile_report.yaml").is_file())

    def test_latex_writers_bind_main_to_working_directory_before_any_write(self):
        import audit_latex_project as audit
        import latex_delivery as delivery
        import render_paper as render
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            outer = Path(temporary).resolve()
            current = outer / "current"
            prepare(current)
            main = current / "final_latex/main.tex"
            main.with_suffix(".fls").write_bytes(b"current source recorder")
            old = outer / "old"
            final = old / "final_latex"
            final.mkdir(parents=True)
            (old / "state").mkdir()
            (old / TX.STATE_RELATIVE_PATH).write_text("project:\n  evidence_format: 1.0.0\n")
            (old / TX.FRAMEWORK_RELATIVE_PATH).write_text("old framework", encoding="utf-8")
            (old / TX.JOURNAL_RELATIVE_PATH).write_bytes(b"pending old transaction")
            for suffix in (".pdf", ".log", ".fls"):
                (final / ("main" + suffix)).write_bytes(b"old target evidence")
            profile = render.load_profiles()["cumcm"]
            before = tree_bytes(outer)
            with self.assertRaisesRegex(SystemExit, "evidence_format=2.0.0"):
                render.resolve_main(final, str(main))
            self.assertEqual(tree_bytes(outer), before)
            operations = (
                lambda: render.compile_project(final, main, profile, None, None, None),
                lambda: render.create_audit_attestation(final, main, template_smoke=False),
                lambda: delivery.write_compile_report(project=final, main=main, profile="cumcm",
                    engine="xelatex", bibliography="biber", sequence=profile["sequence"]),
                lambda: audit.write_audit_report(main_file=main, findings=[],
                    report_path=final / "custom.yaml"),
            )
            with patch.object(render, "run") as compiler:
                for operation in operations:
                    with self.assertRaises(TX.ProjectFormatError):
                        operation()
                    self.assertEqual(tree_bytes(outer), before)
                with patch.object(sys, "argv", ["render_paper.py", str(final), "--main", str(main),
                                               "--profile", "cumcm", "--clean"]):
                    with self.assertRaises(SystemExit):
                        render.main()
                with patch.object(sys, "argv", ["audit_latex_project.py", str(main),
                                               "--report", str(final / "custom.yaml")]):
                    with self.assertRaises(SystemExit):
                        audit.main()
                compiler.assert_not_called()
            self.assertEqual(tree_bytes(outer), before)
            previous = Path.cwd()
            try:
                os.chdir(outer)
                for project, source in (
                    (main.parent, main),
                    (Path("current/final_latex"), Path("current/final_latex/main.tex")),
                ):
                    delivery.require_latex_working_directory(project, source)
                    self.assertEqual(render.resolve_main(project, main.name).resolve(), main)
                    self.assertEqual(render.resolve_main(project, str(main)).resolve(), main)
            finally:
                os.chdir(previous)

    def test_custom_audit_reports_keep_diagnostic_paths_and_reject_foreign_projects(self):
        import audit_latex_project as audit
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            outer = Path(temporary).resolve()
            current = outer / "current"
            prepare(current)
            main = current / "final_latex/main.tex"
            diagnostics = outer / "diagnostics"
            diagnostics.mkdir()
            findings = [audit.Finding("blocking", "synthetic_issue", "Synthetic diagnostic")]
            previous = Path.cwd()
            try:
                os.chdir(outer)
                for target in (current / "latex_audit_report.yaml", diagnostics / "absolute.yaml",
                               Path("diagnostics/relative.yaml")):
                    report = audit.write_audit_report(main_file=main, findings=findings,
                        framework_path=current / TX.FRAMEWORK_RELATIVE_PATH, report_path=target)
                    self.assertTrue(target.is_file())
                    self.assertEqual(report["status"], "failed")
                    target.write_text("previous diagnostic", encoding="utf-8")
                    audit.write_audit_report(main_file=main, findings=findings, report_path=target)
                    self.assertEqual(yaml.safe_load(target.read_text(encoding="utf-8"))["status"], "failed")
            finally:
                os.chdir(previous)
            for label, relative, content in (
                ("current", TX.STATE_RELATIVE_PATH, "project:\n  evidence_format: 2.0.0\n"),
                ("old", TX.STATE_RELATIVE_PATH, "project:\n  evidence_format: 1.0.0\n"),
                ("unknown", TX.STATE_RELATIVE_PATH, "project: {}\n"),
                ("framework", TX.FRAMEWORK_RELATIVE_PATH, "existing framework"),
                ("journal", TX.JOURNAL_RELATIVE_PATH, "pending transaction"),
                ("sync", "sync_report.yaml", "existing sync report"),
            ):
                with self.subTest(target=label):
                    foreign = outer / f"foreign-{label}"
                    marker = foreign / relative
                    marker.parent.mkdir(parents=True, exist_ok=True)
                    marker.write_text(content, encoding="utf-8")
                    target = foreign / "diagnostic.yaml"
                    before = tree_bytes(outer)
                    with self.assertRaisesRegex(TX.ProjectFormatError, "另一个项目"):
                        audit.write_audit_report(main_file=main, findings=findings, report_path=target)
                    self.assertEqual(tree_bytes(outer), before)

    def test_custom_audit_report_cannot_overwrite_project_governance_files(self):
        import audit_latex_project as audit
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            prepare(root)
            main = root / "final_latex/main.tex"
            for relative in (TX.JOURNAL_RELATIVE_PATH, TX.LOCK_RELATIVE_PATH, "sync_report.yaml"):
                (root / relative).write_bytes(b"existing governance evidence")
            before = tree_bytes(root)
            for relative in (*TX.PROJECT_MARKER_PATHS, TX.LOCK_RELATIVE_PATH):
                with self.subTest(target=relative), self.assertRaisesRegex(TX.ProjectFormatError, "治理文件"):
                    audit.write_audit_report(main_file=main, findings=[], report_path=root / relative)
                self.assertEqual(tree_bytes(root), before)

    def test_latex_fixed_outputs_reject_links_before_any_write(self):
        import audit_latex_project as audit
        import latex_delivery as delivery
        import render_paper as render
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            outer = Path(temporary).resolve()
            current = outer / "current"
            prepare(current)
            main = current / "final_latex/main.tex"
            main.with_suffix(".pdf").write_bytes(b"existing PDF")
            main.with_suffix(".fls").write_bytes(b"existing recorder")
            external = outer / "external"
            external.mkdir()
            profile = render.load_profiles()["cumcm"]
            targets = (
                ("latex_audit_report.yaml", b"existing external audit", "审计报告",
                 lambda: audit.write_audit_report(main_file=main, findings=[])),
                ("compile_report.yaml", b"existing external report", "编译报告",
                 lambda: delivery.write_compile_report(project=main.parent, main=main, profile="cumcm",
                    engine="xelatex", bibliography="biber", sequence=profile["sequence"])),
                ("cumcmthesis.cls", render.CUMCM_CLASS_SOURCE.read_bytes(), "模板类文件",
                 lambda: render.prepare_profile_files(main.parent, "cumcm")),
                ("main.pdf", b"existing external PDF", "编译产物",
                 lambda: render.compile_project(main.parent, main, profile, None, None, None)),
            )
            with patch.object(render, "run") as compiler:
                for name, content, label, operation in targets:
                    with self.subTest(output=name):
                        target = external / name
                        target.write_bytes(content)
                        link = main.parent / name
                        link.unlink(missing_ok=True)
                        try:
                            link.symlink_to(target)
                        except OSError as exc:
                            self.skipTest(f"file symlink unavailable: {exc}")
                        before = tree_bytes(outer)
                        with self.assertRaisesRegex(TX.ProjectFormatError, label):
                            operation()
                        if name in {"latex_audit_report.yaml", "compile_report.yaml", "main.pdf"}:
                            with patch.object(sys, "argv", ["render_paper.py", str(main.parent),
                                                           "--profile", "cumcm", "--clean"]):
                                with self.assertRaisesRegex(SystemExit, label):
                                    render.main()
                        self.assertEqual(tree_bytes(outer), before)
                        link.unlink()
                compiler.assert_not_called()

    def test_cumcm_class_materializes_and_patches_ordinary_file(self):
        import render_paper as render
        from prepare_cumcm_class import FALLBACK_FONT_BLOCK, ORIGINAL_FONT_BLOCK
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            prepare(root)
            project = root / "final_latex"
            class_file = project / "cumcmthesis.cls"
            self.assertFalse(class_file.exists())
            render.prepare_profile_files(project, "cumcm")
            expected = render.CUMCM_CLASS_SOURCE.read_text(encoding="utf-8").replace(
                ORIGINAL_FONT_BLOCK, FALLBACK_FONT_BLOCK, 1)
            self.assertEqual(class_file.read_text(encoding="utf-8"), expected)
            before = tree_bytes(root)
            render.prepare_profile_files(project, "cumcm")
            self.assertEqual(tree_bytes(root), before)

    def test_paper_writers_check_prepared_state_copies_without_recovering(self):
        import audit_latex_project as audit
        import latex_delivery as delivery
        from tests.production_latex_fixture import prepare

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state = prepare(root)
            main = root / "final_latex/main.tex"
            main.with_suffix(".pdf").write_bytes(b"synthetic PDF unit fixture")
            (root / "companion.txt").write_bytes(b"old companion")

            def interrupt(point):
                if point == "after_journal_prepared":
                    raise RuntimeError("prepared")

            with self.assertRaisesRegex(RuntimeError, "prepared"):
                TX.commit_project_state(root, deepcopy(state), expected_generation=TX.state_generation(state),
                    writes_before_state=[("companion.txt", "new companion")], failure_hook=interrupt)
            (root / TX.LOCK_RELATIVE_PATH).unlink()
            before = tree_bytes(root)
            delivery.require_paper_write(main, report_path=main.parent / "latex_audit_report.yaml")
            self.assertEqual(tree_bytes(root), before)
            journal_path = root / TX.JOURNAL_RELATIVE_PATH
            journal_bytes = journal_path.read_bytes()
            journal = yaml.safe_load(journal_bytes)
            entry = next(row for row in journal["entries"] if row["path"] == TX.STATE_RELATIVE_PATH)
            operations = (
                ("audit", lambda: audit.write_audit_report(main_file=main, findings=[])),
                ("compile", lambda: delivery.write_compile_report(project=main.parent, main=main,
                    profile="cumcm", engine="xelatex", bibliography="biber", sequence=["xelatex"])),
            )
            for copy in ("staged", "backup"):
                target = root / entry[copy]
                original = target.read_bytes()
                for source in (
                    "project:\n  evidence_format: 1.4.0\n",
                    "project:\n  evidence_format: 1.4.0\n  'evidence_format': 2.0.0\n",
                    "project:\n  evidence_format: 9.0.0\n",
                    "project:\n  evidence_format: 2.0.0\nsubproblems: {Q1: {artifact_hashes: {model: null}, 'artifact_hashes': {}}}\n",
                ):
                    target.write_text(source, encoding="utf-8")
                    entry["new_sha256" if copy == "staged" else "old_sha256"] = TX.sha256_file(target)
                    journal_path.write_text(yaml.safe_dump(journal), encoding="utf-8")
                    before = tree_bytes(root)
                    for writer, operation in operations:
                        with self.subTest(copy=copy, source=source, writer=writer):
                            with self.assertRaises(TX.ProjectFormatError):
                                operation()
                            self.assertEqual(tree_bytes(root), before)
                target.write_bytes(original)
                journal_path.write_bytes(journal_bytes)
                journal = yaml.safe_load(journal_bytes)
                entry = next(row for row in journal["entries"] if row["path"] == TX.STATE_RELATIVE_PATH)

    def test_candidate_cannot_remove_current_format_before_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / TX.STATE_RELATIVE_PATH
            path.parent.mkdir()
            path.write_text(yaml.safe_dump(current_state()), encoding="utf-8")
            before = tree_bytes(root)
            for project in ({}, {"evidence_format": "1.0.0"}, {"evidence_format": "9.0.0"}):
                with self.subTest(project=project), self.assertRaises(TX.ProjectFormatError):
                    TX.commit_project_state(root, {"project": project}, expected_generation=0)
                self.assertEqual(tree_bytes(root), before)

    def test_pending_state_copies_are_checked_before_recovery_or_lock(self):
        sources = (
            "project:\n  evidence_format: 1.4.0\n  evidence_format: 2.0.0\n",
            "project:\n  evidence_format: 2.0.0\nsubproblems: {Q1: {classification: {capabilities: {}}}, 'Q1': {}}\n",
        )
        for copy, source in ((copy, source) for copy in ("live", "staged", "backup") for source in sources):
            with self.subTest(copy=copy, source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / TX.STATE_RELATIVE_PATH
                path.parent.mkdir()
                state = current_state()
                path.write_text(yaml.safe_dump(state), encoding="utf-8")
                (root / "companion.txt").write_text("old", encoding="utf-8")

                def interrupt(point):
                    if point == "after_journal_prepared":
                        raise RuntimeError("prepared")

                with self.assertRaisesRegex(RuntimeError, "prepared"):
                    TX.commit_project_state(root, deepcopy(state), expected_generation=0,
                        writes_before_state=[("companion.txt", "new")], failure_hook=interrupt)
                journal_path = root / TX.JOURNAL_RELATIVE_PATH
                journal = yaml.safe_load(journal_path.read_bytes())
                entry = next(row for row in journal["entries"] if row["path"] == TX.STATE_RELATIVE_PATH)
                target = path if copy == "live" else root / entry[copy]
                target.write_text(source, encoding="utf-8")
                if copy != "live":
                    entry["new_sha256" if copy == "staged" else "old_sha256"] = TX.sha256_file(target)
                    journal_path.write_text(yaml.safe_dump(journal), encoding="utf-8")
                (root / TX.LOCK_RELATIVE_PATH).unlink()
                before = tree_bytes(root)
                for operation in (TX.load_state_for_update, TX.recover_project_transaction):
                    with self.assertRaises(TX.ProjectFormatError):
                        operation(root)
                    self.assertEqual(tree_bytes(root), before)


if __name__ == "__main__":
    unittest.main()
