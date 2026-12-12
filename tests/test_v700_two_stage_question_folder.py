import importlib.util
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_sync():
    spec = importlib.util.spec_from_file_location("sync_project_v700", ROOT / "scripts/sync_project.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class TestV700TwoStageQuestionFolder(unittest.TestCase):
    def test_output_contract_selects_solver_and_plot_files_independently(self):
        data = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        per_question = data["per_question"]
        self.assertEqual(per_question["question_directory"], "问题{中文序号}求解/")
        self.assertEqual(
            per_question["solver_scripts"],
            {
                "python": {"primary": "问题{中文序号}求解.py", "result_analysis": "问题{中文序号}结果深化分析.py"},
                "matlab": {"primary": "q{阿拉伯序号}_solver.m", "result_analysis": "q{阿拉伯序号}_analysis.m"},
            },
        )
        self.assertEqual(
            per_question["plot_scripts"],
            {"python": "q{阿拉伯序号}_plot.py", "matlab": "q{阿拉伯序号}_plot.m"},
        )
        self.assertTrue(per_question["no_auxiliary_files_by_default"])
        self.assertNotIn("single_python_update_policy", per_question)
        self.assertEqual(per_question["mandatory_workbooks"], {"solution": "问题{中文序号}求解结果.xlsx"})
        self.assertEqual(per_question["conditional_workbooks"]["result_analysis"], {
            "path": "问题{中文序号}结果深化分析.xlsx", "when": "result_analysis_status == passed",
        })
        self.assertEqual(set(per_question["stage_policy"]), {
            "primary", "result_analysis", "not_required", "no_backwrite", "raw_shared_data_read",
        })
        for retired in ("python_scripts", "matlab_script", "base_default_files",
                        "analysis_required_additional_files", "two_python_stage_policy", "legacy_compatibility"):
            self.assertNotIn(retired, per_question)

    def test_user_contract_delegates_stage_paths_and_keeps_analysis_conditional(self):
        data = yaml.safe_load((ROOT / "core/user_execution_contract.yaml").read_text(encoding="utf-8"))
        forbidden = set(data["code_delivery"]["standalone_files_forbidden_by_default"])
        self.assertNotIn("问题X结果深化分析.py", forbidden)
        self.assertEqual(
            data["code_delivery"]["stage_scripts_authority"],
            "core/output_contract.yaml#per_question.solver_scripts",
        )
        self.assertNotIn("stage_scripts", data["code_delivery"])
        self.assertEqual(data["code_delivery"]["stage_activation"]["analysis"],
                         "accepted_primary_workbook and analysis_necessity_gate == required")
        self.assertEqual(data["filenames"]["per_question_authority"], "core/output_contract.yaml#per_question")
        self.assertEqual(data["filenames"]["global_preprocessing_authority"],
                         "core/output_contract.yaml#global_preprocessing")
        self.assertNotIn("primary_python_code", data["filenames"])
        self.assertNotIn("analysis_python_code", data["filenames"])

    def test_sync_python_discovery_is_question_specific_and_stage_specific(self):
        sync = load_sync()
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for problem in ("问题一", "问题二"):
                folder = root / f"{problem}求解"
                folder.mkdir()
                (folder / f"{problem}求解.py").write_text("", encoding="utf-8")
                (folder / f"{problem}结果深化分析.py").write_text("", encoding="utf-8")
            files = [sync.STAGE_CODE.resolve_stage_code(root, "问题一", stage).path
                     for stage in ("primary", "analysis")]
            self.assertEqual(
                [path.name for path in files],
                ["问题一求解.py", "问题一结果深化分析.py"],
            )
            self.assertFalse(any("问题二" in path.name for path in files))

    def test_nested_plugin_paths_resolve(self):
        skill_dir = ROOT / "skills/mathmodel-skill"
        self.assertTrue((skill_dir / "../../core/bootstrap.yaml").resolve().is_file())
        self.assertTrue((skill_dir / "../../scripts/resolve_runtime.py").resolve().is_file())


if __name__ == "__main__":
    unittest.main()
