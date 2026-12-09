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
    def test_output_contract_has_conditional_three_five_files(self):
        data = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        per_question = data["per_question"]
        self.assertEqual(per_question["question_directory"], "问题{中文序号}求解/")
        self.assertEqual(
            per_question["base_default_files"],
            ["问题{中文序号}求解.py", "问题{中文序号}求解结果.xlsx", "q{阿拉伯序号}_plot.m"],
        )
        self.assertEqual(
            per_question["analysis_required_additional_files"],
            ["问题{中文序号}结果深化分析.py", "问题{中文序号}结果深化分析.xlsx"],
        )
        self.assertTrue(per_question["no_auxiliary_files_by_default"])
        self.assertNotIn("single_python_update_policy", per_question)
        self.assertEqual(per_question["python_scripts"], per_question["solver_scripts"]["python"])
        self.assertEqual(per_question["two_python_stage_policy"], per_question["stage_policy"])

    def test_user_contract_forbids_auxiliary_files_but_requires_analysis_script(self):
        data = yaml.safe_load((ROOT / "core/user_execution_contract.yaml").read_text(encoding="utf-8"))
        forbidden = set(data["code_delivery"]["standalone_files_forbidden_by_default"])
        self.assertNotIn("问题X结果深化分析.py", forbidden)
        self.assertEqual(
            data["code_delivery"]["stage_scripts"],
            {
                "primary": "问题X求解/问题X求解.py",
                "analysis": "问题X求解/问题X结果深化分析.py",
            },
        )
        self.assertEqual(data["filenames"]["primary_python_code"], "问题X求解/问题X求解.py")
        self.assertEqual(data["filenames"]["analysis_python_code"], "问题X求解/问题X结果深化分析.py")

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
        self.assertTrue((skill_dir / "../../scripts/resolve_workflow.py").resolve().is_file())


if __name__ == "__main__":
    unittest.main()
