import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import artifact_fingerprint
import stage_code
from tests.current_receipt_fixture import (
    deliver_stage, file_hash, instantiate_stage, load_state,
    promote_stage, run_python_stage, save_state,
)


def load_syncer():
    import sync_project

    return sync_project


def append_sheet(book: Workbook, title: str, headers, row):
    if len(book.sheetnames) == 1 and book.active.max_row == 1 and book.active["A1"].value is None:
        ws = book.active
        ws.title = title
        ws.delete_rows(1, 1)
    else:
        ws = book.create_sheet(title)
    ws.append(list(headers))
    ws.append(list(row))


def write_solution(path: Path, *, constraint=False, out_of_sample=False, objective="optimization"):
    book = Workbook()
    append_sheet(book, "运行配置", ["项目", "值"], ["stage", "primary"])
    append_sheet(book, "核心指标", ["指标", "数值"], ["目标值", 1.0])
    append_sheet(book, "数据审计", ["等级", "检查项", "信息", "处理方式"], ["Info", "完整性", "通过", "无需处理"])
    append_sheet(book, "主结果质量门", ["检查项", "是否通过", "证据"], ["收敛", True, "达到终止条件"])
    if objective == "optimization":
        append_sheet(book, "推荐方案", ["方案"], ["A"])
    if constraint:
        append_sheet(book, "约束违反检查", ["约束编号", "约束含义", "违反量", "容差", "是否满足"], ["C1", "容量", 0.0, 1e-8, "是"])
    if out_of_sample:
        append_sheet(book, "外样本验证", ["划分或窗口", "指标", "数值"], ["测试集", "MAE", 0.1])
    book.save(path)


def write_analysis(path: Path):
    book = Workbook()
    append_sheet(book, "运行配置", ["项目", "值"], ["stage", "analysis"])
    append_sheet(book, "分析设计", ["风险来源", "分析问题", "方法", "指标", "通过标准"], ["局部最优", "算法是否一致", "多算法", "目标差异", "小于1%"])
    append_sheet(book, "算法一致性", ["算法", "重复编号", "目标值", "是否可行"], ["A", 1, 1.0, True])
    append_sheet(book, "结论稳定性汇总", ["核心结论", "分析方法", "稳定范围", "是否保持"], ["方案A最优", "多算法", "三种算法", True])
    book.save(path)


def capabilities(**overrides):
    values = {
        "has_explicit_constraints": False,
        "requires_feasibility_check": False,
        "requires_equilibrium_residual": False,
        "requires_conservation_residual": False,
        "requires_discretization_check": False,
        "requires_convergence_diagnostic": False,
        "requires_out_of_sample_validation": False,
        "requires_uncertainty_quantification": False,
        "requires_leakage_check": False,
        "requires_calibration_check": False,
        "requires_identifiability_check": False,
    }
    values.update(overrides)
    return values


def framework_text() -> str:
    return (
        "# 模型论文框架\n\n> 本文件只保留当前有效版本。\n\n"
        "- 最近同步：`design`\n- 最近同步时间：`x`\n- 当前状态：`current`\n\n"
        "## 当前有效口径\n\n### Terminology Registry\n\n### Numeric Profile\n\n"
        "## 各问模型与结果\n\n### Q1\n\n## 图表证据链\n\n## 待办与缺口\n"
    )


def write_state(root: Path, status="designed", caps=None, phase="model_design", validated=None):
    state_dir = root / "state"
    state_dir.mkdir(exist_ok=True)
    solved = status in {"solved", "analyzed", "validated", "written", "completed"}
    analyzed = status in {"analyzed", "validated", "written", "completed"}
    payload = {
        "project": {"competition": "测试", "problem": "A", "current_phase": phase, "evidence_format": "2.0.0"},
        "requirements": {"total": 0, "completed": [], "pending": []},
        "decisions": {},
        "plotting": {"backend": "matlab", "selection_reason": "全题数值图采用 MATLAB"},
        "subproblems": {
            "Q1": {
                "status": status,
                "selected_model": "测试模型",
                "classification": {"objective": "optimization", "structures": []},
                "capabilities": caps or capabilities(),
                "result_quality_status": "passed" if solved else "pending",
                "result_analysis_status": "passed" if analyzed else "pending",
                "result_summary_status": "current" if solved else "pending",
                "result_summary_anchor": "### Q1" if solved else "",
                "framework_section": "### Q1",
                "artifacts_stale": False,
                "stale_layers": [],
                "evidence": ["evidence"] if status in {"validated", "written", "completed"} else [],
                "analysis_methods": ["算法一致性"] if analyzed else [],
                "artifact_hashes": {},
                "validated_artifact_hashes": validated or {},
                "optimality_claim": "none",
            }
        },
        "variables": {"locked": [], "source": {}},
        "artifacts": {"code": [], "results": [], "figures": [], "papers": []},
        "paper_framework": {
            "path": "模型论文框架.md", "version": "v0.8-project-memory", "mode": "compact", "sync_status": "current",
            "last_sync_scope": "design", "proposition_count": 0,
            "proposition_status": "not_assessed", "propositions": [],
            "paper_fragments": [{"id": "paper.result.q1", "kind": "question_result_text", "scope": "Q1",
                                 "depends_on": ["Q1.solution_workbook"], "anchor": "### Q1", "status": "current"}],
        },
        "risks": [],
        "next_gate": {"module": "solve_validate", "condition": "test"},
    }
    (state_dir / "project_state.yaml").write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


def write_code(path: Path, marker=0):
    source = path.read_text(encoding="utf-8") if path.exists() else ""
    if "RUN_CONFIG" in source:
        path.write_text(source + f"\nSOURCE_MARKER = {marker}\n", encoding="utf-8", newline="\n")
    else:
        path.write_text(f"def main():\n    return {marker}\n\nif __name__ == '__main__':\n    main()\n", encoding="utf-8")


def setup_project(
    root: Path,
    *,
    status="designed",
    caps=None,
    phase="model_design",
    include_solution=True,
    include_analysis=True,
    include_analysis_code=True,
):
    root = root.resolve()
    result = root / "问题一求解"
    result.mkdir(parents=True)
    (root / "input.json").write_text("{}", encoding="utf-8")
    (root / "模型论文框架.md").write_text(framework_text(), encoding="utf-8")
    write_state(root, status="designed", caps=caps, phase="solve_validate")
    state = load_state(root)
    state["execution"] = {"solver_backend": "python", "solver_backend_selection_reason": "Whole-problem fixture"}
    state["preprocessing"] = {"decision": "not_needed", "status": "not_applicable", "quality_status": "not_applicable"}
    state["data"] = {"active_source_mode": "raw", "sources": [{"name": "samples", "path": "input.json", "role": "raw"}]}
    save_state(root, state)
    template = ROOT / "tests/fixtures/current_control_stage.py"
    primary, config, _ = instantiate_stage(root, template, "问题一求解/问题一求解.py", updates={
        "input_roles": [{"role": "samples", "kind": "raw", "format": "bytes"}],
    })
    primary.write_text(primary.read_text(encoding="utf-8").replace(
        "CONTROL_CAPABILITIES = {}", "CONTROL_CAPABILITIES = " + repr(caps or {})),
        encoding="utf-8", newline="\n")
    deliver_stage(root, primary)
    solved = status in {"solved", "analyzed", "validated", "written", "completed"}
    analyzed = status in {"analyzed", "validated", "written", "completed"}
    if solved:
        candidate = run_python_stage(root, primary, {"samples": "input.json"})
        issues, _, state = promote_stage(root, candidate)
        if issues:
            raise ValueError(issues)
    elif include_solution:
        write_solution(result / "问题一求解结果.xlsx", constraint=bool((caps or {}).get("has_explicit_constraints")),
                       out_of_sample=bool((caps or {}).get("requires_out_of_sample_validation")))

    analysis_code = result / "问题一结果深化分析.py"
    if include_analysis_code or analyzed:
        primary_path = result / "问题一求解结果.xlsx"
        updates = {**config, "stage": "analysis", "expected_workbook": "问题一求解/问题一结果深化分析.xlsx",
                   "primary_workbook": "问题一求解/问题一求解结果.xlsx",
                   "primary_workbook_sha256": file_hash(primary_path) if primary_path.is_file() else "0" * 64,
                   "ordinary_experiments": [{"id": "algorithm-a", "method": "算法一致性",
                                             "target": "算法是否一致", "claim": "方案A"}]}
        analysis_code, _, _ = instantiate_stage(root, template, "问题一求解/问题一结果深化分析.py", updates=updates)
    if analyzed:
        state = load_state(root)
        state["subproblems"]["Q1"].update(
            analysis_methods=["算法一致性"], result_analysis_requirement_reason="Synthetic algorithm consistency review")
        save_state(root, state)
        deliver_stage(root, analysis_code)
        candidate = run_python_stage(root, analysis_code, {"samples": "input.json"})
        issues, _, state = promote_stage(root, candidate)
        if issues:
            raise ValueError(issues)
    elif include_analysis:
        write_analysis(result / "问题一结果深化分析.xlsx")

    state = load_state(root)
    entry = state["subproblems"]["Q1"]
    state["project"]["current_phase"] = phase
    if entry.get("artifacts_stale"):
        for fragment in state["paper_framework"]["paper_fragments"]:
            fragment["status"] = "stale"
    entry["status"] = status
    if solved:
        entry.update(result_summary_status="current", result_summary_anchor="### Q1")
    if status in {"validated", "written", "completed"}:
        entry.update(evidence=["evidence"])
    save_state(root, state)
    for enabled, path in ((include_solution, result / "问题一求解结果.xlsx"),
                          (include_analysis, result / "问题一结果深化分析.xlsx"),
                          (include_analysis_code, analysis_code)):
        if not enabled:
            path.unlink(missing_ok=True)
    return result


class TestSyncProject(unittest.TestCase):
    def test_table_only_sync_keeps_plotting_unselected_and_script_hashes_absent(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            setup_project(root, status="designed", phase="solve_validate", include_solution=False,
                          include_analysis=False, include_analysis_code=False)
            state = load_state(root)
            state.pop("plotting")
            save_state(root, state)
            report = syncer.synchronize(root, write=True, delivery_scope="code")
            self.assertEqual(report["issues"], [])
            updated = load_state(root)
            self.assertNotIn("plotting", updated)
            entry = updated["subproblems"]["Q1"]
            for field in ("matlab_script", "plot_script"):
                self.assertNotIn(field, entry)
                self.assertNotIn(field, entry["artifact_hashes"])
                self.assertNotIn(field, entry["validated_artifact_hashes"])

    def test_direct_preflight_rejects_raw_duplicate_state_before_scoping(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            write_state(root)
            framework = root / "模型论文框架.md"
            framework.write_text(framework_text(), encoding="utf-8")
            path = root / "state/project_state.yaml"
            path.write_text(path.read_text(encoding="utf-8").replace(
                "subproblems:\n", "subproblems: {}\nsubproblems:\n", 1), encoding="utf-8")
            before = path.read_bytes()
            output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
            for scope in (None, ["Q1"]):
                with self.subTest(question_scope=scope):
                    with self.assertRaisesRegex(ValueError, "subproblems"):
                        syncer.contract_preflight_issues(root, "design", path, framework, output,
                                                         question_scope=scope)
            self.assertEqual(path.read_bytes(), before)

    def test_candidate_snapshot_uses_source_ids_after_all_rows_for_one_experiment_are_removed(self):
        from openpyxl import load_workbook
        from tests import test_user_execution_contract as execution

        fixture = execution.UserExecutionContractTests()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture.accept_primary(root, fixture.make_project(root))
            fixture.activate_analysis(root)
            experiments = [{"id": key, "method": "参数敏感性", "target": f"测试 {key}", "claim": f"{key} 稳定"}
                           for key in ("a", "b")]
            code = fixture.make_analysis_code(root, experiments=experiments)
            problems, config = execution.CODE.validate_script(root, code, "analysis")
            self.assertEqual(problems, [])
            execution.CODE.update_state(root, config, code)
            entry = fixture.read_state(root)["subproblems"]["Q1"]
            path = fixture.make_analysis_workbook(root, code)
            schema = yaml.safe_load((ROOT / "core/workbook_schema.yaml").read_text(encoding="utf-8"))
            validate = load_syncer().PROJECT_SNAPSHOT._validate_workbook
            self.assertEqual(validate(path, "result_analysis", schema, entry, project_root=root), [])
            book = load_workbook(path)
            for sheet in ("分析设计", "参数敏感性", "结论稳定性汇总"):
                book[sheet].delete_rows(3)
            book.save(path)
            book.close()
            issues = validate(path, "result_analysis", schema, entry, project_root=root)
            self.assertTrue(any("b 稳定" in issue and "观测" in issue for issue in issues), issues)

    def test_discovers_artifacts_writes_report_and_final_framework_hash(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            result = setup_project(root)
            (result / "q1_plot.m").write_text('readcell("问题一求解结果.xlsx");', encoding="utf-8")
            report = syncer.synchronize(root, write=True, delivery_scope="design")
            self.assertIn("Q1", report["questions"])
            self.assertTrue((root / "sync_report.yaml").is_file())
            updated = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
            actual_hash = syncer.sha256_file(root / "模型论文框架.md")
            self.assertEqual(updated["paper_framework"]["sha256"], actual_hash)
            self.assertEqual(report["framework_hash"], actual_hash)

    def test_designed_project_does_not_require_workbooks(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "模型论文框架.md").write_text(framework_text(), encoding="utf-8")
            write_state(root, status="designed", phase="model_design")
            report = syncer.synchronize(root, write=False)
            self.assertFalse(any("缺少标准" in issue for issue in report["issues"]))

    def test_formal_code_scope_passes_with_primary_code_only(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            setup_project(root, status="designed", phase="solve_validate", include_solution=False, include_analysis=False, include_analysis_code=False)
            report = syncer.synchronize(root, write=False, delivery_scope="code")
            self.assertEqual(report["delivery_scope"], "code")
            self.assertFalse(report["issues"])

    def test_solve_phase_defaults_to_code_scope(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            setup_project(root, status="designed", phase="solve_validate", include_solution=False, include_analysis=False, include_analysis_code=False)
            report = syncer.synchronize(root, write=False)
            self.assertEqual(report["delivery_scope"], "code")

    def test_solved_project_does_not_require_analysis_before_formal_results_delivery(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            setup_project(root, status="solved", phase="solve_validate", include_analysis=False, include_analysis_code=False)
            report = syncer.synchronize(root, write=False)
            self.assertFalse(any("结果深化分析" in issue for issue in report["issues"]))

    def test_analyzed_project_requires_result_analysis_workbook(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            setup_project(root, status="analyzed", phase="result_analysis", include_analysis=False)
            report = syncer.synchronize(root, write=False)
            self.assertTrue(any("缺少标准结果深化分析工作簿" in issue for issue in report["issues"]))

    def test_formal_results_scope_requires_analysis_code_and_workbook(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            setup_project(root, status="solved", phase="solve_validate", include_analysis=False, include_analysis_code=False)
            report = syncer.synchronize(root, write=False, delivery_scope="results")
            self.assertTrue(any("结果深化分析" in issue for issue in report["issues"]))
            self.assertTrue(any("缺少标准结果深化分析脚本" in issue for issue in report["issues"]))

    def test_capability_required_sheet_is_enforced(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            caps = capabilities(requires_out_of_sample_validation=True)
            result = setup_project(root, status="solved", caps=caps, phase="solve_validate", include_analysis=False, include_analysis_code=False)
            write_solution(result / "问题一求解结果.xlsx", out_of_sample=False)
            report = syncer.synchronize(root, write=False)
            self.assertTrue(report["issues"], report)

    def test_solution_hash_change_invalidates_quality_and_analysis(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            result = setup_project(root, status="analyzed", phase="result_analysis")
            initial = syncer.synchronize(root, write=False)
            current = initial["questions"]["Q1"]["artifact_hashes"]
            state_path = root / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            state["subproblems"]["Q1"]["artifact_hashes"] = current
            state["subproblems"]["Q1"]["validated_artifact_hashes"] = current
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
            write_solution(result / "问题一求解结果.xlsx")
            book = Workbook()
            append_sheet(book, "运行配置", ["项目", "值"], ["stage", "primary"])
            append_sheet(book, "核心指标", ["指标", "数值"], ["目标值", 2.0])
            append_sheet(book, "数据审计", ["等级", "检查项", "信息", "处理方式"], ["Info", "完整性", "通过", "无需处理"])
            append_sheet(book, "主结果质量门", ["检查项", "是否通过", "证据"], ["收敛", True, "通过"])
            append_sheet(book, "推荐方案", ["方案"], ["B"])
            book.save(result / "问题一求解结果.xlsx")
            report = syncer.synchronize(root, write=True)
            entry = yaml.safe_load(state_path.read_text(encoding="utf-8"))["subproblems"]["Q1"]
            self.assertEqual(report["stale_questions"], ["Q1"])
            self.assertIn("solution_workbook", entry["stale_layers"])
            self.assertEqual(entry["result_quality_status"], "pending")
            self.assertEqual(entry["result_analysis_status"], "pending")

    def test_analysis_code_change_only_invalidates_analysis_chain(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            result = setup_project(root, status="analyzed", phase="result_analysis")
            initial = syncer.synchronize(root, write=False)
            snapshot = initial["questions"]["Q1"]
            state_path = root / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            entry = state["subproblems"]["Q1"]
            entry["artifact_hashes"] = snapshot["artifact_hashes"]
            entry["validated_artifact_hashes"] = snapshot["artifact_hashes"]
            entry["primary_code_sha256"] = snapshot["primary_code_sha256"]
            entry["analysis_code_sha256"] = snapshot["analysis_code_sha256"]
            entry["result_quality_status"] = "passed"
            entry["result_analysis_status"] = "passed"
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
            write_code(result / "问题一结果深化分析.py", marker=9)
            report = syncer.synchronize(root, write=True)
            updated = yaml.safe_load(state_path.read_text(encoding="utf-8"))["subproblems"]["Q1"]
            self.assertEqual(report["questions"]["Q1"]["artifact_hashes"]["primary_code"], snapshot["artifact_hashes"]["primary_code"])
            self.assertEqual(updated["result_quality_status"], "passed")
            self.assertEqual(updated["result_analysis_status"], "pending")
            self.assertIn("result_analysis_workbook", updated["stale_layers"])
            self.assertNotIn("solution_workbook", updated["stale_layers"])

    def test_figure_scope_accepts_caption_owned_title_policy(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            result = setup_project(root, status="analyzed", phase="figure_evidence")
            (result / "q1_plot.m").write_text('readcell("问题一求解结果.xlsx");', encoding="utf-8")
            report = syncer.synchronize(root, write=False, delivery_scope="figures")
            self.assertFalse(any("title或sgtitle" in issue for issue in report["issues"]), report)
            self.assertFalse(report["questions"]["Q1"]["matlab_has_title"])

    def test_figure_scope_rejects_embedded_total_title(self):
        syncer = load_syncer()
        for call in ('title(gca, "结果")', 'sgtitle("结果")'):
            with self.subTest(call=call), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                result = setup_project(root, status="analyzed", phase="figure_evidence")
                (result / "q1_plot.m").write_text(
                    f'readcell("问题一求解结果.xlsx"); {call};',
                    encoding="utf-8",
                )
                report = syncer.synchronize(root, write=False, delivery_scope="figures")
                self.assertTrue(any("不得设置整体title或sgtitle" in issue for issue in report["issues"]), report)
                self.assertTrue(report["questions"]["Q1"]["matlab_has_title"])

    def test_matlab_title_in_comment_is_not_executable_title(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            result = setup_project(root, status="analyzed", phase="figure_evidence")
            (result / "q1_plot.m").write_text(
                '% title(gca, "仅注释示例");\nreadcell("问题一求解结果.xlsx");',
                encoding="utf-8",
            )
            report = syncer.synchronize(root, write=False, delivery_scope="figures")
            self.assertFalse(report["questions"]["Q1"]["matlab_has_title"])
            self.assertFalse(any("不得设置整体title或sgtitle" in issue for issue in report["issues"]), report)

    def test_figure_scope_checks_declared_export(self):
        syncer = load_syncer()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            result = setup_project(root, status="analyzed", phase="figure_evidence")
            (result / "q1_plot.m").write_text(
                'readcell("问题一求解结果.xlsx"); exportgraphics(gca, "图表/missing.png");',
                encoding="utf-8",
            )
            report = syncer.synchronize(root, write=False, delivery_scope="figures")
            self.assertTrue(any("声明导出的图不存在" in issue for issue in report["issues"]))


if __name__ == "__main__":
    unittest.main()
