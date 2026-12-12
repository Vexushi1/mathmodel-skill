"""Current candidate producers preserve control-plane files and official results."""
import ast
import dataclasses
import importlib
import inspect
from hashlib import sha256
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

from tests import test_split_pipeline_runtime as fixtures
from tests.current_receipt_fixture import replace_config
from hsk_pipeline import main_pipeline as pipeline
from hsk_pipeline.result_io import read_workbook_tables

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "templates/code/hsk_pipeline"
STARTERS = ("classification", "evaluation", "optimization", "prediction", "simulation")


def passed_quality(context, constraints):
    return fixtures.quality_row("收敛", True, "维护微例")


def primary_kwargs():
    return {
        "load_data_hook": fixtures.load_data,
        "preprocess_hook": fixtures.preprocess,
        "build_features_hook": fixtures.build_features,
        "solve_hook": fixtures.solve,
        "constraint_hook": fixtures.constraints,
        "quality_hook": passed_quality,
    }


def analysis_result(status):
    return pipeline.ResultAnalysisResult(
        tables={
            "运行配置": fixtures.run_config("analysis"),
            "分析设计": pd.DataFrame({
                "风险来源": ["结构"], "分析问题": ["形式依赖"],
                "方法": ["结构稳健性"], "指标": ["方案变化"], "通过标准": ["方案保持"],
            }),
            "结构稳健性": pd.DataFrame({
                "替代结构": ["B"], "核心设定": ["替代损失"],
                "结果指标": [2.0], "与主模型差异": [1.0],
            }),
            "结论稳定性汇总": pd.DataFrame({
                "核心结论": ["方案A"], "分析方法": ["结构稳健性"],
                "稳定范围": ["维护夹具"], "是否保持": [status == "passed"],
            }),
        },
        status=status,
        methods=("结构稳健性",),
        reason="维护证据，不是数学审批",
        restart_phase="model_design",
    )


def file_snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def tree_snapshot(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*")), file_snapshot(root)


def copy_starter(root, name, implementations=""):
    directory = root / "问题一求解"
    package = directory / "hsk_pipeline"
    package.mkdir(parents=True)
    for filename in ("__init__.py", "main_pipeline.py", "result_io.py", "workbook_validation.py"):
        shutil.copyfile(PACKAGE / filename, package / filename)
    for source in (ROOT / "templates/code/current/stage_run.py", PACKAGE / "role_inputs.py"):
        shutil.copyfile(source, directory / source.name)
    dependencies = [{"path": path.relative_to(root).as_posix(), "sha256": sha256(path.read_bytes()).hexdigest()}
                    for path in sorted(directory.rglob("*.py"))]
    config = {"stage": "primary", "problem_name": "问题一", "solver_backend": "python",
              "solver": "independent_linear_bounds", "random_seed": 2026, "tolerance": 1e-8,
              "iteration_or_time_limit": "direct", "expected_workbook": "问题一求解/问题一求解结果.xlsx",
              "run_receipt_protocol_version": "2.0.0", "code_dependencies": dependencies,
              "input_roles": [{"role": "observations", "kind": "raw", "format": "csv"}]}
    text = (ROOT / "templates/code/starter" / f"{name}.py").read_text(encoding="utf-8")
    text = replace_config(text, config)
    text = text.replace('if __name__ == "__main__":', implementations + '\nif __name__ == "__main__":')
    code = directory / "问题一求解.py"
    code.write_text(text, encoding="utf-8")
    return code


def execute_starter(code, source):
    env = {key: value for key, value in os.environ.items()
           if key not in {"PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "HSK_WORKBOOK_SCHEMA"}}
    env["PYTHONUTF8"] = "1"
    return subprocess.run([sys.executable, str(code), "--input", f"observations={source}"],
                          cwd=code.parent.parent, env=env, capture_output=True, encoding="utf-8", timeout=45)


class TestTemplateStateIsolation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.config = fixtures.config(self.root)
        self.code, self.run_config, self.bindings = fixtures.run_files(self.root)
        self.state_path = self.root / "state/project_state.yaml"
        # Only the current format marker is read; policy and approval bytes remain
        # owned by the control plane.
        self.state_path.write_bytes((
            "# preserve comments and CRLF\r\n"
            "project:\r\n"
            "  evidence_format: 2.0.0\r\n"
            "state_generation: 17\r\n"
            "execution: {solver_backend: matlab, solver_selection_reason: 已确认}\r\n"
            "subproblems:\r\n"
            "  Q1: {model_approval_status: approved, semantic_revision: 8}\r\n"
            "  Q2: {status: solved, result_quality_status: passed}\r\n"
        ).encode("utf-8"))
        self.state_bytes = self.state_path.read_bytes()
        self.framework_bytes = self.config.framework_path.read_bytes()

    def run_primary(self, **overrides):
        kwargs = primary_kwargs()
        kwargs.update(overrides)
        run = kwargs.pop("run", None)
        if run is None:
            run = fixtures.StageRun(self.code, self.run_config, self.bindings)
        return pipeline.run_primary_pipeline(self.config, run=run, **kwargs)

    def assert_control_unchanged(self):
        self.assertEqual(self.state_path.read_bytes(), self.state_bytes)
        self.assertEqual(self.config.framework_path.read_bytes(), self.framework_bytes)

    def test_primary_success_writes_workbook_not_state_or_framework(self):
        before = file_snapshot(self.root)
        result = self.run_primary()
        tables = read_workbook_tables(result.solution_path)
        self.assertEqual(float(tables["核心指标"].loc[0, "数值"]), 1.0)
        self.assertTrue(bool(tables["主结果质量门"].loc[0, "是否通过"]))
        self.assert_control_unchanged()
        self.assertEqual(set(file_snapshot(self.root)) - set(before), {result.solution_path.relative_to(self.root).as_posix()})
        self.assertEqual(result.solution_path.parent.parent, self.root / "_candidates")
        self.assertFalse((self.root / self.run_config["expected_workbook"]).exists())

    def test_primary_failure_preserves_failed_evidence_not_state(self):
        def failed(context, constraints):
            return fixtures.quality_row("收敛", False, "迭代上限")
        with self.assertRaisesRegex(RuntimeError, "失败证据已写入"):
            self.run_primary(quality_hook=failed)
        table = read_workbook_tables(fixtures.only_candidate(self.root))["主结果质量门"]
        self.assertFalse(bool(table.loc[0, "是否通过"]))
        self.assertEqual(table.loc[0, "证据"], "迭代上限")
        self.assert_control_unchanged()

    def test_primary_without_state_does_not_create_state_directory(self):
        self.state_path.unlink()
        self.state_path.parent.rmdir()
        self.config.framework_path.unlink()
        result = self.run_primary()
        self.assertTrue(result.solution_path.is_file())
        self.assertFalse(self.state_path.parent.exists())
        self.assertFalse(self.config.framework_path.exists())

    def test_old_unknown_or_unreadable_state_rejects_before_math_or_input_reads(self):
        for value in (b"", b"[malformed YAML", b"\xff\x00opaque-state",
                      b"project:\n  evidence_format: 1.4.0\n", b"project:\n  evidence_format: 9.0.0\n",
                      b"project:\n  current_phase: solve_validate\n"):
            with self.subTest(value=value):
                self.state_path.write_bytes(value)
                before = tree_snapshot(self.root)
                hooks = {name: mock.Mock() for name in primary_kwargs()}
                with self.assertRaises(ValueError):
                    self.run_primary(**hooks)
                for hook in hooks.values():
                    hook.assert_not_called()
                self.assertEqual(tree_snapshot(self.root), before)
                with self.assertRaisesRegex(ValueError, "State|evidence_format"):
                    fixtures.StageRun(self.code, self.run_config, {"observations": self.root / "missing.csv"})
                self.assertEqual(tree_snapshot(self.root), before)

    def test_missing_state_with_project_residue_rejects_without_writes(self):
        self.state_path.unlink()
        before = tree_snapshot(self.root)
        with self.assertRaisesRegex(ValueError, "Incomplete project State"):
            self.run_primary()
        self.assertEqual(tree_snapshot(self.root), before)

    def test_external_state_update_during_hook_is_not_overwritten(self):
        updated = self.state_bytes + b"# externally revised without template ownership\r\n"
        def load(config, audit):
            self.state_path.write_bytes(updated)
            return fixtures.load_data(config, audit)
        self.run_primary(load_data_hook=load)
        self.assertEqual(self.state_path.read_bytes(), updated)
        self.assertEqual(self.config.framework_path.read_bytes(), self.framework_bytes)

    def test_external_framework_update_during_hook_is_not_overwritten(self):
        updated = self.framework_bytes + "\n人工补充的当前口径\n".encode("utf-8")
        def quality(context, constraints):
            self.config.framework_path.write_bytes(updated)
            return passed_quality(context, constraints)
        self.run_primary(quality_hook=quality)
        self.assertEqual(self.config.framework_path.read_bytes(), updated)
        self.assertEqual(self.state_path.read_bytes(), self.state_bytes)

    def test_state_changed_to_old_format_during_hook_has_no_candidate_write(self):
        value = b"project:\n  evidence_format: 1.0.0\n"
        def solve(features, config):
            self.state_path.write_bytes(value)
            return fixtures.solve(features, config)
        with self.assertRaisesRegex(ValueError, "evidence_format"):
            self.run_primary(solve_hook=solve)
        self.assertEqual(self.state_path.read_bytes(), value)
        self.assertEqual(self.config.framework_path.read_bytes(), self.framework_bytes)
        self.assertFalse((self.root / "_candidates").exists())

    def test_existing_run_rechecks_current_state_before_hooks(self):
        run = fixtures.StageRun(self.code, self.run_config, self.bindings)
        self.state_path.write_text("project:\n  evidence_format: 1.0.0\n", encoding="utf-8")
        before = tree_snapshot(self.root)
        load = mock.Mock()
        with self.assertRaisesRegex(ValueError, "evidence_format"):
            self.run_primary(run=run, load_data_hook=load)
        load.assert_not_called()
        self.assertEqual(tree_snapshot(self.root), before)

    def test_failed_rerun_preserves_official_and_previous_candidate_bytes(self):
        previous = self.run_primary().solution_path
        official = self.root / self.run_config["expected_workbook"]
        shutil.copyfile(previous, official)
        original = official.read_bytes()
        def failed(context, constraints):
            return fixtures.quality_row("收敛", False, "迭代上限")
        with self.assertRaisesRegex(RuntimeError, "失败证据已写入"):
            self.run_primary(quality_hook=failed)
        self.assertEqual(official.read_bytes(), original)
        self.assertEqual(previous.read_bytes(), original)
        candidates = list(self.root.glob("_candidates/*/*.xlsx"))
        self.assertEqual(len(candidates), 2)
        failure = next(path for path in candidates if path != previous)
        self.assertFalse(bool(read_workbook_tables(failure)["主结果质量门"].loc[0, "是否通过"]))
        self.assert_control_unchanged()

    def test_all_math_hook_errors_leave_control_plane_and_outputs_unchanged(self):
        before = file_snapshot(self.root)
        for hook in primary_kwargs():
            with self.subTest(hook=hook):
                with self.assertRaisesRegex(ValueError, "isolated hook failure"):
                    self.run_primary(**{hook: mock.Mock(side_effect=ValueError("isolated hook failure"))})
                self.assertEqual(file_snapshot(self.root), before)

    def test_workbook_write_failure_does_not_trigger_state_fallback(self):
        with mock.patch.object(pipeline, "write_workbook", side_effect=OSError("disk failure")):
            with self.assertRaisesRegex(OSError, "disk failure"):
                self.run_primary()
        self.assert_control_unchanged()
        self.assertFalse((self.root / "问题一求解/问题一求解结果.xlsx").exists())

    def test_invalid_quality_table_is_blocked_without_control_write(self):
        for table in (pd.DataFrame(), pd.DataFrame(columns=["检查项", "是否通过", "证据"])):
            with self.subTest(columns=list(table.columns)):
                with self.assertRaises(ValueError):
                    self.run_primary(quality_hook=mock.Mock(return_value=table))
                self.assert_control_unchanged()
                self.assertFalse((self.root / "问题一求解/问题一求解结果.xlsx").exists())

    def test_missing_actual_execution_facts_is_not_filled_with_defaults(self):
        def solver(features, config):
            solution = fixtures.solve(features, config)
            solution["运行配置"] = pd.DataFrame({"项目": ["stage"], "值": ["primary"]})
            return solution
        before = tree_snapshot(self.root)
        with self.assertRaisesRegex(ValueError, "缺少本次运行事实"):
            self.run_primary(solve_hook=solver)
        self.assertEqual(tree_snapshot(self.root), before)

    def test_duplicate_or_extra_runtime_facts_are_not_silently_overwritten(self):
        for extra in (("fallback_used", True), ("actual_stop_reason", "different_stop")):
            with self.subTest(extra=extra):
                def solver(features, config):
                    solution = fixtures.solve(features, config)
                    frame = solution["运行配置"]
                    frame.loc[len(frame)] = extra
                    return solution
                before = tree_snapshot(self.root)
                error = "多余字段.*fallback_used" if extra[0] == "fallback_used" else "重复声明"
                with self.assertRaisesRegex(ValueError, error):
                    self.run_primary(solve_hook=solver)
                self.assertEqual(tree_snapshot(self.root), before)

    def assert_analysis_outcome(self, status):
        primary = self.run_primary()
        before = tree_snapshot(self.root)
        hook = mock.Mock(return_value=analysis_result(status))
        with self.assertRaisesRegex(RuntimeError, "内存分析入口已退役"):
            pipeline.run_result_analysis_pipeline(primary, analysis_hook=hook)
        hook.assert_not_called()
        self.assertEqual(tree_snapshot(self.root), before)
        self.assert_control_unchanged()

    def test_historical_analysis_passed_cannot_write_or_promote(self):
        self.assert_analysis_outcome("passed")

    def test_historical_analysis_failed_cannot_write_or_promote(self):
        self.assert_analysis_outcome("failed")

    def test_historical_analysis_redo_cannot_write_or_promote(self):
        self.assert_analysis_outcome("redo_required")

    def test_historical_analysis_hook_error_preserves_primary_and_control(self):
        primary = self.run_primary()
        before = file_snapshot(self.root)
        with self.assertRaisesRegex(RuntimeError, "内存分析入口已退役"):
            pipeline.run_result_analysis_pipeline(primary, analysis_hook=mock.Mock(side_effect=ValueError("analysis hook failure")))
        self.assertEqual(file_snapshot(self.root), before)

    def test_local_failed_primary_quality_blocks_historical_analysis_hook(self):
        primary = self.run_primary()
        invalid = dataclasses.replace(primary, quality_report=fixtures.quality_row("失败", False, "维护"))
        hook = mock.Mock(return_value=analysis_result("passed"))
        before = file_snapshot(self.root)
        with self.assertRaisesRegex(RuntimeError, "内存分析入口已退役"):
            pipeline.run_result_analysis_pipeline(invalid, analysis_hook=hook)
        hook.assert_not_called()
        self.assertEqual(file_snapshot(self.root), before)

    def test_obsolete_primary_framework_hook_fails_before_computation(self):
        hooks = {name: mock.Mock() for name in primary_kwargs()}
        sync = mock.Mock()
        before = file_snapshot(self.root)
        with self.assertRaisesRegex(TypeError, "framework_sync_hook"):
            pipeline.run_primary_pipeline(self.config, framework_sync_hook=sync, **hooks)
        for hook in [*hooks.values(), sync]:
            hook.assert_not_called()
        self.assertEqual(file_snapshot(self.root), before)

    def test_obsolete_analysis_framework_hook_fails_before_computation(self):
        primary = self.run_primary()
        analysis, sync = mock.Mock(), mock.Mock()
        before = file_snapshot(self.root)
        with self.assertRaisesRegex(TypeError, "framework_sync_hook"):
            pipeline.run_result_analysis_pipeline(primary, analysis_hook=analysis, framework_sync_hook=sync)
        analysis.assert_not_called()
        sync.assert_not_called()
        self.assertEqual(file_snapshot(self.root), before)

    def test_retired_combined_runner_rejects_before_any_hook_or_write(self):
        before = file_snapshot(self.root)
        hooks = {name: mock.Mock() for name in (*primary_kwargs(), "analysis_hook", "framework_sync_hook")}
        with self.assertRaisesRegex(RuntimeError, "已退出活动接口"):
            pipeline.run_pipeline(self.config, **hooks)
        for hook in hooks.values():
            hook.assert_not_called()
        self.assertEqual(file_snapshot(self.root), before)

    def test_package_exports_only_primary_runner(self):
        package = importlib.import_module("hsk_pipeline")
        self.assertIn("run_primary_pipeline", package.__all__)
        for name in ("run_pipeline", "run_result_analysis_pipeline"):
            self.assertNotIn(name, package.__all__)
            self.assertFalse(hasattr(package, name))
        for runner in (pipeline.run_primary_pipeline, pipeline.run_result_analysis_pipeline):
            self.assertNotIn("framework_sync_hook", inspect.signature(runner).parameters)

    def test_pipeline_has_no_state_or_framework_writer_helpers(self):
        tree = ast.parse((PACKAGE / "main_pipeline.py").read_text(encoding="utf-8"))
        names = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        forbidden = {"_load_state", "_write_state", "_update_primary_state", "_update_analysis_state", "sync_primary_framework", "sync_analysis_framework"}
        self.assertFalse(names & forbidden)
        calls = {node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
        self.assertFalse(calls & {"safe_dump", "write_text", "write_bytes"})

    def test_five_starters_bind_to_current_primary_signature(self):
        for name in STARTERS:
            with self.subTest(starter=name):
                module = importlib.import_module(f"starter.{name}")
                with (mock.patch.object(module, "build_config", return_value=self.config),
                      mock.patch.object(module, "__file__", str(self.code)),
                      mock.patch.object(module, "RUN_CONFIG", self.run_config),
                      mock.patch.object(sys, "argv", [name, "--input", f"observations={self.bindings['observations']}"]),
                      mock.patch("builtins.print"),
                      mock.patch.object(module, "run_primary_pipeline", autospec=True) as runner):
                    module.main()
                runner.assert_called_once()
                run = runner.call_args.kwargs["run"]
                snapshot = run.inputs
                self.assertEqual(snapshot.values["observations"].iloc[0].tolist(), [1.0])
                self.assertEqual(runner.call_args.kwargs["load_data_hook"], snapshot.load_tables)
                inspect.signature(pipeline.run_primary_pipeline).bind(*runner.call_args.args, **runner.call_args.kwargs)
                self.assertNotIn("framework_sync_hook", runner.call_args.kwargs)
        self.assert_control_unchanged()

    def test_retired_module_main_exits_before_any_hook_or_write(self):
        before = tree_snapshot(self.root)
        with self.assertRaisesRegex(RuntimeError, "StageRun"):
            pipeline.main()
        self.assertEqual(tree_snapshot(self.root), before)

    def test_five_copied_starters_reject_old_state_without_bytecode_or_outputs(self):
        for name in STARTERS:
            with self.subTest(starter=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                code = copy_starter(root, name)
                state = root / "state/project_state.yaml"
                state.parent.mkdir()
                state.write_text("project:\n  evidence_format: 1.0.0\n", encoding="utf-8")
                before = tree_snapshot(root)
                result = execute_starter(code, root / "missing.csv")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("evidence_format", result.stderr)
                self.assertNotIn("NotImplementedError", result.stderr)
                self.assertEqual(tree_snapshot(root), before)

    def test_copied_starter_in_project_root_rejects_without_parent_candidates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            copied = copy_starter(root, "optimization")
            code = root / copied.name
            shutil.copyfile(copied, code)
            # Helpers are importable, so the test reaches the stage-directory check.
            for path in copied.parent.iterdir():
                if path.name == "hsk_pipeline":
                    shutil.copytree(path, root / path.name)
                elif path.name in {"stage_run.py", "role_inputs.py"}:
                    shutil.copyfile(path, root / path.name)
            before = tree_snapshot(root)
            outer_candidates = root.parent / "_candidates"
            outer_before = tree_snapshot(outer_candidates) if outer_candidates.exists() else None
            result = execute_starter(code, root / "missing.csv")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("standard stage directory", result.stderr)
            self.assertEqual(tree_snapshot(root), before)
            outer_after = tree_snapshot(outer_candidates) if outer_candidates.exists() else None
            self.assertEqual(outer_after, outer_before)

    def test_copied_optimization_starter_computes_bound_and_current_candidate(self):
        implementations = '''
def preprocess_data(raw, config, audit):
    frame = raw["observations"].copy()
    frame["lower_bound"] = pd.to_numeric(frame["lower_bound"], errors="raise")
    return {"observations": frame}

def build_features(clean, config):
    return {"bounds": clean["observations"]["lower_bound"].to_numpy()}

def solve_model(features, config):
    import platform
    values = features["bounds"].copy()
    return {
        "运行配置": pd.DataFrame({"项目": ["actual_stop_reason", "repetitions_or_scenarios", "solver_version"],
                                 "值": ["analytic_lower_bounds_reached", len(values), platform.python_version()]}),
        "核心指标": pd.DataFrame({"指标": ["最小总量"], "数值": [values.sum()]}),
        "推荐方案": pd.DataFrame({"方案": ["各变量取自身下界"]}),
        "决策变量明细": pd.DataFrame({"变量": [f"x{i}" for i in range(len(values))], "取值": values}),
        "bounds": features["bounds"],
    }

def check_constraints(solution, config):
    values = solution["决策变量明细"]["取值"].to_numpy()
    violations = (solution["bounds"] - values).clip(min=0)
    return pd.DataFrame({"约束编号": [f"C{i}" for i in range(len(values))], "约束含义": "不小于观测下界",
                         "违反量": violations, "容差": RUN_CONFIG["tolerance"],
                         "是否满足": violations <= RUN_CONFIG["tolerance"]})

def evaluate_primary_quality(context, checked):
    lower_bound = sum(float(value) for value in context.raw_data["observations"]["lower_bound"])
    gap = context.solution["核心指标"].loc[0, "数值"] - lower_bound
    context.solution["均衡残差"] = pd.DataFrame({"主体或均衡": ["最优值与解析下界"], "残差": [gap],
                                                "容差": [RUN_CONFIG["tolerance"]],
                                                "是否满足": [abs(gap) <= RUN_CONFIG["tolerance"]]})
    return pd.DataFrame({"Verification ID": ["PQ-Q1-01"], "检查项": ["解析最优下界"],
                         "是否通过": [abs(gap) <= RUN_CONFIG["tolerance"]], "证据": ["逐项下界之和与返回目标比较"],
                         "判定关系": ["abs<="], "阈值或容差": [RUN_CONFIG["tolerance"]],
                         "实际值": [gap], "证据工作表": ["均衡残差"], "阈值来源": ["mathematical_definition"]})
'''
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code = copy_starter(root, "optimization", implementations)
            source = root / "lower-bounds.csv"
            source.write_text("lower_bound\n1\n2\n", encoding="utf-8")
            before = file_snapshot(root)
            result = execute_starter(code, source)
            self.assertEqual(result.returncode, 0, result.stderr)
            candidate = fixtures.only_candidate(root)
            self.assertEqual(Path(result.stdout.strip()), candidate)
            tables = read_workbook_tables(candidate)
            self.assertEqual(float(tables["核心指标"].loc[0, "数值"]), 3)
            self.assertEqual(tables["决策变量明细"]["取值"].tolist(), [1, 2])
            self.assertTrue(tables["约束违反检查"]["是否满足"].all())
            self.assertTrue(bool(tables["主结果质量门"].loc[0, "是否通过"]))
            receipt = dict(tables["运行配置"].itertuples(index=False, name=None))
            self.assertEqual(receipt["run_receipt_version"], "2.0.0")
            self.assertEqual(receipt["actual_stop_reason"], "analytic_lower_bounds_reached")
            self.assertEqual(receipt["repetitions_or_scenarios"], 2)
            self.assertEqual(receipt["code_sha256"], sha256(code.read_bytes()).hexdigest())
            self.assertEqual(set(file_snapshot(root)) - set(before), {candidate.relative_to(root).as_posix()})
            self.assertFalse((root / "state").exists())
            self.assertFalse((root / "问题一求解/问题一求解结果.xlsx").exists())

    def test_missing_package_dependency_is_not_masked_by_global_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            copied = root / "copied_pipeline"
            shutil.copytree(PACKAGE, copied, ignore=shutil.ignore_patterns("__pycache__"))
            (copied / "workbook_validation.py").unlink()
            (root / "result_io.py").write_text(
                "from pathlib import Path\nPath('fallback_used').write_text('bad')\n"
                "def find_project_root(*args): pass\ndef workbook_paths(*args): pass\ndef write_workbook(*args, **kwargs): pass\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            run = subprocess.run([sys.executable, "-B", "-c", "import copied_pipeline"], cwd=root, env=env, capture_output=True, text=True, timeout=45)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("workbook_validation", run.stderr)
            self.assertFalse((root / "fallback_used").exists())

    def test_historical_flat_import_is_explicit_and_has_no_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("main_pipeline.py", "result_io.py", "workbook_validation.py"):
                shutil.copy2(PACKAGE / name, root / name)
            before = file_snapshot(root)
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            run = subprocess.run([sys.executable, "-B", "-c", "import main_pipeline; assert callable(main_pipeline.run_primary_pipeline)"], cwd=root, env=env, capture_output=True, text=True, timeout=45)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(file_snapshot(root), before)


if __name__ == "__main__":
    unittest.main()
