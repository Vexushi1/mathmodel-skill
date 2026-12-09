"""Execute the same small reading fixtures under each checkout's receipt format."""
from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

import yaml


HEADER = '''import sys
sys.dont_write_bytecode = True
from pathlib import Path
from io import BytesIO
import csv
import itertools
import json
import math
import platform
import openpyxl
from stage_run import StageRun
RUN_CONFIG = {}
'''

BINARY_PROGRAM = '''
def solve(costs):
    choices = list(itertools.product((0, 1), repeat=len(costs)))
    scored = [(sum(c*x for c, x in zip(costs, choice)), choice) for choice in choices]
    value, decision = min(scored)
    return value, decision, len(scored)

def main():
    config = RUN_CONFIG
    run = StageRun(__file__, config)
    rows = list(csv.DictReader(run.inputs.values["model"].decode("utf-8").splitlines()))
    costs = [float(row["y"]) for row in rows]
    assert costs and all(math.isfinite(value) for value in costs)
    value, decision, count = solve(costs)
    if config["stage"] == "primary":
        violation = max(min(abs(x), abs(x-1)) for x in decision)
        passed = violation <= config["tolerance"]
        tables = {
            "核心指标": [["指标", "数值", "单位"], ["目标函数值", value, "CNY"]],
            "决策变量明细": [["变量", "取值", "单位"], *[[f"x_{i}", x, "1"] for i, x in enumerate(decision)]],
            "数据审计": [["等级", "检查项", "信息", "处理方式"], ["info", "成本", "实际读取全部有限成本", "枚举全部二元决策"]],
            "主结果质量门": [["Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差", "实际值", "证据工作表", "阈值来源", "单位"],
                ["PQ-Q1-01", "二元可行性", passed, "逐变量核二元域", "abs<=", config["tolerance"], violation, "约束违反检查", "mathematical_definition", "1"]],
            "约束违反检查": [["约束编号", "约束含义", "违反量", "容差", "是否满足", "Verification ID", "单位"],
                *[[f"C{i}", "x_i in {0,1}", min(abs(x), abs(x-1)), config["tolerance"], x in (0,1), "PQ-Q1-01", "1"] for i,x in enumerate(decision)]],
        }
        reason = "all_binary_choices_enumerated"
    else:
        book = openpyxl.load_workbook(BytesIO(run.primary), data_only=True, read_only=True)
        try:
            baseline = next(row[1] for row in book["核心指标"].iter_rows(min_row=2, values_only=True) if row[0] == "目标函数值")
        finally:
            book.close()
        assert baseline == value
        factors = [0.8, 1.0, 1.2]
        results = [solve([c*f for c in costs]) for f in factors]
        plan, = config["ordinary_experiments"]
        kept = all(choice == decision for _, choice, _ in results)
        tables = {
            "分析设计": [["风险来源", "分析问题", "方法", "指标", "通过标准", "检验ID"],
                ["成本尺度", plan["target"], "参数敏感性", "成本最小值", "全部正比例扰动下最优决策相同", plan["id"]]],
            "参数敏感性": [["参数", "基准值", "变化值", "结果指标", "检验ID", "观测状态"],
                *[["成本比例", 1.0, factor, outcome[0], plan["id"], "completed"] for factor, outcome in zip(factors, results)]],
            "结论稳定性汇总": [["核心结论", "分析方法", "稳定范围", "是否保持", "检验ID", "证据工作表", "主张处置"],
                [plan["claim"], "参数敏感性", "0.8,1.0,1.2", kept, plan["id"], "参数敏感性", "support" if kept else "reject"]],
        }
        count, reason = len(factors), "all_cost_scales_enumerated"
    tables["运行配置"] = run.receipt(count=count, reason=reason, solver_version=platform.python_version())
    return run.write(tables)

if __name__ == "__main__":
    print(main())
'''

# This adapter is copied only into fixed historical measurement projects.
# Current production and current fixtures always use the current StageRun.
HISTORICAL_RUN = '''from types import SimpleNamespace
import hashlib
import os
import tempfile

class StageRun:
    def __init__(self, source, config):
        self.code = Path(source).resolve()
        self.root = self.code.parents[1]
        self.config = config
        self.inputs = SimpleNamespace(values={"model": (self.root / config["data_paths"][0]).read_bytes()})
        self.code_hash = hashlib.sha256(self.code.read_bytes()).hexdigest()
        self.data_hash = self.digest(config["data_paths"])
        assert self.data_hash == config["data_sha256"]
        self.primary = ((self.root / config["primary_workbook"]).read_bytes()
                        if config["stage"] == "analysis" else None)
        if self.primary is not None:
            assert hashlib.sha256(self.primary).hexdigest() == config["primary_workbook_sha256"]
    def digest(self, paths):
        output = hashlib.sha256()
        for relative in sorted(paths, key=lambda item: item.encode("utf-8")):
            output.update(relative.encode("utf-8") + b"\\0")
            output.update(hashlib.sha256((self.root / relative).read_bytes()).digest())
        return output.hexdigest()
    def receipt(self, count, reason, solver_version):
        config = self.config
        facts = {key: config[key] for key in ("stage", "problem_name", "solver_backend", "solver", "random_seed", "tolerance", "iteration_or_time_limit", "data_sha256")}
        facts.update(run_receipt_version="1.1.0", execution_owner="user", execution_profile="full_fidelity",
            code_sha256=self.code_hash, code_bundle_sha256=self.digest([self.code.relative_to(self.root).as_posix()]),
            solver_version=solver_version, actual_stop_reason=reason, repetitions_or_scenarios=count,
            grid_or_time_range="all declared inputs", fallback_used=False, platform=platform.platform())
        for key in ("primary_quality_protocol_version", "primary_workbook_sha256", "ordinary_experiment_protocol_version"):
            if key in config:
                facts[key] = config[key]
        for key in ("allow_reduced_data", "allow_coarser_grid", "allow_shorter_horizon", "allow_fewer_repetitions", "allow_relaxed_tolerance", "allow_silent_solver_fallback"):
            facts[key] = False
        return [["项目", "值"], *[[key, json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value] for key,value in facts.items()]]
    def write(self, tables, serializer=None):
        assert self.digest(self.config["data_paths"]) == self.data_hash
        assert hashlib.sha256(self.code.read_bytes()).hexdigest() == self.code_hash
        destination = self.root / self.config["expected_workbook"]
        if serializer is not None:
            destination.write_bytes(serializer(tables))
            return destination
        book = openpyxl.Workbook()
        book.remove(book.active)
        try:
            for name, rows in tables.items():
                sheet = book.create_sheet(name)
                for row in rows:
                    sheet.append(row)
            book.save(destination)
        finally:
            book.close()
        return destination
'''


def uses_current_format(repo: Path) -> bool:
    return (repo / "templates/code/current/stage_run.py").is_file()


def execute_stage(repo: Path, root: Path, state: dict, source: str, config: dict,
                  *, input_relative="data.csv") -> dict:
    """Deliver actual source, execute it and accept through that checkout's CLI."""
    from artifact_fingerprint import combined_hash
    import validate_code_delivery as delivery
    import validate_user_execution as receipts

    config = deepcopy(config)
    current = uses_current_format(repo)
    stage = config["stage"]
    relative = "问题一求解/" + ("问题一求解.py" if stage == "primary" else "问题一结果深化分析.py")
    code = root / relative
    code.parent.mkdir(parents=True, exist_ok=True)
    if current:
        state.setdefault("project", {})["evidence_format"] = "2.0.0"
        config.update(run_receipt_protocol_version="2.0.0", input_roles=[{"role": "model", "kind": "raw", "format": "bytes"}])
        config["code_dependencies"] = []
        for item in ("current/stage_run.py", "hsk_pipeline/role_inputs.py"):
            original = repo / "templates/code" / item
            target = code.parent / original.name
            shutil.copyfile(original, target)
            config["code_dependencies"].append({"path": target.relative_to(root).as_posix(),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    else:
        config.update(run_receipt_protocol_version="1.1.0", data_paths=[input_relative],
                      data_sha256=combined_hash([root / input_relative], root), code_dependencies=[])
        config["primary_quality_protocol_version" if stage == "primary" else "ordinary_experiment_protocol_version"] = "1.0.0"
        source = source.replace("from stage_run import StageRun", HISTORICAL_RUN)
    source = source.replace("RUN_CONFIG = {}", "RUN_CONFIG = " + repr(config), 1)
    code.write_text(source, encoding="utf-8", newline="\n")
    state.setdefault("data", {}).update(sources=[{"name": "model", "path": input_relative}], active_source_mode="raw")
    state["execution"] = {"solver_backend": "python", "solver_backend_selection_reason": "Synthetic whole-project reading fixture"}
    state_path = root / "state/project_state.yaml"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
    issues, parsed = delivery.validate_script(root, code, stage)
    if issues:
        raise AssertionError(issues)
    delivery.update_state(root, parsed, code)
    command = [sys.executable, "-B", str(code)]
    if current:
        command += ["--input", f"model={root / input_relative}"]
    result = subprocess.run(command, cwd=root, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise AssertionError(result.stderr)
    if current:
        candidate = root / result.stdout.strip()
        issues = receipts.promote_candidate(root, candidate, write=True)
        if issues:
            raise AssertionError(issues)
    else:
        result = subprocess.run([sys.executable, "-B", str(repo / "scripts/validate_user_execution.py"),
            str(root), "--workbook", str(root / config["expected_workbook"]), "--write", "--strict"],
            capture_output=True, text=True, encoding="utf-8")
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
    accepted = yaml.safe_load(state_path.read_bytes())
    entry = accepted["subproblems"]["Q1"]
    status = "primary_execution_status" if stage == "primary" else "analysis_execution_status"
    quality = "result_quality_status" if stage == "primary" else "result_analysis_status"
    if entry.get(status) != "accepted" or entry.get(quality) != "passed":
        raise AssertionError(f"The {stage} reading fixture did not pass its checkout's acceptance")
    return accepted


def bind_binary_project(repo: Path, root: Path, state: dict) -> dict:
    """Enumerate the binary cost model named by the existing reading-case SIB."""
    (root / "data.csv").write_text("x,y\n0,5\n1,-2\n", encoding="utf-8", newline="\n")
    config = {"stage": "primary", "problem_name": "问题一", "solver_backend": "python",
              "solver": "exhaustive_binary_enumeration", "random_seed": 2026, "tolerance": 1e-8,
              "iteration_or_time_limit": "all binary choices", "expected_workbook": "问题一求解/问题一求解结果.xlsx"}
    state = execute_stage(repo, root, state, HEADER + BINARY_PROGRAM, config)
    primary = state["subproblems"]["Q1"]["validated_artifact_hashes"]["solution_workbook"]
    state["subproblems"]["Q1"].update(result_analysis_requirement_reason="检查成本尺度变化对最优二元决策的影响", analysis_methods=["参数敏感性"])
    config.update(stage="analysis", solver="binary_cost_scale_sweep", iteration_or_time_limit=3,
                  expected_workbook="问题一求解/问题一结果深化分析.xlsx", primary_workbook="问题一求解/问题一求解结果.xlsx",
                  primary_workbook_sha256=primary, ordinary_experiments=[{
                      "id": "SENS-Q1-COST", "method": "parameter_sensitivity", "target": "正比例成本扰动", "claim": "所测成本尺度下最优决策不变"}])
    return execute_stage(repo, root, state, HEADER + BINARY_PROGRAM, config)
