from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import read_stage
from resolve_runtime import resolve_runtime


# Each request has a distinct reduction or counterexample the selected source must address.
PACK_CASES = (
    ("mechanism", "explanation", [], ("守恒优先", "移动域先写材料语义", "事件先形式化")),
    ("optimization", "optimization", [], ("单调性与边界最优", "凸性与对偶结构", "排序与交换论证")),
    ("prediction", "prediction", [], ("到时能用哪些信息", "训练标签也是当时可知的", "滚动或扩展窗口")),
    ("evaluation", "evaluation", [], ("求 Pareto 前沿可排除 B", "名次或等级时保留 B", "全部并列最优")),
    ("statistics_ml", "inference", [], ("参数能否由数据识别", "按组、时间或二者共同划分", "各训练折")),
    ("graph_network", "optimization", ["network"], ("资源都可分开时", "拓扑序", "从起点可达且能到终点的负环")),
    ("scheduling", "optimization", ["scheduling"], ("前序图", "交换相邻作业保持可行", "必做作业", "可完整替换")),
    ("game_decision", "optimization", ["game"], ("弱支配允许收益相等", "求全部均衡时保留", "单方偏离")),
    ("simulation", "simulation", [], ("剩余服务时间", "同时事件的顺序", "配对差")),
    ("spatial", "inference", ["spatial"], ("矩阵的行列", "权重矩阵", "模型的空间乘数", "留区验证")),
)


class DomainReductionCuesV930Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()

    def test_classified_route_returns_the_applicable_domain_rules(self):
        for name, objective, structures, decisions in PACK_CASES:
            with self.subTest(pack=name):
                plan = resolve_runtime("model_selection", objective=objective, structures=structures)
                path = f"packs/task/{name}.md"
                self.assertIn(path, plan["packs"])
                first = read_stage.extract(plan, ROOT, self.commit, "read_now", path, chunk_lines=1024)
                self.assertEqual(first["chunk_count"], 1)
                text = first["returned_chunk"]["text"]
                self.assertEqual(text.encode("utf-8"), (ROOT / path).read_bytes())
                for decision in decisions:
                    self.assertIn(decision, text)
                self.assertNotIn("packs/task/advanced_method_gate.md", plan["packs"])

    def test_advanced_method_request_loads_the_three_roles_and_comparison_evidence(self):
        plan = resolve_runtime("advanced_method", objective="optimization", structures=["network"])
        path = "packs/task/advanced_method_gate.md"
        self.assertIn(path, plan["packs"])
        row = read_stage.extract(plan, ROOT, self.commit, "read_now", path, chunk_lines=1024)
        text = row["returned_chunk"]["text"]
        self.assertEqual(text.encode("utf-8"), (ROOT / path).read_bytes())
        for role in ("main_model", "quantitative_comparator", "exploratory_only"):
            self.assertIn(role, text)
        comparator = next(line for line in text.splitlines() if "quantitative_comparator" in line)
        for requirement in ("比较问题", "增加的结构", "计算预算", "共同指标", "结论"):
            self.assertIn(requirement, comparator)
        for check in ("必要性", "变量", "数据", "计算", "解释", "验证", "复现"):
            self.assertIn(f"**{check}**", text)


if __name__ == "__main__":
    unittest.main()
