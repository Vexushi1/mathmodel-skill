"""Exercise the shared project creator with actual section sources and project facts."""
from pathlib import Path
import json
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from audit_latex_project import discover_tex_graph, flatten_tex
from instantiate_latex_project import instantiate
from resolve_runtime import resolve_runtime


class SharedLatexProjectTests(unittest.TestCase):
    def test_contest_language_and_edition_are_independent_of_the_class(self):
        for contest, edition, expected_language, national in (
            ("CUMCM", "2026", "zh-CN", True), ("CUMCM", None, "zh-CN", False),
            ("MCM", "2026", "en", False), ("美赛", None, "en", False),
            ("MCM/ICM", None, "en", False), ("电工杯", "2026", "zh-CN", False),
            ("认证杯", None, "zh-CN", False), ("Example Contest", None, "zh-CN", False),
            (None, None, "zh-CN", False),
        ):
            with self.subTest(contest=contest, edition=edition), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve() / "draft"
                report = instantiate(root, competition=contest, edition=edition, template_smoke=True)
                self.assertEqual(report["competition"], contest)
                self.assertEqual(report["language"], expected_language)
                self.assertEqual(report["edition_rules_verified"], national)
                self.assertEqual(report["status"], "draft")
                line = (root / "config/metadata.tex").read_text(encoding="utf-8").splitlines()[0]
                recorded = json.loads(line.removeprefix("% Paper context: "))
                self.assertEqual((recorded["competition"], recorded["edition"], recorded["language"]),
                                 (contest, edition, expected_language))
                main = Path(report["main"])
                graph, issues = discover_tex_graph(main)
                self.assertEqual(issues, [])
                active = {p.relative_to(main.parent).as_posix() for p in graph}
                self.assertIn("frontmatter/abstract.tex", active)
                self.assertIn("sections/06_question1.tex", active)
                self.assertEqual("sections/10_ai_tool_statement.tex" in active, national)
                self.assertEqual("appendices/appendices.tex" in active, national)
                self.assertIn(r"\documentclass[withoutpreface]{cumcmthesis}", main.read_text(encoding="utf-8"))
                source = ROOT / report["directory"]
                for relative in ("frontmatter/abstract.tex", "sections/06_question1.tex", "references.bib"):
                    self.assertEqual((root / relative).read_bytes(), (source / relative).read_bytes())
                if expected_language == "en":
                    question = root / "sections/06_question1.tex"
                    question.write_text(r"\section{Demand forecast}Peak demand reaches 20 MW.", encoding="utf-8")
                    assembled = flatten_tex(main, graph)
                    self.assertIn("Peak demand reaches 20 MW.", assembled)
                    self.assertIn(r"\renewcommand{\figurename}{Figure}", assembled)

    def test_real_project_state_prevents_relabeling_and_preserves_existing_work(self):
        from tests.test_current_project_writes import tree_bytes

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "state").mkdir()
            state = project / "state/project_state.yaml"
            state.write_text(yaml.safe_dump({"project": {"competition": "MCM", "competition_edition": "2025",
                                                        "evidence_format": "2.0.0"}}))
            original = state.read_bytes()
            draft = project / "final_latex"
            with self.assertRaisesRegex(ValueError, "competition differs"):
                instantiate(draft, competition="CUMCM")
            with self.assertRaisesRegex(ValueError, "edition differs"):
                instantiate(draft, edition="2026")
            self.assertFalse(draft.exists())
            report = instantiate(draft, appendix=True)
            self.assertEqual((report["competition"], report["edition"], report["language"]), ("MCM", "2025", "en"))
            self.assertTrue(report["appendix_active"])
            self.assertIn("Appendix", (draft / "appendices/appendices.tex").read_text())
            main = Path(report["main"])
            main.write_text("\\input{sections/06_question1}\n", encoding="utf-8")
            (draft / "sections/06_question1.tex").write_text(
                "\\section{Verified model}\\label{sec:model}\n"
                "Existing result: $x=4$. See \\ref{fig:mechanism} and \\cite{source}.\n"
                "\\includegraphics{figures/mechanism.svg}\\label{fig:mechanism}\n",
                encoding="utf-8",
            )
            (draft / "figures").mkdir()
            (draft / "figures/mechanism.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0L1 1"/></svg>\n',
                encoding="utf-8",
            )
            (draft / "references.bib").write_text(
                "@article{source, title={Existing source}, year={2025}}\n", encoding="utf-8",
            )
            before = tree_bytes(project)
            with self.assertRaisesRegex(ValueError, "already exists"):
                instantiate(draft)
            self.assertEqual(tree_bytes(project), before)
            self.assertEqual(state.read_bytes(), original)

            partial = project / "partial_latex"
            (partial / "sections").mkdir(parents=True)
            (partial / "sections/question_one.tex").write_text(
                "\\section{Existing chapter}The accepted value is $x=4$.\n", encoding="utf-8",
            )
            self.assertFalse((partial / main.name).exists())
            before = tree_bytes(project)
            with self.assertRaisesRegex(ValueError, "already exists"):
                instantiate(partial)
            self.assertEqual(tree_bytes(project), before)

    def test_missing_or_old_project_cannot_create_a_formal_draft_or_use_smoke(self):
        from project_transaction import ProjectFormatError
        from tests.test_current_project_writes import tree_bytes

        for source in (None, "project:\n  evidence_format: 1.0.0\n",
                       "project:\n  evidence_format: 2.0.0\n  evidence_format: 1.0.0\n"):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                if source is not None:
                    (root / "state").mkdir()
                    (root / "state/project_state.yaml").write_text(source, encoding="utf-8")
                before = tree_bytes(root)
                with self.assertRaises(ProjectFormatError):
                    instantiate(root / "final_latex", competition="CUMCM")
                self.assertEqual(tree_bytes(root), before)
                if source is not None:
                    with self.assertRaises(ProjectFormatError):
                        instantiate(root / "final_latex", competition="CUMCM", template_smoke=True)
                    self.assertEqual(tree_bytes(root), before)

    def test_resolver_binds_year_to_the_actual_competition_in_project_state(self):
        from test_sync_project import write_state

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            write_state(project, phase="model_design")
            state = project / "state/project_state.yaml"
            payload = yaml.safe_load(state.read_bytes())
            payload["project"].update(competition="CUMCM", competition_edition="2026")
            state.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
            alias = resolve_runtime("latex", competition="国赛", project_root=project, question="Q1")
            self.assertEqual(alias["paper_template"]["edition"], "2026")
            self.assertTrue(alias["paper_template"]["edition_rules_verified"])
            conflicting = resolve_runtime("latex", competition="MCM", project_root=project, question="Q1")
            self.assertIsNone(conflicting["paper_template"]["edition"])
            self.assertFalse(conflicting["paper_template"]["edition_rules_verified"])
            self.assertTrue(any("differs from project state" in item
                                for item in conflicting["assurance"]["context"]["conflicts"]))

    def test_word_only_and_nonwriting_routes_do_not_select_a_latex_paper(self):
        for intent, request in (("docx", None), ("review", "只审查 Word 论文，不修改任何文件"),
                                ("figures", None), ("new_problem_design", None)):
            with self.subTest(intent=intent):
                plan = resolve_runtime(intent, request=request, competition="CUMCM")
                self.assertNotIn("paper_template", plan)
                self.assertNotIn("writing_runtime", plan)
