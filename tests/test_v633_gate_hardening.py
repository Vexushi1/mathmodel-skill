import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from tests.current_receipt_fixture import load_state, save_state
from tests.test_sync_project import setup_project as current_project

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


SYNC = load_module("sync_v633", ROOT / "scripts/sync_project.py")
SCHEMA = yaml.safe_load((ROOT / "core/workbook_schema.yaml").read_text(encoding="utf-8"))


def capabilities():
    return {name: False for name in SCHEMA["capability_contract"]["allowed"]}


def framework_text() -> str:
    return (
        "# 模型论文框架\n\n"
        "> 本文件只保留当前有效版本。\n\n"
        "- 最近同步：`design`\n"
        "- 最近同步时间：`x`\n"
        "- 当前状态：`current`\n\n"
        "## 当前有效口径\n\n"
        "### Terminology Registry\n\n### Numeric Profile\n\n"
        "## 各问模型与结果\n\n"
        "### Q1\n\n"
        "## 图表证据链\n\n"
        "## 待办与缺口\n"
    )


def write_state(root: Path, *, status="designed", phase="model_design", stale=False):
    (root / "state").mkdir(parents=True, exist_ok=True)
    solved = status in {"solved", "analyzed", "validated", "written", "completed"}
    analyzed = status in {"analyzed", "validated", "written", "completed"}
    payload = {
        "project": {"competition": "测试", "problem": "A", "current_phase": phase, "evidence_format": "2.0.0"},
        "requirements": {"total": 0, "completed": [], "pending": []},
        "decisions": {},
        "subproblems": {
            "Q1": {
                "status": status,
                "selected_model": "测试模型",
                "classification": {"objective": "optimization", "structures": []},
                "capabilities": capabilities(),
                "result_quality_status": "passed" if solved else "pending",
                "result_analysis_status": "passed" if analyzed else "pending",
                "framework_section": "### Q1",
                "result_summary_status": "stale" if stale else "current" if solved else "pending",
                "result_summary_anchor": "### Q1" if solved else "",
                "artifacts_stale": stale,
                "stale_layers": ["primary_code"] if stale else [],
                "analysis_methods": ["算法一致性"] if analyzed else [],
                "artifact_hashes": {"primary_code": "a" * 64} if stale else {},
                "validated_artifact_hashes": {"primary_code": "b" * 64} if stale else {},
                "evidence": ["evidence"] if status in {"validated", "written", "completed"} else [],
                "optimality_claim": "none",
            }
        },
        "variables": {"locked": [], "source": {}},
        "paper_framework": {
            "path": "模型论文框架.md",
            "version": "v0.8-project-memory",
            "mode": "compact",
            "sync_status": "current",
            "last_sync_scope": "design",
            "proposition_count": 0,
            "proposition_status": "not_assessed",
            "propositions": [],
        },
        "artifacts": {"code": [], "results": [], "figures": [], "papers": []},
        "risks": [],
        "next_gate": {"module": "solve_validate", "condition": "test"},
    }
    path = root / "state/project_state.yaml"
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def setup_project(root: Path, *, status="designed", phase="model_design", stale=False):
    result = current_project(root, status=status, phase=phase)
    if stale:
        state = load_state(root)
        state["subproblems"]["Q1"].update(
            artifacts_stale=True, stale_layers=["primary_code"], result_summary_status="stale"
        )
        for fragment in state["paper_framework"]["paper_fragments"]:
            fragment["status"] = "stale"
        save_state(root, state)
    return result


class TestV633GateHardening(unittest.TestCase):
    def test_empty_state_and_arbitrary_framework_fail_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "state").mkdir()
            (root / "state/project_state.yaml").write_text("{}\n", encoding="utf-8")
            (root / "模型论文框架.md").write_text("任意内容\n", encoding="utf-8")
            report = SYNC.synchronize(root, write=False, delivery_scope="design")
            joined = "\n".join(report["issues"])
            self.assertIn("项目状态校验", joined)
            self.assertIn("模型论文框架校验", joined)

    def test_figures_scope_cannot_be_bypassed_by_designed_status(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            setup_project(root, status="designed", phase="model_design")
            report = SYNC.synchronize(root, write=False, delivery_scope="figures")
            joined = "\n".join(report["issues"])
            self.assertIn("图表交付缺少MATLAB脚本", joined)

    def test_sync_never_clears_existing_stale(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            setup_project(root, status="designed", phase="model_design", stale=True)
            SYNC.synchronize(root, write=True, delivery_scope="design")
            state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
            self.assertTrue(state["subproblems"]["Q1"]["artifacts_stale"])
            self.assertEqual(state["paper_framework"]["sync_status"], "current")
            self.assertEqual(state["paper_framework"]["paper_fragments"][0]["status"], "stale")

    def test_manifest_references_output_contract_stage_requirements(self):
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_text(encoding="utf-8"))
        output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_text(encoding="utf-8"))
        gate = manifest["utility_gates"]["project_sync"]
        self.assertNotIn("stage_requirements", gate)
        self.assertEqual(
            gate["stage_requirements_source"],
            "core/output_contract.yaml#project_sync.stage_requirements",
        )
        self.assertEqual(output["project_sync"]["stage_requirements_semantics"], "exact_scope")

    def test_figure_scope_accepts_colocated_matlab_without_evidence_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = setup_project(root, status="analyzed", phase="figure_evidence")
            (result / "q1_plot.m").write_text(
                'primary = readcell("问题一求解结果.xlsx");\n'
                'analysis = readcell("问题一结果深化分析.xlsx");\n'
                'title(gca, "结果");\n',
                encoding="utf-8",
            )
            report = SYNC.synchronize(root, write=True, delivery_scope="figures")
            self.assertFalse(any("图表交付缺少MATLAB脚本" in issue for issue in report["issues"]))
            self.assertFalse((result / "figure_evidence.yaml").exists())
            state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
            evidence = state["subproblems"]["Q1"].get("evidence", [])
            self.assertFalse(any(str(item).endswith("figure_evidence.yaml") for item in evidence))

    def test_latex_scope_uses_exact_contract_not_cumulative_results(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "模型论文框架.md").write_text(framework_text(), encoding="utf-8")
            state_path = write_state(root, status="designed", phase="writing_latex")
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            figures = root / "figures"
            figures.mkdir()
            approved = figures / "approved.png"
            approved.write_bytes(b"x")
            state["artifacts"]["approved_figures"] = ["figures/approved.png"]
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
            final = root / "final_latex"
            final.mkdir()
            (final / "main.tex").write_text("\\documentclass{article}\\begin{document}x\\end{document}", encoding="utf-8")
            (final / "main.pdf").write_bytes(b"pdf")
            (final / "compile_report.yaml").write_text(
                yaml.safe_dump({"status": "passed", "unresolved_references": 0}),
                encoding="utf-8",
            )
            report = SYNC.synchronize(root, write=False, delivery_scope="latex")
            joined = "\n".join(report["issues"])
            self.assertNotIn("标准求解结果工作簿", joined)
            self.assertNotIn("结果深化分析工作簿", joined)
            self.assertNotIn("问题求解Python脚本", joined)


if __name__ == "__main__":
    unittest.main()
