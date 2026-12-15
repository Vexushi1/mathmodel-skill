from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

from drawio_case import base_spec, roadmap_spec

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_mechanism_drawio as GENERATOR
import validate_drawio_figure as VALIDATOR


def write_spec(path: Path, payload: dict) -> None:
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


class MechanismSpecTests(unittest.TestCase):
    def test_template_is_problem_specific_and_machine_readable(self):
        path = ROOT / "templates/figure/mechanism_drawio_spec.yaml"
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["spec_version"], "1.0.0")
        self.assertEqual(payload["backend"], "drawio")
        self.assertEqual(payload["nodes"], [])
        with self.assertRaises(GENERATOR.SpecError):
            GENERATOR.validate_spec(payload)
        self.assertNotIn("输入", path.read_text(encoding="utf-8"))
        self.assertNotIn("输出", path.read_text(encoding="utf-8"))
        self.assertNotIn("遮蔽", path.read_text(encoding="utf-8"))

    def test_all_supported_layout_modes_generate_valid_xml(self):
        for layout_mode in ("explicit", "layered_lr", "layered_tb"):
            with self.subTest(layout_mode=layout_mode):
                xml_bytes = GENERATOR.generate_drawio(base_spec(layout_mode=layout_mode))
                root = ET.fromstring(xml_bytes)
                self.assertEqual(root.tag, "mxfile")
                self.assertEqual(len(root.findall("diagram/mxGraphModel")), 1)

    def test_all_supported_diagram_types_are_expressible(self):
        for diagram_type in sorted(GENERATOR.DIAGRAM_TYPES):
            with self.subTest(diagram_type=diagram_type):
                payload = roadmap_spec() if diagram_type == "solution_roadmap" else base_spec()
                payload["diagram_type"] = diagram_type
                self.assertTrue(GENERATOR.generate_drawio(payload).startswith(b"<?xml"))

    def test_node_order_does_not_change_output(self):
        first = base_spec()
        second = copy.deepcopy(first)
        second["nodes"].reverse()
        second["edges"].reverse()
        self.assertEqual(GENERATOR.generate_drawio(first), GENERATOR.generate_drawio(second))

    def test_chinese_and_formula_labels_round_trip(self):
        xml_bytes = GENERATOR.generate_drawio(base_spec())
        root = ET.fromstring(xml_bytes)
        cells = {cell.attrib["id"]: cell for cell in root.iter("mxCell")}
        self.assertEqual(cells["n_boundary"].attrib["value"], "可见边界 g(T)=0")
        self.assertEqual(cells["e_constraint"].attrib["hskFormulaRefs"], "F6")

    def test_invalid_spec_cases_fail_closed(self):
        cases = []
        duplicate = base_spec()
        duplicate["nodes"].append(copy.deepcopy(duplicate["nodes"][0]))
        cases.append(duplicate)
        bad_enum = base_spec()
        bad_enum["diagram_type"] = "generic_pipeline"
        cases.append(bad_enum)
        missing_anchor = base_spec()
        missing_anchor["nodes"][0]["source_anchor"] = ""
        cases.append(missing_anchor)
        bad_endpoint = base_spec()
        bad_endpoint["edges"][0]["target"] = "missing"
        cases.append(bad_endpoint)
        custom_without_label = base_spec()
        custom_without_label["edges"][0]["relation_type"] = "custom"
        custom_without_label["edges"][0]["label"] = ""
        cases.append(custom_without_label)
        negative_size = base_spec()
        negative_size["nodes"][0]["geometry"]["width"] = -1
        cases.append(negative_size)
        for payload in cases:
            with self.subTest(case=len(cases)):
                with self.assertRaises(GENERATOR.SpecError):
                    GENERATOR.validate_spec(payload)

    def test_declared_spec_hash_uses_non_circular_normalization(self):
        payload = base_spec()
        expected = GENERATOR.canonical_spec_sha256(payload)
        payload["artifact"]["spec_sha256"] = expected
        GENERATOR.validate_spec(payload)
        payload["core_conclusion"] = "被篡改的结论"
        with self.assertRaises(GENERATOR.SpecError):
            GENERATOR.validate_spec(payload)


class GeneratorCliTests(unittest.TestCase):
    def test_check_mode_validates_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_path = root / "figure.yaml"
            output = root / "figure.drawio"
            write_spec(spec_path, base_spec())
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/generate_mechanism_drawio.py"), "--spec", str(spec_path), "--output", str(output), "--check"],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(output.exists())

    def test_generate_cli_is_byte_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_path = root / "figure.yaml"
            first = root / "first.drawio"
            second = root / "second.drawio"
            write_spec(spec_path, base_spec())
            for output in (first, second):
                result = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/generate_mechanism_drawio.py"), "--spec", str(spec_path), "--output", str(output)],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            text = first.read_text(encoding="utf-8")
            for forbidden in ("http://", "https://", "data:image", "javascript:"):
                self.assertNotIn(forbidden, text.lower())


class DrawioValidatorTests(unittest.TestCase):
    def validate(self, payload: dict) -> list:
        xml_bytes = GENERATOR.generate_drawio(payload)
        return VALIDATOR.validate_drawio_bytes(xml_bytes, spec=payload)

    def test_clean_generated_diagram_has_no_blocking_findings(self):
        findings = self.validate(base_spec())
        self.assertFalse([item for item in findings if item.severity == "blocking"])
        self.assertTrue(any(item.code == "preview_not_reviewed" for item in findings))

    def test_group_container_is_not_misclassified_as_entity_overlap(self):
        payload = base_spec()
        payload["groups"] = [{
            "id": "g_observation",
            "label": "观测域",
            "source_anchor": "模型论文框架.md#Q1-对象域",
            "geometry": {"x": 50, "y": 75, "width": 590, "height": 180},
        }]
        payload["nodes"][0]["group_id"] = "g_observation"
        payload["nodes"][1]["group_id"] = "g_observation"
        findings = self.validate(payload)
        self.assertFalse(any(item.code == "entity_overlap" for item in findings))

    def test_overlap_is_blocking(self):
        payload = base_spec()
        payload["nodes"][1]["geometry"] = copy.deepcopy(payload["nodes"][0]["geometry"])
        findings = self.validate(payload)
        self.assertTrue(any(item.code == "entity_overlap" and item.severity == "blocking" for item in findings))

    def test_out_of_bounds_is_rejected_by_spec_validation(self):
        payload = base_spec()
        payload["nodes"][2]["geometry"]["x"] = 950
        with self.assertRaises(GENERATOR.SpecError):
            GENERATOR.validate_spec(payload)

    def test_external_resource_is_blocking(self):
        xml_bytes = GENERATOR.generate_drawio(base_spec()).replace(
            b"rounded=1;",
            b"rounded=1;image=https://example.invalid/a.svg;",
            1,
        )
        findings = VALIDATOR.validate_drawio_bytes(xml_bytes, spec=base_spec())
        self.assertTrue(any(item.code == "external_resource" for item in findings))

    def test_missing_spec_cell_is_blocking(self):
        root = ET.fromstring(GENERATOR.generate_drawio(base_spec()))
        target = next(cell for cell in root.iter("mxCell") if cell.attrib.get("id") == "n_state")
        parent = next(parent for parent in root.iter() if target in list(parent))
        parent.remove(target)
        findings = VALIDATOR.validate_drawio_bytes(ET.tostring(root, encoding="utf-8"), spec=base_spec())
        self.assertTrue(any(item.code == "spec_cell_missing" for item in findings))

    def test_explicit_connector_through_unrelated_entity_is_blocking(self):
        payload = base_spec()
        payload["edges"].append({
            "id": "e_direct",
            "source": "n_target",
            "target": "n_state",
            "relation_type": "feedback",
            "direction": "forward",
            "label": "状态反馈",
            "source_anchor": "模型论文框架.md#Q1-反馈",
            "formula_refs": [],
            "waypoints": [{"x": 500, "y": 155}],
        })
        findings = self.validate(payload)
        self.assertTrue(any(item.code == "connector_crosses_entity" for item in findings))

    def test_approved_status_requires_preview_and_hash(self):
        payload = base_spec()
        payload["artifact"]["validation_status"] = "passed"
        payload["artifact"]["visual_review_status"] = "approved_for_paper"
        with self.assertRaises(GENERATOR.SpecError):
            GENERATOR.validate_spec(payload)

    def test_json_cli_and_strict_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_path = root / "figure.yaml"
            drawio_path = root / "figure.drawio"
            payload = base_spec()
            write_spec(spec_path, payload)
            drawio_path.write_bytes(GENERATOR.generate_drawio(payload))
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/validate_drawio_figure.py"), str(drawio_path), "--spec", str(spec_path), "--json", "--strict"],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
            report = json.loads(result.stdout)
            self.assertEqual(report["claim"], "structure_and_geometry_only")
            self.assertGreaterEqual(report["counts"]["review_required"], 1)

    def test_current_preview_and_manual_approval_can_close_the_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            source_dir = project / "figures/source"
            preview_dir = project / "figures/preview"
            source_dir.mkdir(parents=True)
            preview_dir.mkdir(parents=True)
            payload = base_spec()
            xml_bytes = GENERATOR.generate_drawio(payload)
            preview_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
            (preview_dir / "q1_occlusion.svg").write_bytes(preview_bytes)
            payload["artifact"].update({
                "preview": "figures/preview/q1_occlusion.svg",
                "spec_sha256": GENERATOR.canonical_spec_sha256(payload),
                "drawio_sha256": hashlib.sha256(xml_bytes).hexdigest(),
                "preview_sha256": hashlib.sha256(preview_bytes).hexdigest(),
                "validation_status": "passed",
                "visual_review_status": "approved_for_paper",
            })
            spec_path = source_dir / "q1_occlusion.mechanism.yaml"
            write_spec(spec_path, payload)
            self.assertEqual(GENERATOR.generate_drawio(payload), xml_bytes)
            findings = VALIDATOR.validate_drawio_bytes(xml_bytes, spec=payload, spec_path=spec_path)
            self.assertEqual(findings, [])
            # A different, still valid SVG at the approved path must reopen review.
            (preview_dir / "q1_occlusion.svg").write_bytes(preview_bytes.replace(b'width="10"', b'width="20"'))
            findings = VALIDATOR.validate_drawio_bytes(xml_bytes, spec=payload, spec_path=spec_path)
            self.assertEqual([(item.severity, item.code) for item in findings],
                             [("blocking", "preview_hash_mismatch")])

    def test_fake_preview_surface_cannot_close_the_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            source_dir = project / "figures/source"
            preview_dir = project / "figures/preview"
            source_dir.mkdir(parents=True)
            preview_dir.mkdir(parents=True)
            payload = base_spec()
            xml_bytes = GENERATOR.generate_drawio(payload)
            preview_bytes = b"not-a-png"
            (preview_dir / "q1_occlusion.png").write_bytes(preview_bytes)
            payload["artifact"].update({
                "preview": "figures/preview/q1_occlusion.png",
                "spec_sha256": GENERATOR.canonical_spec_sha256(payload),
                "drawio_sha256": hashlib.sha256(xml_bytes).hexdigest(),
                "preview_sha256": hashlib.sha256(preview_bytes).hexdigest(),
                "validation_status": "passed",
                "visual_review_status": "approved_for_paper",
            })
            spec_path = source_dir / "q1_occlusion.mechanism.yaml"
            write_spec(spec_path, payload)
            findings = VALIDATOR.validate_drawio_bytes(xml_bytes, spec=payload, spec_path=spec_path)
            self.assertTrue(any(item.code == "preview_format_invalid" for item in findings))


class ContractAndDriftTests(unittest.TestCase):
    def test_figure_ownership_and_conditional_per_question_layout_are_explicit(self):
        output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        self.assertIn("draw.io", output["ownership"]["other_figure_tools"])
        per_question = output["per_question"]
        self.assertEqual(per_question["plot_scripts"], {
            "python": "q{阿拉伯序号}_plot.py", "matlab": "q{阿拉伯序号}_plot.m",
        })
        for backend in ("python", "matlab"):
            stages = per_question["solver_scripts"][backend]
            self.assertNotEqual(stages["primary"], stages["result_analysis"])
            self.assertNotIn(per_question["plot_scripts"][backend], stages.values())
        self.assertEqual(set(per_question["mandatory_workbooks"]), {"solution"})
        self.assertEqual(per_question["conditional_workbooks"]["result_analysis"]["when"],
                         "result_analysis_status == passed")
        self.assertNotIn("base_default_files", per_question)
        self.assertNotIn("analysis_required_additional_files", per_question)
        self.assertNotIn("matplotlib", (ROOT / "templates/code").read_text(encoding="utf-8") if (ROOT / "templates/code").is_file() else "")

    def test_figure_authority_and_adapter_boundaries_are_explicit(self):
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        pack = (ROOT / "packs/artifact/figure.md").read_text(encoding="utf-8")
        section = module.split("## 绘制机理和推导图", 1)[1].split("\n## ", 1)[0]
        for requirement in ("模型获批后", "draw.io", "MATLAB、TikZ 或 GeoGebra", "可编辑源与真实预览",
                            "核对端点、方向、判据", "结构检查通过可交付草稿", "人工看过的最新预览",
                            "正式导出", "或已验证图包绑定"):
            self.assertIn(requirement, section)
        self.assertIn("templates/figure/mechanism_drawio_spec.yaml", pack)
        self.assertIn("modules/04_figure_evidence.md", pack)

    def test_route_loads_drawio_resources_only_for_precise_trigger(self):
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
        general = router["routing"]["figures"]
        precise = router["routing"]["editable_mechanism_diagram"]
        self.assertNotIn("templates/figure/mechanism_drawio_patterns.md", general["load"])
        self.assertIn("可编辑机理图", precise["triggers"])
        self.assertIn("templates/figure/mechanism_drawio_patterns.md", precise["load"])

    def test_natural_language_routing_keeps_drawio_resources_conditional(self):
        def resolve(request: str) -> dict:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/resolve_runtime.py"), "--request", request],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return yaml.safe_load(result.stdout)

        editable = resolve("请用 draw.io 生成一张可编辑机理图")
        ordinary = resolve("请根据结果工作簿生成结果图")
        resource = "templates/figure/mechanism_drawio_patterns.md"
        self.assertIn(resource, editable["load_order"])
        self.assertNotIn(resource, ordinary["load_order"])

    def test_current_release_carriers_and_skill_entrypoints_match(self):
        bootstrap = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_text(encoding="utf-8"))
        plugin = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        root_skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        packaged = (ROOT / "skills/mathmodel-skill/SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(str(plugin["version"]), str(bootstrap["skill_version"]))
        self.assertEqual(root_skill, packaged)
        self.assertIn("draw.io", yaml.safe_load(root_skill.split("---", 2)[1])["metadata"]["triggers"])
        self.assertIn("core/bootstrap.yaml", root_skill)
        for name in ("generate_mechanism_drawio", "validate_drawio_figure"):
            self.assertTrue((ROOT / bootstrap["entrypoints"][name].split()[1]).is_file())


if __name__ == "__main__":
    unittest.main()
