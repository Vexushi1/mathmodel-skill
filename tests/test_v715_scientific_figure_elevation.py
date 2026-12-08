import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class TestV715ScientificFigureElevation(unittest.TestCase):
    def test_primary_solve_captures_current_run_evidence_without_eating_analysis(self):
        primary = (ROOT / "modules/03_solve_validate.md").read_text(encoding="utf-8")
        analysis = (ROOT / "modules/03_result_analysis.md").read_text(encoding="utf-8")
        capture = primary.split("## 计算并保存每个必答量", 1)[1].split("\n## ", 1)[0]
        for evidence in ("候选可行解", "迭代轨迹", "对象和时刻", "按样本保存观测、预测、残差"):
            self.assertIn(evidence, capture)
        experiments = analysis.split("## 验收实验与原始记录", 1)[1].split("\n## ", 1)[0]
        for evidence in ("临界点前后状态", "实际设置", "实例或重复", "停止原因"):
            self.assertIn(evidence, experiments)
        self.assertIn("冻结主求解入口和源码依赖", analysis)
        self.assertIn("独立深化入口", analysis)

    def test_starters_request_evidence_ready_outputs(self):
        starter_dir = ROOT / "templates/code/starter"
        for name in ("optimization.py", "prediction.py", "simulation.py", "classification.py", "evaluation.py"):
            text = (starter_dir / name).read_text(encoding="utf-8")
            self.assertIn("Primary Evidence Capture", text, name)
        readme = (starter_dir / "README.md").read_text(encoding="utf-8")
        primary, analysis = readme.split("## 单独运行深化分析", 1)
        for cue in ("PQS", "状态、约束、轨迹或残差", "停止证据", "validate_answer_tables"):
            self.assertIn(cue, primary)
        self.assertIn("主工作簿验收后冻结主入口及依赖", analysis)
        decisions = [line for line in analysis.splitlines() if line.startswith("- ")]
        self.assertEqual(len(decisions), 2)
        self.assertIn("`not_required`", decisions[0])
        self.assertIn("result_analysis_requirement_reason", decisions[0])
        self.assertNotIn("结果深化分析.py", decisions[0])
        for cue in ("`required`", "问题一结果深化分析.py", "沿用项目数值后端", "primary_workbook_sha256"):
            self.assertIn(cue, decisions[1])
        self.assertIn("参数敏感性", analysis)
        self.assertIn("modules/04_figure_evidence.md", readme)

    def test_core_allows_simple_figures_and_requires_real_complementary_evidence(self):
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        selection = module.split("## 选择图型和版式", 1)[1].split("\n## ", 1)[0]
        self.assertIn("单线、点图、条形或表已说清就采用", selection)
        for condition in ("共同回答一个问题", "坐标和统计口径相容", "各部分能提供不同信息",
                          "有可核对的区间、配对、阈值或分组依据"):
            self.assertIn(condition, selection)
        portfolio = module.split("## 将批准图片写入论文", 1)[1]
        for condition in ("找到证据", "失败样本", "比较尺度", "删除重复表达", "取得真实来源"):
            self.assertIn(condition, portfolio)
        self.assertNotIn("明明有更丰富证据，却只用一个普通柱状图", module)

    def test_chart_families_describe_the_evidence_needed_for_optional_layers(self):
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        cases = {
            "分布与样本": ("原始点", "中位数", "四分位距", "小提琴", "带宽"),
            "拟合与预测": ("同一对象键", "等值线", "实际计算", "预测区间才画带"),
            "时间与状态轨迹": ("缺测", "区间带仅连接", "缺带处仍保留有效中心值"),
            "参数响应与可行域": ("规则网格", "热力图", "等值线", "可行侧"),
            "优化与权衡": ("全部候选", "Pareto", "推荐点", "局部视图"),
            "空间与网络": ("按真实数据叠加路径", "边界", "数值源"),
            "比较与指标矩阵": ("唯一对象键配对", "单列未配对样本", "不可直接相连"),
        }
        for heading, requirements in cases.items():
            section = chart.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
            with self.subTest(heading=heading):
                for requirement in requirements:
                    self.assertIn(requirement, section)
        self.assertIn("同一组点连成线仍是一份数据", chart)

    def test_matlab_guidance_separates_evidence_choice_from_implementation(self):
        readme = (ROOT / "templates/matlab/README.md").read_text(encoding="utf-8")
        self.assertIn("modules/04_figure_evidence.md", readme)
        self.assertIn("figure/chart_selection.md#按证据选图", readme)
        self.assertIn("figure/figure_enhancement_patterns.md", readme)
        self.assertIn("线和点属于同一对象", readme)
        self.assertNotIn("优先 Composite Encoding", readme)
        for name in ("q1_plot.m", "data_process.m"):
            script = (ROOT / "templates/matlab" / name).read_text(encoding="utf-8")
            with self.subTest(name=name):
                self.assertIn("modules/04_figure_evidence.md", script)
                self.assertNotIn("按 Evidence Structure 升级", script)

    def test_explicit_legacy_palette_remains_available_without_authority_default(self):
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        profile = (ROOT / "templates/matlab/hsk_publication_profile.m").read_text(encoding="utf-8")
        style = (ROOT / "templates/matlab/hsk_apply_scientific_style.m").read_text(encoding="utf-8")
        for token in ("#1478FF", "#F04444", "#16B364", "#F79009", "#7A5AF8"):
            self.assertIn(token, profile)
        chart = (ROOT / "templates/figure/chart_selection.md").read_text(encoding="utf-8")
        self.assertIn("相同对象在全篇用一致的编码", module)
        self.assertIn("仅以红绿区分类别", chart)
        self.assertIn('profile (1,1) string = ""', profile)
        self.assertIn("palette.brightBlue = [20, 120, 255] / 255", profile)
        self.assertIn("palette.vividRed = [240, 68, 68] / 255", profile)
        self.assertIn("palette.lightGray", profile)
        self.assertIn("spec = hsk_publication_profile(profile)", style)

    def test_formal_titles_and_data_honesty_are_unchanged(self):
        module = (ROOT / "modules/04_figure_evidence.md").read_text(encoding="utf-8")
        q1 = (ROOT / "templates/matlab/q1_plot.m").read_text(encoding="utf-8")
        process = (ROOT / "templates/matlab/data_process.m").read_text(encoding="utf-8")
        self.assertIn("正式图片不加总标题", module)
        self.assertIn("连续平滑限于连续模型或实际输出的连续网格", module)
        for text in (q1, process):
            code = "\n".join(line.split("%", 1)[0] for line in text.splitlines())
            self.assertNotIn("title(", code)
            self.assertNotIn("sgtitle(", code)
            self.assertIn("grid(ax, gridMode)", text)

    def test_figure_contract_records_scientific_decision_not_style_sprawl(self):
        contract = (ROOT / "templates/figure/result_figure_contract.md").read_text(encoding="utf-8")
        for token in (
            "Available evidence dimensions",
            "Evidence structure",
            "Figure level",
            "Candidate visual structures",
            "Selected visual structure",
            "Basic-form challenge",
            "Composite encoding",
            "Scientific Rendering Profile",
            "Scientific value rationale",
            "Rejected alternatives",
        ):
            self.assertIn(token, contract)
        self.assertIn("不记录 inset 坐标、透明度等 Python/MATLAB 实现参数", contract)
        self.assertIn("不作质量排序，任一级均可承担核心论证", contract)
        self.assertIn("不凑第二候选", contract)
        self.assertIn("复合形式不自动代表通过", contract)
        self.assertIn("没有实际区间不画带", contract)
        self.assertIn("不补造比较", contract)


if __name__ == "__main__":
    unittest.main()
