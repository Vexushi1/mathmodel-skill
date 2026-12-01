import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    parent = str(path.parent)
    added = parent not in sys.path
    if added:
        sys.path.insert(0, parent)
    try:
        sys.modules[name] = module
        spec.loader.exec_module(module)
    finally:
        if added:
            sys.path.remove(parent)
    return module


class TestTooling(unittest.TestCase):
    def test_compile_profiles_are_complete_and_entry_driven(self):
        payload = yaml.safe_load((ROOT / "core/compile_profiles.yaml").read_text(encoding="utf-8"))
        for name in ("cumcm", "mcm_icm", "diangong"):
            profile = payload["profiles"][name]
            self.assertTrue(profile["sequence"])
            self.assertIn(profile["engine"], {"xelatex", "pdflatex", "lualatex"})
            self.assertTrue(profile["project_main"])
        shipped = {name for name, profile in payload["profiles"].items() if "template_directory" in profile}
        self.assertEqual(shipped, {"cumcm"})
        shared = payload["profiles"]["cumcm"]
        self.assertTrue((ROOT / shared["template_directory"] / shared["template_main"]).is_file())
        self.assertEqual(shared["sequence"], ["xelatex", "biber", "xelatex", "xelatex"])
        self.assertEqual(payload["profiles"]["mcm_icm"]["sequence"],
                         ["pdflatex", "bibtex", "pdflatex", "pdflatex"])
        self.assertEqual(payload["profiles"]["diangong"]["sequence"], shared["sequence"])

    def test_actual_source_selects_shared_profile_or_validates_external_toolchain(self):
        module = load_module("render_paper", ROOT / "scripts/render_paper.py")
        profiles = module.load_profiles()
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "mcm"
            project.mkdir()
            main = project / "hsk_main.tex"
            preamble = project / "preamble.tex"
            main.write_text(r"\documentclass{cumcmthesis}\input{preamble}", encoding="utf-8")
            preamble.write_text(r"\usepackage[backend=biber]{biblatex}", encoding="utf-8")
            self.assertEqual(module.infer_profile(main, profiles), "cumcm")
            requirements = module.detect_tex_requirements(main)
            for alias in ("MCM", "电工杯"):
                name = module.resolve_profile_name(alias, profiles)
                config = profiles[name]
                with self.assertRaisesRegex(SystemExit, "cumcmthesis"):
                    module.validate_toolchain(requirements, name, config["engine"], config["bibliography"])

            for alias, klass, bib, engine, backend in (
                ("MCM", "article", r"\bibliography{references}", "pdflatex", "bibtex"),
                ("电工杯", "ctexart", r"\usepackage[backend=biber]{biblatex}", "xelatex", "biber"),
            ):
                with self.subTest(alias=alias):
                    main.write_text(r"\documentclass{" + klass + r"}\input{preamble}", encoding="utf-8")
                    preamble.write_text(bib, encoding="utf-8")
                    name = module.resolve_profile_name(alias, profiles)
                    requirements = module.detect_tex_requirements(main)
                    module.validate_toolchain(requirements, name, engine, backend)
                    with self.assertRaisesRegex(SystemExit, "bibliography|biblatex"):
                        module.validate_toolchain(requirements, name, engine, "none")
            with self.assertRaisesRegex(SystemExit, "Unicode/CJK"):
                module.validate_toolchain(requirements, "diangong", "pdflatex", "biber")

    def test_competition_profiles_separate_stable_and_edition_rules(self):
        payload = yaml.safe_load((ROOT / "config/competition_profiles.yaml").read_text(encoding="utf-8"))
        required = set(payload["edition_rule_contract"]["required_fields"])
        for profile in payload["profiles"].values():
            self.assertIn("stable", profile)
            self.assertTrue(required.issubset(profile["edition_rules"]))
            self.assertIn(
                profile["edition_rules"]["verification_status"],
                payload["edition_rule_contract"]["verification_status"],
            )

    def test_packager_excludes_multisuffix_latex_files(self):
        module = load_module("hsk_pack_submission", ROOT / "scripts/hsk_pack_submission.py")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "package.zip"
            for name in ("main.synctex.gz", "main.run.xml", "main.bcf", "main.pdf"):
                (root / name).write_text("x", encoding="utf-8")
            self.assertTrue(module.should_exclude(root / "main.synctex.gz", root, output))
            self.assertTrue(module.should_exclude(root / "main.run.xml", root, output))
            self.assertTrue(module.should_exclude(root / "main.bcf", root, output))
            self.assertFalse(module.should_exclude(root / "main.pdf", root, output))

    def test_framework_validator_accepts_template_and_links_solved_summary(self):
        module = load_module("validate_model_paper_framework", ROOT / "scripts/validate_model_paper_framework.py")
        template = ROOT / "templates/model/model_paper_framework.md"
        self.assertEqual(module.validate_framework_file(template), [])
        text = template.read_text(encoding="utf-8")
        state = {
            "paper_framework": {
                "version": "v0.8-project-memory",
                "sync_status": "current",
                "terminology_registry": [{"id": "T1"}],
                "numeric_profile": [{"id": "N1"}],
                "title_claims": [{"id": "TC1"}],
                "paper_fragments": [{"id": "paper.abstract.q1"}],
            },
            "subproblems": {
                "Q1": {
                    "status": "solved",
                    "framework_section": "### Q1：__QUESTION_NAME__",
                    "result_summary_status": "current",
                    "result_summary_anchor": "#### 结果摘要",
                    "artifacts_stale": False,
                }
            },
        }
        self.assertEqual(module.validate_framework_text(text, state=state), [])

    def test_framework_validator_rejects_stale_solved_summary(self):
        module = load_module("validate_model_paper_framework_stale", ROOT / "scripts/validate_model_paper_framework.py")
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        state = {
            "paper_framework": {"sync_status": "stale"},
            "subproblems": {
                "Q1": {
                    "status": "solved",
                    "framework_section": "### Q1：__QUESTION_NAME__",
                    "result_summary_status": "stale",
                    "result_summary_anchor": "",
                    "artifacts_stale": True,
                }
            },
        }
        issues = module.validate_framework_text(text, state=state)
        self.assertTrue(any("sync_status" in issue for issue in issues), issues)
        self.assertTrue(any("result_summary_status" in issue for issue in issues), issues)

    def test_framework_validator_rejects_duplicate_real_question_scope(self):
        module = load_module("validate_model_paper_framework_duplicates", ROOT / "scripts/validate_model_paper_framework.py")
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        issues = module.validate_framework_text(text + "\n### Q1：second current model\n")
        self.assertTrue(any("Q1" in issue and "duplicate" in issue for issue in issues), issues)

    def test_framework_validator_accepts_fenced_question_heading_examples(self):
        module = load_module("validate_model_paper_framework_fences", ROOT / "scripts/validate_model_paper_framework.py")
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        for opening, closing in (("```markdown", "```"), ("~~~~text", "~~~~")):
            with self.subTest(opening=opening):
                example = f"\n{opening}\n### Q1：documentation example\n### Q2:example\n{closing}\n"
                self.assertEqual(module.validate_framework_text(text + example), [])

    def test_manifest_digest_normalizes_text_line_endings(self):
        module = load_module("generate_indexes", ROOT / "scripts/generate_indexes.py")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.txt"
            path.write_bytes(b"alpha\r\nbeta\r\n")
            crlf_digest = module.digest_file(path)
            path.write_bytes(b"alpha\nbeta\n")
            self.assertEqual(crlf_digest, module.digest_file(path))
        active = {path.as_posix() for path in module.iter_files()}
        self.assertIn("legacy/README.md", active)
        self.assertFalse(any(path.startswith("legacy/") and path != "legacy/README.md" for path in active))
        self.assertFalse(module.is_active_path(Path(".tmp_unittest.log")))

    def test_render_paper_refuses_ambiguous_profile_and_uses_profile_main(self):
        module = load_module("render_paper", ROOT / "scripts/render_paper.py")
        profiles = module.load_profiles()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            main = root / "main.tex"
            main.write_text("\\documentclass{article}\n\\begin{document}\ntest\n\\end{document}\n", encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "cannot safely infer"):
                module.infer_profile(main, profiles)
            hsk = root / "hsk_main.tex"
            hsk.write_text(main.read_text(encoding="utf-8"), encoding="utf-8")
            self.assertEqual(module.resolve_main(root, None, profiles["cumcm"]), main)

    def test_review_scorer_uses_active_weights(self):
        module = load_module("score_submission", ROOT / "scripts/score_submission.py")
        config = json.loads((ROOT / "config/review_weights.json").read_text(encoding="utf-8"))
        report = {"scores": {name: 80 for name in config["dimensions"]}, "hard_fail": []}
        result = module.score_submission(config, report)
        self.assertEqual(result["total"], 80.0)
        self.assertNotIn("review_status", result)
        self.assertIn("verified_official_rule_violation", config["hard_fail"])
        report["hard_fail"] = ["latex_compile_failure"]
        self.assertEqual(module.score_submission(config, report)["status"], "reject_or_major_rework")

    def test_cumcm_font_patch_is_narrow_and_idempotent(self):
        module = load_module("prepare_cumcm_class", ROOT / "scripts/prepare_cumcm_class.py")
        source = ROOT / "templates/latex/cumcm/cumcmthesis/cumcmthesis.cls"
        original = source.read_text(encoding="utf-8")
        self.assertEqual(original.count(module.ORIGINAL_FONT_BLOCK), 1)
        suffix = original.split(module.ORIGINAL_FONT_BLOCK, 1)[1]
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "cumcmthesis.cls"
            shutil.copyfile(source, target)
            self.assertTrue(module.patch_cumcm_class(target))
            patched = target.read_text(encoding="utf-8")
            self.assertIn(module.FALLBACK_FONT_BLOCK, patched)
            self.assertTrue(patched.endswith(suffix))
            self.assertFalse(module.patch_cumcm_class(target))

    def test_matlab_templates_use_unique_headers_and_caption_owned_titles(self):
        plotting = (ROOT / "templates/matlab/q1_plot.m").read_text(encoding="utf-8")
        style = (ROOT / "templates/matlab/hsk_apply_scientific_style.m").read_text(encoding="utf-8")
        profile = (ROOT / "templates/matlab/hsk_publication_profile.m").read_text(encoding="utf-8")
        reader = (ROOT / "templates/matlab/hsk_read_result_workbooks.m").read_text(encoding="utf-8")
        self.assertNotIn("hsk_find_project_root", plotting)
        self.assertIn('fullfile(resultDir, "问题一求解结果.xlsx")', plotting)
        self.assertIn('fullfile(resultDir, "问题一结果深化分析.xlsx")', plotting)
        self.assertNotIn('fullfile(resultDir, "图表")', plotting)
        self.assertNotIn("EXPORT_FIGURES", plotting)
        self.assertNotIn("exportgraphics", plotting)
        self.assertIn("默认不自动导出文件", plotting)
        self.assertIn("信息效率", plotting)
        self.assertIn("readcell", plotting)
        self.assertIn("exact_header_column(headers, xHeader, sourceBook, sourceSheet)", plotting)
        self.assertIn("numel(matches) == 1", plotting)
        self.assertNotIn("兼容检查标记", plotting)
        self.assertNotIn("readtable(", plotting)
        code = "\n".join(line.split("%", 1)[0] for line in plotting.splitlines())
        self.assertNotIn("title(", code)
        self.assertNotIn("sgtitle(", code)
        self.assertIn("LaTeX/DOCX caption", plotting)
        self.assertIn("Scientific Figure Synthesis Gate", plotting)
        self.assertIn("seriesColors = zeros(0, 3)", plotting)
        self.assertIn('"Color", seriesColors(1, :)', plotting)
        self.assertIn("apply_publication_style(fig, style)", plotting)
        self.assertIn("grid(ax, gridMode)", plotting)
        self.assertIn("listfonts", style)
        self.assertIn("Noto Sans CJK SC", profile)
        self.assertIn("spec.typography.cjk_font_candidates", style)
        self.assertNotIn("ax.Title", style)
        self.assertIn("spec = hsk_publication_profile(profile)", style)
        self.assertNotIn('case "journal_balanced"', style)
        self.assertIn("高对比、中高饱和", profile)
        self.assertIn('case "journal_balanced"', profile)
        self.assertIn('case "monochrome_print"', profile)
        self.assertIn("palette.primary", profile)
        self.assertIn("结果深化分析.xlsx", reader)
        self.assertIn("books.analysis", reader)
        self.assertIn("readcell", reader)
        self.assertIn("exact_header_column(actualHeaders, spec.headers(j), context)", reader)
        self.assertIn("numel(matches) == 1", reader)
        self.assertIn("expected ~= actualColumns(j)", reader)
        self.assertNotIn("fixedColumns", reader)
        self.assertNotIn("missingColumns", reader)
        self.assertIn('fullfile(location, problemName + "求解")', reader)
        self.assertNotIn('resultDir = fullfile(location, "结果数据表", problemName)', reader)
        self.assertNotIn("books.figureDir", reader)


if __name__ == "__main__":
    unittest.main()
