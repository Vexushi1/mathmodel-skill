"""B-stage CUMCM writing contracts: example titles, evidence narrative and precision."""
from pathlib import Path
import importlib.util
import shutil
import sys
import tempfile
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates/latex/cumcm/hsk"


def load_validator():
    spec = importlib.util.spec_from_file_location(
        "cumcm_b_validator", ROOT / "scripts/validate_template_manifest.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class CUMCMWritingBTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = yaml.safe_load((TEMPLATE / "template_manifest.yaml").read_text(encoding="utf-8"))
        cls.reasoning = yaml.safe_load((ROOT / "core/writing_reasoning_contract.yaml").read_text(encoding="utf-8"))
        cls.protocol = (ROOT / "modules/05_writing/paper_writing_protocol.md").read_text(encoding="utf-8")
        cls.cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")

    def test_maintained_example_headings_are_consistent(self):
        self.assertEqual(
            self.manifest["cumcm_question_section"]["default_complex_question_headings"],
            ["XX模型的建立", "模型求解", "模型求解结果与分析"])
        self.assertEqual(self.manifest["cumcm_question_section"]["optional_validation_headings"],
                         ["模型检验", "模型检验与对照"])
        self.assertEqual(load_validator().validate_template_manifest(TEMPLATE / "template_manifest.yaml"), [])
        for name in ("06_question1.tex", "07_question2.tex", "08_question3.tex"):
            text = (TEMPLATE / "sections" / name).read_text(encoding="utf-8")
            active = "\n".join(line.split("%", 1)[0] for line in text.splitlines())
            self.assertIn(r"\subsection{模型求解结果与分析}", active)
            self.assertNotIn(r"\subsection{模型检验}", active)
            self.assertNotIn(r"\subsection{求解结果}", active)

    def test_maintained_validator_rejects_legacy_and_swapped_titles(self):
        with tempfile.TemporaryDirectory() as root:
            dest = Path(root) / "hsk"
            shutil.copytree(TEMPLATE, dest)
            path = dest / "sections/06_question1.tex"
            source = path.read_text(encoding="utf-8")
            for broken in (source.replace(r"\subsection{模型求解结果与分析}",
                                          r"\subsection{求解结果}", 1),
                           source.replace(r"\subsection{模型求解}",
                                          r"\subsection{模型检验}", 1)):
                path.write_text(broken, encoding="utf-8")
                self.assertTrue(load_validator().validate_template_manifest(dest / "template_manifest.yaml"))

    def test_result_narrative_never_implies_unexecuted_03b(self):
        for phrase in ("主结果 → 分析动机 → 真实证据 → 结论回收",
                       "300 次与 1200 次迭代", "不能证明全局最优",
                       "不为了语言衔接生成新 03B"):
            self.assertIn(phrase, self.protocol)
        self.assertIn("Paper Writing Protocol §11", self.cleanup)

    def test_default_two_decimals_for_paper_display(self):
        policy = self.reasoning["numeric_style_contract"]
        self.assertEqual(policy["ordinary_display_default"]["governance_level"], "default")
        self.assertEqual(policy["ordinary_display_default"]["decimal_places"], 2)
        self.assertIn("prompt_or_verified_official_precision",
                      policy["ordinary_display_default"]["exceptions"])
        self.assertIn("scientific_notation_to_preserve_order_of_magnitude",
                      policy["ordinary_display_default"]["exceptions"])
        self.assertNotIn("high_precision_default", policy)
        self.assertIn("不改计算或 accepted 工作簿", self.cleanup)

    def test_evaluation_budget_is_not_a_hard_quota(self):
        self.assertEqual(self.reasoning["model_evaluation"], {"authority": "modules/05_writing/paper_writing_protocol.md#15-模型评价逐问结论与附录"})
        self.assertIn("简要说明模型自身的优点与不足，通常列3项优点、1–2项不足。改进方向和推广按实际情况简述。", self.protocol)
        self.assertIn("模型评价不能替代", self.protocol)
        self.assertNotIn("模型评价中优点和缺点的数量按模型实际决定", self.protocol)


if __name__ == "__main__":
    unittest.main()
