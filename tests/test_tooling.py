import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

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
        self.assertEqual(set(payload["profiles"]), {"cumcm"})
        shared = payload["profiles"]["cumcm"]
        self.assertTrue((ROOT / shared["template_directory"] / shared["template_main"]).is_file())
        self.assertEqual(shared["sequence"], ["xelatex", "biber", "xelatex", "xelatex"])

    def test_current_profile_checks_the_class_and_its_bibliography(self):
        renderer = load_module("render_paper", ROOT / "scripts/render_paper.py")
        profiles = renderer.load_profiles()
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            main = project / "main.tex"
            main.write_text(r"\documentclass{cumcmthesis}\input{preamble}", encoding="utf-8")
            (project / "preamble.tex").write_text(r"\usepackage[backend=biber]{biblatex}", encoding="utf-8")
            self.assertEqual(renderer.infer_profile(main, profiles), "cumcm")
            with self.assertRaisesRegex(SystemExit, "bibliography|biblatex"):
                renderer.validate_toolchain(renderer.detect_tex_requirements(main), "cumcm", "xelatex", "none")
            main.write_text(r"\documentclass{article}", encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "cumcmthesis"):
                renderer.infer_profile(main, profiles)
            default = project / profiles["cumcm"]["template_main"]
            default.write_text(r"\documentclass{cumcmthesis}", encoding="utf-8")
            self.assertEqual(renderer.resolve_main(project, None, profiles["cumcm"]), default)
            self.assertEqual(renderer.resolve_main(project, "main.tex", profiles["cumcm"]), main)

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

    def test_framework_validator_rejects_stale_written_summary(self):
        module = load_module("validate_model_paper_framework_stale", ROOT / "scripts/validate_model_paper_framework.py")
        text = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        state = {
            "paper_framework": {"sync_status": "stale"},
            "subproblems": {
                "Q1": {
                    "status": "written",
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

    def test_framework_version_cannot_downgrade_state_or_explicit_body_checks(self):
        module = load_module("framework_current_version", ROOT / "scripts/validate_model_paper_framework.py")
        plain = "# 模型论文框架\n只保留当前有效版本\n## 当前有效口径\n## 各问模型与结果\n## 图表证据链\n## 待办与缺口\n"
        current = plain.replace("## 当前有效口径\n", "## 当前有效口径\n### Terminology Registry\n### Numeric Profile\n")
        version = "v0.8-project-memory"
        state = {"paper_framework": {"mode": "compact", "version": version, "sync_status": "current"},
                 "subproblems": {}}
        self.assertEqual(module.validate_framework_text(plain), [])
        self.assertEqual(module.validate_framework_text(current, state=state), [])
        self.assertTrue(any("Terminology Registry" in issue
                            for issue in module.validate_framework_text(plain, state=state)))
        for retired in ("1", "v0.8", "v0.8-other", "v99"):
            with self.subTest(version=retired):
                body = current + f"\n- 框架版本：`{retired}`\n"
                for context in (None, state):
                    issues = module.validate_framework_text(body, state=context)
                    self.assertTrue(any("框架版本" in issue and version in issue for issue in issues), issues)
                old_state = {"paper_framework": {**state["paper_framework"], "version": retired}, "subproblems": {}}
                issues = module.validate_framework_text(current + f"\n- 框架版本：`{version}`\n", state=old_state)
                self.assertTrue(any("paper_framework.version" in issue for issue in issues), issues)

    def test_raw_state_duplicates_are_rejected_by_custom_state_framework_and_early_cli(self):
        state_module = load_module("raw_custom_state_validator", ROOT / "scripts/validate_project_state.py")
        framework_module = load_module("raw_framework_validator", ROOT / "scripts/validate_model_paper_framework.py")
        cases = (
            ("subproblems.Q1.classification", "subproblems:\n  Q1:\n    classification: {capabilities: {}}\n    classification: {}\n"),
            ("paper_framework.version", "paper_framework:\n  version: '1'\n  version: v0.8-project-memory\n"),
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            state_path = root / "custom-state.yaml"
            framework_path = root / "模型论文框架.md"
            framework_path.write_text("# 模型论文框架\n", encoding="utf-8")
            absent = root / "not-created.md"
            original_read = Path.read_text
            for field, declaration in cases:
                with self.subTest(field=field):
                    state_path.write_text("project:\n  current_phase: problem_analysis\n" + declaration, encoding="utf-8")
                    before = {path.name: path.read_bytes() for path in root.iterdir()}
                    reads = []
                    def observe(path, *args, **kwargs):
                        if path == state_path:
                            reads.append(path)
                        return original_read(path, *args, **kwargs)
                    with patch.object(Path, "read_text", observe):
                        issues = state_module.validate_state_file(state_path, project_root=root)
                        self.assertTrue(any(field in issue and "duplicate" in issue for issue in issues), issues)
                        self.assertEqual(reads, [state_path])
                        reads.clear()
                        issues = framework_module.validate_framework_file(framework_path, state_path=state_path)
                        self.assertTrue(any(field in issue and "duplicate" in issue for issue in issues), issues)
                        self.assertEqual(reads, [state_path])
                        reads.clear()
                        output = io.StringIO()
                        with patch.object(sys, "argv", ["framework", str(absent), "--state", str(state_path)]), redirect_stdout(output):
                            self.assertEqual(framework_module.main(), 1)
                        self.assertEqual(reads, [state_path])
                    self.assertIn(field, output.getvalue())
                    self.assertNotIn("NOT REQUIRED YET", output.getvalue())
                    self.assertEqual({path.name: path.read_bytes() for path in root.iterdir()}, before)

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
        for authority in ("modules/04_figure_evidence.md", "templates/figure/chart_selection.md"):
            self.assertIn(authority, plotting)
            self.assertTrue((ROOT / authority).is_file())
        self.assertIn("connectPoints = false", code)
        self.assertIn('if connectPoints, lineStyle = "-"; end', code)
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
