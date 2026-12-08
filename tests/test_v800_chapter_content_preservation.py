from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def load_runtime():
    scripts = ROOT / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    path = scripts / "resolve_runtime.py"
    spec = importlib.util.spec_from_file_location("resolve_runtime_v800_chapters", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestV800ChapterContentPreservation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = (ROOT / "modules/05_writing/paper_writing_protocol.md").read_text(
            encoding="utf-8"
        )

    def test_compact_cumcm_route_loads_chapter_content_authority(self):
        plan = load_runtime().resolve_runtime("latex", competition="CUMCM")
        self.assertIn("modules/05_writing/paper_writing_protocol.md", plan["load_order"])
        self.assertLess(
            plan["load_order"].index("modules/05_writing/paper_writing_protocol.md"),
            plan["load_order"].index("modules/05_writing/latex.md"),
        )
        runtime = yaml.safe_load(
            (ROOT / "core/writing_runtime_contract.yaml").read_text(encoding="utf-8")
        )
        capabilities = runtime["semantic_capabilities"]["chapter_content_from_protocol"]
        self.assertIn("abstract_per_question_information_closure", capabilities)
        self.assertIn("problem_restatement_without_prompt_copying", capabilities)
        self.assertIn("coherent_problem_analysis", capabilities)

    def test_problem_restatement_preserves_semantics_without_copying_prompt(self):
        section = self.protocol.split("### 问题重述\n", 1)[1].split("\n### ", 1)[0]
        for term in ("现实对象", "输出形式", "任一时刻", "数值、单位和边界", "题目给定条件", "作者后续采用的假设"):
            self.assertIn(term, section)

    def test_problem_analysis_is_a_continuous_modeling_argument(self):
        section = self.protocol.split("### 问题分析\n", 1)[1].split("\n### ", 1)[0]
        for term in ("每问用连续文字", "不出现公式或数学表达式", "前问交付了什么", "相互独立的小问"):
            self.assertIn(term, section)

    def test_abstract_keeps_full_per_question_information_chain(self):
        abstract = self.protocol.split("## 撰写固定格式摘要\n", 1)[1].split("\n## ", 1)[0]
        ordered = ["对象或任务", "标准模型", "目标或条件", "数学方法", "核心结果", "直接答案"]
        positions = [abstract.index(item) for item in ordered]
        self.assertEqual(positions, sorted(positions))
        for requirement in ("3–4 句话", "不超过 4 行", "以“针对问题X”开头", "摘要与关键词合计不超过一页",
                            "已实施检验", "修正或否决", "官方依据", "两位小数", "工作簿"):
            self.assertIn(requirement, abstract)

    def test_remaining_chapter_capabilities_are_explicit(self):
        assumptions = self.protocol.split("### 模型假设与符号说明\n", 1)[1].split("\n### ", 1)[0]
        self.assertIn("分条陈述", assumptions)
        self.assertIn("局部量在首次出现处定义", assumptions)
        evaluation = self.protocol.split("## 完成评价与结论并整理附录\n", 1)[1].split("\n## ", 1)[0]
        for item in ("条件下影响哪项结果", "已完成的答案", "实际需要的附录", "核心证明", "从正文读懂"):
            self.assertIn(item, evaluation)

    def test_canonical_template_carries_non_authoritative_execution_cues(self):
        abstract = (ROOT / "templates/latex/cumcm/hsk/frontmatter/abstract.tex").read_text(
            encoding="utf-8"
        )
        restatement = (
            ROOT / "templates/latex/cumcm/hsk/sections/01_problem_statement.tex"
        ).read_text(encoding="utf-8")
        analysis = (ROOT / "templates/latex/cumcm/hsk/sections/02_problem_analysis.tex").read_text(
            encoding="utf-8"
        )
        self.assertIn("paper_writing_protocol.md#撰写固定格式摘要", abstract)
        visible = "\n".join(line for line in abstract.splitlines() if not line.lstrip().startswith("%"))
        self.assertIn("针对问题一", visible)
        self.assertIn(r"\keywords{", visible)
        self.assertLess(visible.index("针对问题一"), visible.index(r"\keywords{"))
        cleanup = (ROOT / "modules/05_writing/ai_cleanup.md").read_text(encoding="utf-8")
        self.assertIn("AI Cleanup 不得修改摘要", cleanup)
        self.assertIn("仅编辑普通自然语言的表达层", cleanup)
        self.assertIn("不照抄原题", restatement)
        self.assertIn("不得为了改写漏掉", restatement)
        self.assertIn("逻辑连续的自然段", analysis)
        self.assertIn("不写成散乱短句、名词清单或软件流水线", analysis)

    def test_framework_and_abstract_check_preserve_the_same_information_contract(self):
        framework = (ROOT / "templates/model/model_paper_framework.md").read_text(
            encoding="utf-8"
        )
        check = (ROOT / "templates/writing/abstract_result_check.md").read_text(
            encoding="utf-8"
        )
        for text in (framework, check):
            self.assertIn("任务/对象", text)
            self.assertIn("工作簿", text)
            self.assertIn("直接", text)
        self.assertIn("目标或关键条件", check)
        self.assertIn("实际检验支持的范围（如有）", check)
        self.assertIn("仅完成主求解时", check)


if __name__ == "__main__":
    unittest.main()
