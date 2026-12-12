import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class TestV717MechanismStructuralValidity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = (ROOT / "modules/02_model_design.md").read_text(encoding="utf-8")
        cls.mechanism = (ROOT / "packs/task/mechanism.md").read_text(encoding="utf-8")
        cls.optimization = (ROOT / "packs/task/optimization.md").read_text(encoding="utf-8")
        cls.algorithm = (ROOT / "packs/artifact/algorithm_flow.md").read_text(encoding="utf-8")
        cls.framework = (ROOT / "templates/model/model_paper_framework.md").read_text(encoding="utf-8")
        cls.taxonomy = (ROOT / "core/task_taxonomy.yaml").read_text(encoding="utf-8")
        cls.numerical = (ROOT / "core/numerical_verification_contract.yaml").read_text(encoding="utf-8")
        cls.approval = (ROOT / "core/model_approval_contract.yaml").read_text(encoding="utf-8")

    def test_design_sends_each_structure_to_its_applicable_section(self):
        for path, source, anchors in (
            ("packs/task/mechanism.md", self.mechanism, ("几何与物理判据", "连续事件的边界定位")),
            ("packs/task/optimization.md", self.optimization, (
                "缩小搜索范围", "稀疏目标与算法选择", "多资源的共同作用", "代理与分解的原模型回算",
            )),
        ):
            for anchor in anchors:
                with self.subTest(anchor=anchor):
                    self.assertTrue(any(path in line and anchor in line for line in self.module.splitlines()))
                    self.assertEqual(source.splitlines().count(f"### {anchor}"), 1)
        for name in ("prediction", "simulation"):
            source = (ROOT / f"packs/task/{name}.md").read_text(encoding="utf-8")
            self.assertIn("mechanism.md#连续事件的边界定位", source)
        scheduling = (ROOT / "packs/task/scheduling.md").read_text(encoding="utf-8")
        for anchor in ("多资源的共同作用", "代理与分解的原模型回算"):
            self.assertIn(f"optimization.md#{anchor}", scheduling)
        self.assertNotIn("G1.5", self.module)
        self.assertNotIn("Mechanism Gate", self.module)

    def test_cross_question_design_reuses_only_real_dependencies(self):
        section = self.module.split("## 选定主模型和对照", 1)[1].split("\n## ", 1)[0]
        for concept in ("前问", "参数、模型或结果", "来源", "边界", "独立"):
            self.assertIn(concept, section)
        self.assertFalse((ROOT / "packs/task/mechanism_shared_kernel.md").exists())
        self.assertFalse((ROOT / "modules/mechanism_shared_kernel.md").exists())

    def test_mechanism_pack_closes_predicate_event_and_stage_boundaries(self):
        geometry, event = self.mechanism.split("### 几何与物理判据", 1)[1].split("### 连续事件的边界定位")
        for concept in ("活动或可见子集", "量词顺序", "无限直线", "射线", "有限线段",
                        "optimization.md#缩小搜索范围", "optimization.md#多资源的共同作用"):
            self.assertIn(concept, geometry)
        for concept in ("首次", "末次", "并集的长度", "局部夹逼", "左右端点更新",
                        "相切可不变号", "两个采样点之间", "停止条件"):
            self.assertIn(concept, event)
        primary, analysis = self.mechanism.split("深化分析（03B）", 1)
        for check in ("守恒残差", "事件端点", "解析解"):
            self.assertIn(check, primary)
        self.assertIn("主工作簿通过验收后", analysis)
        self.assertIn("替代结构", analysis)

    def test_optimization_preserves_claim_limits_and_rechecks_reconstructed_decisions(self):
        reduction, rest = self.optimization.split("### 缩小搜索范围", 1)[1].split("### 稀疏目标与算法选择", 1)
        for concept in ("exact", "proven_sufficient", "heuristic", "全部临界解", "弃置域", "反例"):
            self.assertIn(concept, reduction)
        shared, surrogate = rest.split("### 多资源的共同作用", 1)[1].split("### 代理与分解的原模型回算", 1)
        for concept in ("并集", "交集", "求和", r"\forall x", r"\exists r", "共享容量"):
            self.assertIn(concept, shared)
        recovery, primary = surrogate.split("## 4.", 1)
        for concept in ("恢复完整决策", "原目标", "全部原始硬约束", "部分回算", "遗漏耦合", "代理值"):
            self.assertIn(concept, recovery)
        self.assertIn("约束违反量", primary)
        self.assertIn("主工作簿通过验收后", primary)

    def test_authority_boundaries_are_consumed_not_redefined(self):
        self.assertIn("explicit Human Model Approval gate", self.approval)
        self.assertIn("hidden_coupling_or_invalid_decoupling", self.approval)
        self.assertIn("local_property_misstated_as_global", self.approval)
        normalized_numerical = " ".join(self.numerical.split())
        self.assertIn(
            "single field-level authority for intrinsic numerical validity",
            normalized_numerical,
        )
        self.assertIn(
            "result analysis after the primary workbook is accepted",
            normalized_numerical,
        )
        for token in (
            "requires_equivalent_predicate_check",
            "requires_event_topology_check",
            "requires_objective_landscape_probe",
        ):
            self.assertNotIn(token, self.taxonomy)
            self.assertNotIn(token, self.numerical)
            self.assertNotIn(token, self.approval)

    def test_algorithm_flow_consumes_but_does_not_redefine_model_authority(self):
        self.assertIn("../task/mechanism.md#连续事件的边界定位", self.algorithm)
        self.assertIn("../task/optimization.md", self.algorithm)
        for token in (
            "exact / proven_sufficient / heuristic",
            "局部 bracket",
            "端点更新",
            "solver applicability probe",
            "original-model reevaluation",
        ):
            self.assertIn(token, self.algorithm)
        self.assertIn("按真实实现排列判定、更新与返回", self.algorithm)

    def test_framework_persists_only_current_project_structural_facts(self):
        prompt = self.framework.split("**机理/几何结构有效性（按需）**", 1)[1].split("**模型挑战与人工锁模**", 1)[0]
        for heading in ("几何与物理判据", "连续事件的边界定位"):
            self.assertIn(f"packs/task/mechanism.md#{heading}", prompt)
            self.assertIn(f"### {heading}", self.mechanism)
        for label in ("Physical event /", "Multi-resource composition：", "Event topology："):
            self.assertNotIn(label, self.framework)
        self.assertIn("框架版本：`v0.8-project-memory`", self.framework)
        self.assertNotIn("MECHANISM_REVIEW.md", self.framework)

    def test_first_round_does_not_expand_taxonomy_or_numerical_schema(self):
        forbidden_capabilities = (
            "requires_equivalent_predicate_check",
            "requires_event_topology_check",
            "requires_objective_landscape_probe",
        )
        for token in forbidden_capabilities:
            self.assertNotIn(token, self.taxonomy)
            self.assertNotIn(token, self.numerical)

    def test_solver_probe_has_no_universal_numeric_switch_thresholds(self):
        combined = self.module + "\n" + self.optimization
        for forbidden in (
            "rho_plus <",
            "rho+ <",
            "rho_g <",
            "维数 > 20",
            "0.05 → DE",
            "0.10 → GA",
        ):
            self.assertNotIn(forbidden, combined)
        suitability = self.optimization.split("### 稀疏目标与算法选择", 1)[1].split("\n## ", 1)[0]
        for condition in ("可行点稀少", "局部梯度", "阈值依据", "回退条件", "本题的精度和代价",
                          "用户运行已批准", "模型审查和批准"):
            self.assertIn(condition, suitability)

    def test_no_new_standalone_mechanism_architecture_is_introduced(self):
        for relative in (
            "MECHANISM_REVIEW.md",
            "MECHANISM_STRUCTURE.md",
            "mechanism_structure.yaml",
            "state/mechanism_structure.yaml",
            "packs/task/mechanism_structure_reducer.md",
            "modules/mechanism_structure_reducer.md",
        ):
            self.assertFalse((ROOT / relative).exists(), relative)


if __name__ == "__main__":
    unittest.main()
