from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import latex_delivery as delivery  # noqa: E402


class FigureProofFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name).resolve()
        self.latex = self.project / "final_latex"
        self.figures = self.project / "figures"
        self.latex.mkdir()
        self.figures.mkdir()
        self.main = self.latex / "main.tex"
        self.image = self.figures / "q1.png"
        self.image.write_bytes(b"image bytes")
        self.main.write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "\\begin{figure}\\includegraphics{../figures/q1.png}"
            "\\caption{Result}\\label{fig:q1}\\end{figure}\n"
            "See \\ref{fig:q1}.\\end{document}\n", encoding="utf-8")
        self.options = {"project_root": self.project,
                        "allowed_external_graphics": {"../figures/q1.png": self.image}}

    def recorder(self, *extra):
        self.main.with_suffix(".fls").write_text(
            f"PWD {self.latex}\nINPUT main.tex\n" +
            "".join(f"INPUT {item}\n" for item in extra), encoding="utf-8")


class V5SourceAndRecorderTests(FigureProofFixture):
    def test_v5_paths_hash_and_actual_image_input(self):
        self.recorder("../figures/q1.png")
        snapshot = delivery.source_bundle_snapshot(self.main, **self.options)
        self.assertEqual([item["path"] for item in snapshot["source_files"]],
                         ["figures/q1.png", "final_latex/main.tex"])
        actual = delivery.recorded_input_snapshot(self.main, **self.options)
        self.assertEqual(actual["dependency_issues"], [])
        self.assertEqual([item["path"] for item in actual["actual_input_files"]],
                         ["figures/q1.png", "final_latex/main.tex"])
        old = delivery.source_bundle_snapshot(self.main)
        self.assertEqual([item["path"] for item in old["source_files"]], ["main.tex"])
        self.image.write_bytes(b"different image bytes")
        self.assertNotEqual(snapshot["source_bundle_sha256"],
                            delivery.source_bundle_snapshot(self.main, **self.options)["source_bundle_sha256"])

    @unittest.skipUnless(os.name == "nt", "Win32 8.3 path API")
    def test_v5_windows_short_paths_preserve_source_and_recorder_identity(self):
        import ctypes
        import render_paper
        from unittest.mock import patch

        short_name = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
        short_name.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        short_name.restype = ctypes.c_uint32

        def short_path(path):
            size = short_name(str(path), None, 0)
            if not size:
                self.skipTest("Filesystem does not expose an 8.3 alias")
            buffer = ctypes.create_unicode_buffer(size)
            self.assertTrue(short_name(str(path), buffer, size))
            return Path(buffer.value)

        short_project, short_main, short_image = map(short_path, (self.project, self.main, self.image))
        if short_project == self.project and short_main == self.main:
            self.skipTest("8.3 names are disabled on this volume")
        expected = delivery.source_bundle_snapshot(self.main, **self.options)
        for project, main, image in (
            (short_project, self.main, self.image),
            (self.project, short_main, short_image),
            (short_project, short_main, short_image),
        ):
            with self.subTest(project=project, main=main):
                directory = short_path(self.latex) if project == short_project else self.latex
                delivery.require_latex_working_directory(directory, main)
                self.assertEqual(render_paper.resolve_main(directory, str(main)).resolve(), self.main)
                options = {"project_root": project,
                           "allowed_external_graphics": {"../figures/q1.png": image}}
                self.assertEqual(delivery.source_bundle_snapshot(main, **options), expected)
                self.main.with_suffix(".fls").write_text(
                    f"PWD {short_path(self.latex)}\nINPUT {short_main}\nINPUT {short_image}\n",
                    encoding="utf-8")
                actual = delivery.recorded_input_snapshot(main, **options)
                self.assertEqual(actual["dependency_issues"], [])
                self.assertEqual(actual["actual_input_files"], expected["source_files"])

        long_main = self.main.with_name("long-latex-main-entrypoint.tex")
        long_main.write_bytes(self.main.read_bytes())
        long_main.with_suffix(".fls").write_bytes(b"existing long-name recorder")
        short_main = short_path(long_main)
        self.assertIn("~", short_main.stem)
        delivery.require_latex_working_directory(short_path(self.latex), short_main)
        self.assertEqual(render_paper.resolve_main(short_path(self.latex), str(short_main)).resolve(), long_main)
        external = self.project / "compiler-output"
        external.mkdir()
        marker = external / "preserved.txt"
        marker.write_bytes(b"external evidence")
        # Force different short stems for the source and its real PDF output.
        distractor = self.latex / "long-latex-earlier-output.pdf"
        distractor.write_bytes(b"unrelated PDF")
        output = long_main.with_suffix(".pdf")
        created = subprocess.run(["cmd", "/c", "mklink", "/J", str(output), str(external)],
                                 capture_output=True, check=False)
        self.assertEqual(created.returncode, 0, created.stdout + created.stderr)
        self.addCleanup(output.rmdir)
        self.assertNotEqual(short_path(output).stem, short_main.stem)
        recorder_before = long_main.with_suffix(".fls").read_bytes()
        with patch.object(render_paper, "run") as compiler:
            with self.assertRaisesRegex(delivery.PROJECT_TX.ProjectFormatError, "编译产物"):
                render_paper.compile_project(short_path(self.latex), short_main,
                    {"engine": "xelatex", "bibliography": "none", "sequence": ["xelatex"]},
                    None, None, None, template_smoke=True)
            compiler.assert_not_called()
        self.assertEqual(long_main.with_suffix(".fls").read_bytes(), recorder_before)
        self.assertEqual(marker.read_bytes(), b"external evidence")
        self.assertEqual(distractor.read_bytes(), b"unrelated PDF")

    @unittest.skipUnless(os.name == "nt", "Windows directory junction")
    def test_v5_windows_junction_components_remain_rejected(self):
        junction = self.project / "latex-junction"
        created = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(junction), str(self.latex)],
            capture_output=True, check=False)
        self.assertEqual(created.returncode, 0, created.stdout + created.stderr)
        self.addCleanup(junction.rmdir)
        with self.assertRaisesRegex(delivery.PROJECT_TX.ProjectFormatError, "junction alias"):
            delivery.require_latex_working_directory(junction, self.main)
        for main in (junction / "main.tex", junction / ".." / "final_latex" / "main.tex"):
            with self.subTest(main=main), self.assertRaisesRegex(ValueError, "junction alias"):
                delivery.source_bundle_snapshot(main, **self.options)
        previous = Path.cwd()
        try:
            os.chdir(junction)
            with self.assertRaisesRegex(ValueError, "junction alias"):
                delivery.source_bundle_snapshot(Path("main.tex"), **self.options)
        finally:
            os.chdir(previous)
        self.main.with_suffix(".fls").write_text(
            f"PWD {junction}\nINPUT main.tex\nINPUT ../figures/q1.png\n", encoding="utf-8")
        issues = delivery.recorded_input_snapshot(self.main, **self.options)["dependency_issues"]
        self.assertTrue(any("recorder 工作目录存在别名" in issue for issue in issues), issues)
        self.recorder("../figures/q1.png", str(junction / "main.tex"))
        issues = delivery.recorded_input_snapshot(self.main, **self.options)["dependency_issues"]
        self.assertTrue(any("实际项目输入使用符号链接或 junction 别名" in issue for issue in issues), issues)

    def test_v5_requires_recorder_image_and_rejects_unknown_project_input(self):
        self.recorder()
        issues = delivery.recorded_input_snapshot(self.main, **self.options)["dependency_issues"]
        self.assertTrue(any("Figure 图片未被实际编译读取" in item for item in issues), issues)
        (self.project / "other.tex").write_text("unbound", encoding="utf-8")
        self.recorder("../figures/q1.png", "../other.tex")
        issues = delivery.recorded_input_snapshot(self.main, **self.options)["dependency_issues"]
        self.assertTrue(any("不属于 final_latex" in item for item in issues), issues)
        self.assertTrue(any("未被静态审计覆盖" in item for item in issues), issues)

    def test_v5_rejects_unbound_dynamic_and_ambiguous_graphics(self):
        with self.assertRaisesRegex(ValueError, "not approved"):
            delivery.source_bundle_snapshot(self.main, project_root=self.project,
                                            allowed_external_graphics={})
        original = self.main.read_text(encoding="utf-8")
        for changed, reason in (
            (original.replace("{../figures/q1.png}", "{\\imagefile}"), "literal"),
            ("\\graphicspath{{../figures/}}\n" + original, "graphicspath"),
            (original.replace("{../figures/q1.png}", "{../figures/../figures/q1.png}"),
             "not approved"),
        ):
            with self.subTest(reason=reason):
                self.main.write_text(changed, encoding="utf-8")
                with self.assertRaises(ValueError):
                    delivery.source_bundle_snapshot(self.main, **self.options)
        self.main.write_text(original, encoding="utf-8")

    def test_v5_rejects_image_alias_when_supported(self):
        alias = self.figures / "alias.png"
        try:
            alias.symlink_to(self.image)
        except OSError:
            self.skipTest("symlink creation unavailable on this platform")
        with self.assertRaisesRegex(ValueError, "alias"):
            delivery.source_bundle_snapshot(
                self.main, project_root=self.project,
                allowed_external_graphics={"../figures/q1.png": alias})

    def test_v5_requires_explicit_extension_for_local_graphic(self):
        (self.latex / "plot.png").write_bytes(b"local image")
        self.main.write_text(self.main.read_text(encoding="utf-8").replace(
            "\\end{document}", "\\includegraphics{plot}\\end{document}"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "explicit file extension"):
            delivery.source_bundle_snapshot(self.main, **self.options)
        self.assertIn("plot.png", {row["path"] for row in
                      delivery.source_bundle_snapshot(self.main)["source_files"]})

    def test_v5_rejects_alias_nested_in_nonstandard_tex_input(self):
        real = self.latex / "real.tex"
        real.write_text("Nested text.\n", encoding="utf-8")
        alias = self.latex / "alias.tex"
        try:
            alias.symlink_to(real)
        except OSError:
            self.skipTest("symlink creation unavailable on this platform")
        (self.latex / "payload.txt").write_text("\\input{alias.tex}\n", encoding="utf-8")
        self.main.write_text(self.main.read_text(encoding="utf-8").replace(
            "\\end{document}", "\\input{payload.txt}\\end{document}"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "alias"):
            delivery.source_bundle_snapshot(self.main, **self.options)


class V5ReportTests(unittest.TestCase):
    def setUp(self):
        from tests.current_package_fixture import complete_project

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name).resolve()
        self.state = complete_project(self.project, questions=1)
        self.latex = self.project / "final_latex"
        self.main = self.latex / "main.tex"
        self.image = self.project / "figures/q1_f01.png"
        self.state_path = self.project / "state/project_state.yaml"

    def test_v5_report_replays_live_figure_gate_and_disallows_v4_fallback(self):
        profile = delivery.current_profile_config("cumcm")
        report = delivery.write_compile_report(
            project=self.latex, main=self.main, profile="cumcm",
            engine="xelatex", bibliography="biber", sequence=profile['sequence'],
            profile_config=profile)
        self.assertEqual(report["report_schema_version"], "5.0.0")
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual(delivery.verify_compile_report(
            project=self.latex, main=self.main, pdf=self.main.with_suffix(".pdf"), report=report), [])
        original_image = self.image.read_bytes()
        self.image.write_bytes(b"changed")
        self.assertTrue(delivery.verify_compile_report(
            project=self.latex, main=self.main, pdf=self.main.with_suffix(".pdf"), report=report))
        self.image.write_bytes(original_image)
        binding = self.state['paper_framework']['claim_consumption_policy']['figure_bindings'][0]
        binding['image_path'] = 'figures/other.png'
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding='utf-8')
        self.assertTrue(delivery.verify_compile_report(
            project=self.latex, main=self.main, pdf=self.main.with_suffix(".pdf"), report=report))
        policy = self.state['paper_framework']['claim_consumption_policy']
        policy.update(protocol_version='1.2.0', mode='enforce_latex_text')
        self.state_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding='utf-8')
        issues = delivery.verify_compile_report(
            project=self.latex, main=self.main, pdf=self.main.with_suffix(".pdf"), report=report)
        self.assertTrue(any("2.0.0" in issue for issue in issues), issues)

    def test_retired_compile_versions_cannot_satisfy_current_paper(self):
        for version in ("1.0.0", "2.0.0", "3.0.0", "4.0.0"):
            with self.subTest(version=version):
                issues = delivery.verify_compile_report(
                    project=self.latex, main=self.main, pdf=self.main.with_suffix(".pdf"),
                    report={"report_schema_version": version})
                self.assertTrue(any("5.0.0" in issue for issue in issues), issues)

    def test_retired_audit_version_cannot_reuse_current_source_proof(self):
        report = yaml.safe_load((self.latex / "latex_audit_report.yaml").read_bytes())
        self.assertEqual(delivery.verify_audit_report(project=self.latex, main=self.main, report=report), [])
        report["audit_schema_version"] = "1.0.0"
        issues = delivery.verify_audit_report(project=self.latex, main=self.main, report=report)
        self.assertTrue(any("2.0.0" in issue for issue in issues), issues)


if __name__ == "__main__":
    unittest.main()
