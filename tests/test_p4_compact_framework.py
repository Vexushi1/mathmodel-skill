from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "instantiate_model_paper_framework.py"
OUTPUT = ROOT / "core" / "output_contract.yaml"
BOOTSTRAP = ROOT / "core" / "bootstrap.yaml"


def load_module():
    spec = importlib.util.spec_from_file_location("p4_framework_instantiator", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestP4CompactFramework(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()
        cls.contract = yaml.safe_load(OUTPUT.read_text(encoding="utf-8"))["model_paper_framework"]

    def test_contract_default_now_has_an_executable_projection(self):
        self.assertEqual(self.contract["default_mode"], "compact")
        compact = self.mod.instantiate()
        self.assertEqual(self.mod.infer_mode(compact), "compact")
        self.assertLessEqual(len(compact.encode("utf-8")), 16_000)
        self.assertEqual(self.mod.validate_projection(compact, "compact"), [])

    def test_compact_contains_only_contract_common_top_level_sections(self):
        compact = self.mod.instantiate("compact")
        parts = self.mod.split_top_level(compact)
        expected = tuple(self.contract["modes"]["compact"]["required_sections"])
        self.assertEqual(parts.order, expected)
        for forbidden in ("论文整体框架", "综合检验与跨问判断", "同步检查"):
            self.assertNotIn(forbidden, parts.sections)
        self.assertIn("### Terminology Registry", compact)
        self.assertIn("### Numeric Profile", compact)
        self.assertIn("#### 当前模型口径", compact)
        self.assertIn("#### 结果摘要", compact)
        for heading in (
            "共享基础与跨问增量", "核心公式 Trace", "Algorithm Trace",
            "数值参数依据", "Citation Evidence", "逐问写作能力预检",
        ):
            self.assertIn(f"### {heading}\n", parts.sections["当前有效口径"])

    def test_full_projection_keeps_canonical_superset_and_validates(self):
        full = self.mod.instantiate("full")
        parts = self.mod.split_top_level(full)
        self.assertEqual(self.mod.infer_mode(full), "full")
        self.assertLessEqual(len(full.encode("utf-8")), 24_000)
        self.assertIn("论文整体框架", parts.sections)
        self.assertIn("综合检验与跨问判断", parts.sections)
        self.assertIn("同步检查", parts.sections)
        self.assertIn("### 命题与证明规划", full)
        self.assertEqual(self.mod.validate_projection(full, "full"), [])

    def test_compact_to_full_preserves_every_common_section_byte_for_byte(self):
        compact = self.mod.instantiate("compact")
        shared_formula = "| F1 | Q1/Q2 | final_model_relation | 题面给定 k=2 |  | y=k*x | 两问输出 y |  | closed |"
        shared_algorithm = "| A1 | Q1/Q2 | solver | x,k | 读入 x，再计算 y=k*x | 读取→求值 | F1 | 完成一次求值 | y |  | stepwise | current |"
        shared_parameter = "| k | Q1/Q2 | 缩放系数 | 题面固定为2 | 原始定义 | 按题面 | 2 | not_applicable |"
        shared_citation = "| C1 | 共同方法来源 | method | scale_reference | 共同模型定义 | current |"
        replacements = (
            ("- 研究对象：", "- 研究对象：两组观测量的缩放"),
            ("- 涉及小问：", "- 涉及小问：Q1/Q2"),
            ("- 真正共享的对象/状态/方程/概率或网络结构：", "- 真正共享的对象/状态/方程/概率或网络结构：y=2*x，x>=0"),
            ("|  |  | final_model_relation / key_bridge_relation / supporting_derivation |  |  |  |  |  | closed / gap / stale |", shared_formula),
            ("|  |  |  |  |  |  |  |  |  |  | stepwise / pseudocode | current / stale |", shared_algorithm),
            ("|  |  |  |  |  |  | pending | pending / not_applicable |", shared_parameter),
            ("|  |  | method / theorem / parameter / data / domain_fact / prior_comparison |  |  | pending / current / stale / not_required |", shared_citation),
            (
                "|  |  | required / inline / not_applicable / missing | not_assessed / candidate / planned / current / stale / removed / missing | not_needed / stepwise / pseudocode / missing |  | yes / no / adjudicate | current / needs_adjudication / review_required / stale / not_applicable |",
                "| Q1 | F1 final | inline | not_assessed | stepwise |  | no | current |\n"
                "| Q2 | F1 final; F2 final | inline | not_assessed | stepwise |  | no | current |",
            ),
        )
        for old, new in replacements:
            self.assertIn(old, compact)
            compact = compact.replace(old, new, 1)

        common = self.mod.split_top_level(compact).sections["各问模型与结果"]
        introduction, question_template = common.split("### Q1：", 1)
        questions = []
        identities = []
        for number in (1, 2):
            qid = f"Q{number}"
            chinese = ("一", "二")[number - 1]
            payload = {
                "schema_version": "1.0.0", "question": qid,
                "research_object": f"第{number}组观测量",
                "data_scope": [{"id": "D1", "source": f"附件{number}", "role": "input"}],
                "variables": [
                    {"id": "V1", "symbol": "x", "role": "input", "domain": "x>=0"},
                    {"id": "V2", "symbol": "y", "role": "derived", "expression": "k*x"},
                ],
                "parameters": [{"id": "K1", "symbol": "k", "value": 2}],
                "assumptions": [{"id": "AS1", "statement": "题面给定 k=2"}],
                "objective": {"sense": "report", "expression": "y=k*x"},
                "constraints": [{"id": "C1", "expression": "x>=0"}],
                "preprocessing_decision": "not_needed",
                "algorithm_semantics": {"stages": ["read x", "evaluate y=k*x"]},
                "dependencies": [],
            }
            if number == 2:
                payload["parameters"].append({"id": "K2", "symbol": "tol", "value": 1e-9})
                payload["algorithm_semantics"]["validation"] = "abs(y-k*x)<=tol"
            identity = (
                f"<!-- HSK_SEMANTIC_IDENTITY_BEGIN {qid} -->\n```yaml\n"
                + yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
                + f"```\n<!-- HSK_SEMANTIC_IDENTITY_END {qid} -->\n"
            )
            identities.append(identity)
            question = f"### {qid}：" + question_template.replace("Q1", qid)
            question = question.replace("__QUESTION_NAME__", f"第{number}组观测量缩放", 1)
            question = question.replace("#### 当前模型口径\n", "#### 当前模型口径\n\n" + identity, 1)
            for old, new in (
                ("- 核心模型收束：`required / inline / not_applicable`", "- 核心模型收束：`inline`"),
                ("- 算法流程呈现：`not_needed / stepwise / pseudocode`", "- 算法流程呈现：`stepwise`"),
                ("- 关联 Algorithm ID：", "- 关联 Algorithm ID：A1"),
                ("- 代码实现锚点：", f"- 代码实现锚点：问题{chinese}求解/问题{chinese}求解.py#solve"),
                ("- Model Challenge：`pending / passed / revision_required / stale`", "- Model Challenge：`passed`"),
                ("- Human Model Approval：`pending / approved / revision_required / stale`", "- Human Model Approval：`approved`"),
                ("- Approved semantic revision：", "- Approved semantic revision：1"),
                ("- Model Reviewer verdict 与 required actions：", "- Model Reviewer verdict 与 required actions：passed；题面输出完整，无待修正项"),
                ("- Devil's Advocate verdict、核心反例/风险与 required actions：", "- Devil's Advocate verdict、核心反例/风险与 required actions：passed；已独立检查零输入与量纲，无阻断项"),
                ("- 批准小问与 semantic revision：", f"- 批准小问与 semantic revision：{qid}，1"),
                ("- 用户批准原话与来源：", f"- 用户批准原话与来源：按此模型求解 {qid}；测试会话消息 approval-{number}"),
                ("- 当前模型状态：`proposed_model_spec / locked_model_spec / stale`", "- 当前模型状态：`locked_model_spec`"),
                (f"| 求解工作簿 / {qid}-REQ-01 |  |  |  |", f"| 求解工作簿 / {qid}-REQ-01 | 问题{chinese}求解/问题{chinese}求解结果.xlsx | 核心结果 | x,y；单位1 |"),
            ):
                self.assertIn(old, question)
                question = question.replace(old, new, 1)
            questions.append(question)

        local_formula = "| F2 | final_model_relation | F1 | F1 | r=y-k*x | Q2残差复核 | closed |"
        local_algorithm = "| A2 | Q2 | validator | x,y,k | 计算残差 r | 单次复核 | F2 | 残差已记录 | r | 问题二求解/问题二求解.py#validate | stepwise | current |"
        local_parameter = "| tol | 残差容差 | 浮点误差界 | abs(r) | 不超过容差 | 1e-9 | not_applicable |"
        local_citation = "| C2 | Q2数值误差说明来源 | method | rounding_reference | 问题二/模型求解 | current |"
        for old, new in (
            ("|  | final_model_relation / key_bridge_relation / supporting_derivation |  |  |  |  | closed / gap / stale |", local_formula),
            ("|  |  |  |  |  |  |  |  |  |  | stepwise / pseudocode | current / stale |", local_algorithm),
            ("|  |  |  |  |  | pending | pending / not_applicable |", local_parameter),
            ("|  |  | method / theorem / parameter / data / domain_fact / prior_comparison |  |  | pending / current / stale / not_required |", local_citation),
        ):
            self.assertIn(old, questions[1])
            questions[1] = questions[1].replace(old, new, 1)

        figure_views = (
            "| 图1 | 直接回答 Q1 | 问题一/模型求解结果与分析 |",
            "| 图2 | 说明 Q2 的约束机制 | 问题二/模型建立；具体小节写作时确定 |",
        )
        for index, row in enumerate(figure_views):
            prefix, mapping = questions[index].split("#### 论文与图表映射\n", 1)
            questions[index] = prefix + "#### 论文与图表映射\n" + mapping.replace("|  |  |  |", row, 1)
        compact = compact.replace(common, introduction + "".join(questions), 1)
        figure_rows = (
            "| 图1 | 观测量缩放结果 | 主结果 | 问题一求解/问题一求解结果.xlsx | 核心结果/x,y | 问题一求解/q1_plot.m | figures/q1_result.svg | y=2*x | final_latex/q1.tex:42 |\n"
            "| 图2 |  | 约束机制 |  |  |  |  | y=2*x 的约束关系 |  |"
        )
        prefix, ledger = compact.split("## 图表证据链\n", 1)
        compact = prefix + "## 图表证据链\n" + ledger.replace("|  |  |  |  |  |  |  |  |  |", figure_rows, 1)
        before = self.mod.split_top_level(compact)
        expanded = self.mod.expand_to_full(compact)
        after = self.mod.split_top_level(expanded)
        for name in before.order:
            with self.subTest(section=name):
                self.assertEqual(before.sections[name], after.sections[name])
        self.assertEqual(self.mod.infer_mode(expanded), "full")
        for fact in (
            shared_formula, shared_algorithm, shared_parameter, shared_citation,
            local_formula, local_algorithm, local_parameter, local_citation,
            *identities, *figure_views, figure_rows,
        ):
            self.assertEqual(expanded.count(fact), 1, fact)
        for number in (1, 2):
            chinese = ("一", "二")[number - 1]
            self.assertIn(f"测试会话消息 approval-{number}", expanded)
            self.assertIn(f"问题{chinese}求解/问题{chinese}求解.py#solve", expanded)
            self.assertIn(f"| 求解工作簿 / Q{number}-REQ-01 | 问题{chinese}求解/问题{chinese}求解结果.xlsx |", expanded)

    def test_old_compact_expansion_does_not_inject_new_shared_facts(self):
        compact = (
            "# 模型论文框架\n- 框架模式: compact\n只保留当前有效项目事实。\n\n"
            "## 当前有效口径\n历史共享说明保持原文。\n\n"
            "## 各问模型与结果\n### Q1：历史模型\n"
            "#### 当前模型口径\ny=2*x；旧批准原话及历史哈希保留。\n"
            "#### 结果摘要\n证据位于旧工作簿/结果表。\n\n"
            "## 图表证据链\n历史图表说明。\n\n"
            "## 待办与缺口\n无。\n"
        )
        before = self.mod.split_top_level(compact)
        after = self.mod.split_top_level(self.mod.expand_to_full(compact))
        for name in before.order:
            self.assertEqual(before.sections[name], after.sections[name])
        self.assertNotIn("### 核心公式 Trace", after.sections["当前有效口径"])

    def test_full_transition_is_idempotent(self):
        expanded = self.mod.expand_to_full(self.mod.instantiate("compact"))
        self.assertEqual(self.mod.transition(expanded, "full"), expanded)

    def test_requirement_plan_and_returned_answer_locations_survive_both_modes(self):
        compact = self.mod.instantiate("compact")
        full = self.mod.instantiate("full")
        common = self.mod.split_top_level(compact).sections["各问模型与结果"]
        self.assertEqual(common, self.mod.split_top_level(full).sections["各问模型与结果"])
        model, results = common.split("\n#### 结果摘要\n", 1)
        self.assertIn("需求编号", model)
        self.assertIn("实现变量/函数与返回值", model)
        self.assertIn("预期工作簿输出/验证位置", model)
        self.assertIn("关键字段、记录键、指标与单位", results)
        plan = "| Q1-REQ-01：各站峰值 | V_peak: max_t c_it | solve()->station_peaks | 站点峰值 | closed |"
        evidence = "| 求解工作簿 / Q1-REQ-01 | 问题一求解结果.xlsx | 站点峰值 | 站点=A/B；峰值=9/7；m3/s |"
        compact = compact.replace("| Q1-REQ-01： |  |  |  | closed / gap |", plan, 1)
        compact = compact.replace("| 求解工作簿 / Q1-REQ-01 |  |  |  |", evidence, 1)
        expanded = self.mod.expand_to_full(compact)
        self.assertIn(plan, expanded)
        self.assertIn(evidence, expanded)
        self.assertEqual(
            self.mod.split_top_level(compact).sections["各问模型与结果"],
            self.mod.split_top_level(expanded).sections["各问模型与结果"],
        )

    def test_full_to_compact_is_fail_closed(self):
        with self.assertRaisesRegex(self.mod.FrameworkInstantiationError, "full->compact"):
            self.mod.transition(self.mod.instantiate("full"), "compact")

    def test_unknown_duplicate_and_mode_inconsistent_compact_fail_closed(self):
        compact = self.mod.instantiate("compact")
        cases = (
            compact + "\n## 私有未登记块\n不要静默保留。\n",
            compact + "\n## 当前有效口径\n重复。\n",
            compact + "\n## 论文整体框架\n不应存在于 compact live framework。\n",
        )
        for text in cases:
            with self.subTest(kind=text[-30:]):
                with self.assertRaises(self.mod.FrameworkInstantiationError):
                    self.mod.expand_to_full(text)

    def test_fenced_fake_h2_is_not_treated_as_a_real_section(self):
        compact = self.mod.instantiate("compact")
        fake = compact.replace(
            "## 待办与缺口",
            "```text\n## 伪标题\n```\n\n## 待办与缺口",
            1,
        )
        parts = self.mod.split_top_level(fake)
        self.assertNotIn("伪标题", parts.sections)
        self.assertIn("待办与缺口", parts.sections)

    def test_cli_defaults_to_compact_and_expands_without_touching_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            compact = root / "framework.md"
            expanded = root / "full.md"
            create = subprocess.run(
                [sys.executable, str(SCRIPT), "new", "--output", str(compact), "--template-smoke"],
                cwd=ROOT, text=True, capture_output=True,
            )
            self.assertEqual(create.returncode, 0, create.stdout + create.stderr)
            self.assertEqual(self.mod.infer_mode(compact.read_text(encoding="utf-8")), "compact")
            transition = subprocess.run(
                [sys.executable, str(SCRIPT), "expand", str(compact), "--output", str(expanded), "--template-smoke"],
                cwd=ROOT, text=True, capture_output=True,
            )
            self.assertEqual(transition.returncode, 0, transition.stdout + transition.stderr)
            self.assertEqual(self.mod.infer_mode(expanded.read_text(encoding="utf-8")), "full")
            self.assertFalse((root / "state").exists())

    def test_bootstrap_exposes_framework_instantiation_entrypoint(self):
        bootstrap = yaml.safe_load(BOOTSTRAP.read_text(encoding="utf-8"))
        self.assertEqual(
            bootstrap["entrypoints"]["instantiate_framework"],
            "python scripts/instantiate_model_paper_framework.py",
        )


if __name__ == "__main__":
    unittest.main()
