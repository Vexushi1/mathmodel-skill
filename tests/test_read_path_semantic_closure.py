import importlib.util
import sys
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def load_resolver():
    path = ROOT / "scripts/resolve_workflow.py"
    spec = importlib.util.spec_from_file_location("read_path_resolver", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_runtime_resolver():
    scripts = ROOT / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    path = scripts / "resolve_runtime.py"
    spec = importlib.util.spec_from_file_location("read_path_runtime_resolver", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestReadPathSemanticClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resolver = load_resolver()
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        cls.available = sorted(
            set(manifest.get("external_artifacts", []))
            | set(manifest.get("artifact_catalog", {}))
        )

    def resolve(self, intent, **kwargs):
        return self.resolver.resolve_workflow(
            intent,
            available_artifacts=self.available,
            preprocessing_decision=kwargs.pop("preprocessing_decision", "not_needed"),
            **kwargs,
        )

    def test_default_load_is_minimal(self):
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8"))
        self.assertEqual(router["default_load"], ["core/hsk_core_policy.md"])
        self.assertEqual(router["load_policy"]["principle"], "minimal_route_specific")
        self.assertIn("core/module_manifest.yaml", router["load_policy"]["resolver_internal_only"])
        self.assertNotIn("core/writing_reasoning_contract.yaml", router["default_load"])

    def test_figure_route_does_not_preload_unrelated_core_contracts(self):
        plan = self.resolve("figures")
        contracts = set(plan["contracts"])
        self.assertIn("core/hsk_core_policy.md", contracts)
        for path in (
            "core/module_manifest.yaml",
            "core/task_taxonomy.yaml",
            "core/user_execution_contract.yaml",
            "core/global_preprocessing_contract.yaml",
            "core/code_quality_contract.yaml",
            "core/writing_reasoning_contract.yaml",
        ):
            self.assertNotIn(path, contracts)
        self.assertIn("modules/04_figure_evidence.md", plan["modules"])
        self.assertIn("packs/artifact/figure.md", plan["packs"])

    def test_cumcm_latex_route_loads_compact_writing_contracts_only(self):
        plan = load_runtime_resolver().resolve_runtime("latex", competition="CUMCM")
        contracts = set(plan["contracts"])
        self.assertIn("core/writing_runtime_contract.yaml", contracts)
        self.assertIn("core/hsk_core_policy.md", contracts)
        self.assertNotIn("core/writing_reasoning_contract.yaml", contracts)
        self.assertIn("templates/latex/cumcm/hsk/template_manifest.yaml", plan["templates"])
        self.assertIn("modules/05_writing/paper_writing_protocol.md", plan["modules"])
        self.assertNotIn("core/user_execution_contract.yaml", contracts)
        self.assertNotIn("core/global_preprocessing_contract.yaml", contracts)
        self.assertNotIn("core/task_taxonomy.yaml", contracts)

    def test_model_selection_loads_reasoning_contract(self):
        plan = self.resolve(
            "model_selection",
            objective="optimization",
            structures=["stochastic"],
        )
        self.assertIn("core/writing_reasoning_contract.yaml", set(plan["contracts"]))
        self.assertIn("modules/02_model_design.md", plan["modules"])

    def test_problem_analysis_loads_taxonomy_but_not_execution_or_reasoning_contracts(self):
        plan = self.resolve("problem_analysis")
        contracts = set(plan["contracts"])
        self.assertIn("core/task_taxonomy.yaml", contracts)
        self.assertNotIn("core/user_execution_contract.yaml", contracts)
        self.assertNotIn("core/code_quality_contract.yaml", contracts)
        self.assertNotIn("core/global_preprocessing_contract.yaml", contracts)
        self.assertNotIn("core/writing_reasoning_contract.yaml", contracts)

    def test_code_route_loads_required_contracts(self):
        plan = self.resolve(
            "code_and_solution",
            objective="optimization",
            structures=["stochastic"],
        )
        contracts = set(plan["contracts"])
        for path in (
            "core/task_taxonomy.yaml",
            "core/global_preprocessing_contract.yaml",
            "core/user_execution_contract.yaml",
            "core/code_quality_contract.yaml",
        ):
            self.assertIn(path, contracts)

    def test_result_analysis_loads_required_contracts(self):
        plan = self.resolve(
            "result_analysis",
            objective="evaluation",
            structures=["stochastic"],
        )
        contracts = set(plan["contracts"])
        for path in (
            "core/task_taxonomy.yaml",
            "core/global_preprocessing_contract.yaml",
            "core/user_execution_contract.yaml",
            "core/code_quality_contract.yaml",
        ):
            self.assertIn(path, contracts)

    def test_returned_workbook_validation_loads_execution_only(self):
        plan = self.resolve("returned_workbook_validation")
        contracts = set(plan["contracts"])
        self.assertIn("core/user_execution_contract.yaml", contracts)
        self.assertNotIn("core/task_taxonomy.yaml", contracts)
        self.assertNotIn("core/global_preprocessing_contract.yaml", contracts)
        self.assertNotIn("core/code_quality_contract.yaml", contracts)
        self.assertNotIn("core/writing_reasoning_contract.yaml", contracts)

    def test_figure_pack_cannot_reverse_authoritative_rules(self):
        text = (ROOT / "packs/artifact/figure.md").read_text(encoding="utf-8")
        authority = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        entry = text.split("## 数值图", 1)[1].split("\n## ", 1)[0]
        self.assertIn("modules/04_figure_evidence.md#按图中实际用量查来源", entry)
        for book in ("数据预处理结果.xlsx", "问题X求解结果.xlsx", "问题X结果深化分析.xlsx"):
            self.assertIn(book, entry)
        self.assertIn("需要深化证据时再取已验收", entry)
        style = text.split("## 局部外观修改", 1)[1].split("\n## ", 1)[0]
        for anchor in ("配色与线型", "字体与图例"):
            self.assertIn(f"chart_selection.md#{anchor}", style)
        self.assertNotIn("figure_enhancement_patterns.md", style)
        self.assertNotIn("figure_assets.yaml", style)
        self.assertNotIn("competition_high_contrast", style)
        self.assertIn("缺少相应工作簿或记录就暂缓该图", authority)
        self.assertIn("正式图片不加总标题", authority)
        self.assertNotIn("正式结果图只读取本问", text)

    def test_code_pack_inherits_preprocessing_source(self):
        text = (ROOT / "packs/artifact/code.md").read_text(encoding="utf-8")
        self.assertIn("数据读取必须继承当前 `preprocessing_decision`", text)
        self.assertIn("禁止再次直接读取对应共享原始数据", text)
        self.assertNotIn("已验收主工作簿和必要原始数据", text)

    def test_active_matlab_templates_require_explicit_colors_and_keep_profile_compatibility(self):
        q1 = (ROOT / "templates/matlab/q1_plot.m").read_text(encoding="utf-8")
        process = (ROOT / "templates/matlab/data_process.m").read_text(encoding="utf-8")
        style = (ROOT / "templates/matlab/hsk_apply_scientific_style.m").read_text(encoding="utf-8")
        profile = (ROOT / "templates/matlab/hsk_publication_profile.m").read_text(encoding="utf-8")
        for text in (q1, process):
            self.assertIn("seriesColors = zeros(0, 3)", text)
            self.assertIn('hsk_apply_scientific_style(fig, "", style)', text)
            self.assertNotIn("palette.primary", text)
            self.assertNotIn('apply_publication_style(fig, "competition_high_contrast")', text)
        for token in ("brightBlue", "vividRed", "brightGreen", "brightOrange", "brightPurple"):
            self.assertIn(token, profile)
        self.assertIn("palette.deepBlue = palette.brightBlue", profile)
        self.assertIn("palette.darkRed = palette.vividRed", profile)
        self.assertIn("高对比、中高饱和", profile)
        self.assertIn('case "journal_balanced"', profile)
        self.assertIn('case "monochrome_print"', profile)
        self.assertIn("spec = hsk_publication_profile(profile)", style)
        self.assertNotIn('case "journal_balanced"', style)
        self.assertNotIn("唯一Python脚本", q1)

    def test_figure_reference_does_not_supply_numerical_evidence(self):
        assets = yaml.safe_load((ROOT / "assets/figure_assets.yaml").read_text(encoding="utf-8"))
        self.assertEqual(assets["skill_compatibility"], ">=7.4.2,<12.0.0")
        self.assertFalse(assets["default_load"])
        comparison = assets["reference_index"]["evidence_structures"]["simple_comparison"][0]
        picture = assets["assets"][comparison]["path"]
        self.assertTrue((ROOT / picture).is_file())
        plan = load_runtime_resolver().resolve_runtime(
            "figures", competition="CUMCM", request="参考样图绘制数值结果图", available_artifacts=[picture],
        )
        self.assertIn("figure_evidence:solution_workbook", plan["missing_prerequisites"])
        evidence = plan["assurance"]["artifact_assurance"]["evidence"]
        self.assertFalse(any(row["status"] == "verified" for row in evidence))


if __name__ == "__main__":
    unittest.main()
