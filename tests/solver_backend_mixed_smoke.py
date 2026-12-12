"""Real Q1/Q2 numerical smoke in separate Python and MATLAB projects.

The MATLAB step runs between prepare and verify. Python prepares and accepts
the native MATLAB project; it never substitutes for MATLAB numerical execution.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from tests.test_solver_backend_end_to_end import (
    QUESTION, file_hash, load_module, save_state, result_io, check_ordinary_experiments,
)

from tests.current_receipt_fixture import (deliver_stage, instantiate_stage, load_state, promote_stage, run_python_stage)

MODEL = {"role": "model", "kind": "raw", "format": "bytes"}
UPSTREAM = {"role": "upstream", "kind": "raw", "format": "xlsx", "sheet": "核心指标", "keys": ["指标"],
            "fields": [{"name": "指标", "type": "text", "unit": "1"}, {"name": "数值", "type": "number", "unit": "1"}]}


def accept(root: Path, question: str, backend: str, expected: float) -> None:
    root = Path(root).resolve()
    receipt = load_module("mixed_smoke_receipt", "scripts/validate_user_execution.py")
    state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
    candidate, = (root / "_candidates").glob(f"*/{question}求解结果.xlsx")
    result_io.validate_workbook_file(candidate, "solution", capabilities={"requires_equilibrium_residual": True})
    config, issues = receipt.configuration_map(candidate)
    assert issues == [], issues
    assert config["solver_backend"] == backend and config["run_receipt_version"] == "2.0.0"
    issues, workbook, state = promote_stage(root, candidate)
    assert issues == [], issues
    book = openpyxl.load_workbook(workbook, data_only=True)
    try:
        values = dict(book["核心指标"].iter_rows(min_row=2, values_only=True))
        assert values["解"] == expected and values["绝对方程残差"] <= 1e-10
    finally:
        book.close()
    save_state(root, state)


def register(root: Path, question: str, code: Path, backend: str, paths: list[str]) -> None:
    root = Path(root).resolve()
    state = load_state(root) if (root / "state/project_state.yaml").exists() else {
        "project": {"evidence_format": "2.0.0", "competition": "test", "problem": "synthetic", "current_phase": "solve_validate"},
        "data": {"sources": [{"name": "model", "path": "input.json", "role": "raw input"}], "active_source_mode": "raw"},
        "preprocessing": {"decision": "not_needed", "status": "not_applicable", "quality_status": "not_applicable"},
        "subproblems": {},
    }
    execution = state.setdefault("execution", {})
    selected = execution.get("solver_backend")
    if selected is not None and selected != backend:
        raise ValueError(f"{question} backend {backend} conflicts with project backend {selected}")
    execution.setdefault("solver_backend", backend)
    execution.setdefault("solver_backend_selection_reason", "Whole-project numerical smoke requirements reviewed")
    key = "Q1" if question == "问题一" else "Q2"
    entry = state.setdefault("subproblems", {}).setdefault(key, {})
    defaults = {
        "status": "designed", "selected_model": "a*x=b", "capabilities": {"requires_equilibrium_residual": True},
        "result_quality_status": "pending", "result_analysis_status": "pending",
    }
    for field, value in defaults.items():
        entry.setdefault(field, value)
    sources = state.setdefault("data", {}).setdefault("sources", [])
    if not any(row["name"] == "model" for row in sources):
        sources.append({"name": "model", "path": "input.json", "role": "raw input"})
    if key == "Q2":
        if not any(row["name"] == "upstream" for row in sources):
            sources.append({"name": "upstream", "path": f"{QUESTION}/问题一求解结果.xlsx", "role": "accepted Q1 result"})
    save_state(root, state)
    deliver_stage(root, code)


def python_primary(root: Path, question: str, upstream: bool) -> None:
    root = Path(root).resolve()
    config = dict(stage="primary", problem_name=question, solver_backend="python",
                  input_roles=[MODEL, UPSTREAM] if upstream else [MODEL], solver="scalar_division", random_seed=2026,
                  tolerance=1e-10, iteration_or_time_limit="direct", expected_workbook=f"{question}求解/{question}求解结果.xlsx",
                  run_receipt_protocol_version="2.0.0")
    code, _, _ = instantiate_stage(root, ROOT / "tests/fixtures/solver_backends/python_primary.py",
        f"{question}求解/{question}求解.py", updates=config)
    (root / "requirements.txt").write_text("openpyxl>=3.1\npandas>=2.0\n", encoding="utf-8")
    paths = ["input.json", f"{QUESTION}/问题一求解结果.xlsx"] if upstream else ["input.json"]
    register(root, question, code, "python", paths)
    bindings = {"model": root / "input.json"}
    if upstream:
        bindings["upstream"] = root / QUESTION / "问题一求解结果.xlsx"
    candidate = run_python_stage(root, code, bindings)
    report = {"actual_python_execution": True, "status": "passed", "answer": 1.5 if upstream else 3,
              "candidate": candidate.relative_to(root).as_posix(), "code_sha256": file_hash(code)}
    (root / f"{question}_python_report.json").write_text(json.dumps(report), encoding="utf-8")
    accept(root, question, "python", 1.5 if upstream else 3)


def python_analysis(root: Path) -> None:
    root = Path(root).resolve()
    primary = root / QUESTION / "问题一求解结果.xlsx"
    state_path = root / "state/project_state.yaml"
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    entry = state["subproblems"]["Q1"]
    assert entry["primary_execution_status"] == "accepted"
    entry.update(result_analysis_requirement_reason="Check the declared coefficient range",
                 analysis_methods=["参数敏感性"])
    save_state(root, state)
    code, parsed, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_analysis.py",
        QUESTION + "/问题一结果深化分析.py", updates={"primary_workbook_sha256": file_hash(primary)})
    deliver_stage(root, code)
    candidate = run_python_stage(root, code, {"model": root / "input.json"})
    issues, workbook, state = promote_stage(root, candidate)
    assert not issues, issues
    result_io.validate_workbook_file(workbook, "result_analysis", analysis_methods=["参数敏感性"],
                                     ordinary_experiments=parsed["ordinary_experiments"])
    book = openpyxl.load_workbook(workbook, read_only=True, data_only=True)
    try:
        verified = check_ordinary_experiments(book, {"SENS-Q1-SIGN": [4, 3, 2], "SENS-Q1-CHANGE": [1, 0, 1]},
                                              {"SENS-Q1-SIGN": True, "SENS-Q1-CHANGE": True})
    finally:
        book.close()
    report = {"actual_python_execution": True, "status": "passed", "sensitivity_values": verified["SENS-Q1-SIGN"],
              "observations": verified, "code_sha256": file_hash(code)}
    (root / "analysis_python_report.json").write_text(json.dumps(report), encoding="utf-8")
    receipt = load_module("same_backend_analysis_receipt", "scripts/validate_user_execution.py")
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    issues = receipt.validate_one(root, workbook, state, True)
    assert issues == [], issues
    save_state(root, state)


def matlab_downstream(root: Path, *, register_code: bool = True) -> Path:
    root = Path(root).resolve()
    code, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.m", "问题二求解/q2_solver.m",
        updates={"problem_name": "问题二", "input_roles": [MODEL, UPSTREAM],
                 "expected_workbook": "问题二求解/问题二求解结果.xlsx"})
    source = code.read_text(encoding="utf-8").replace("q1_solver(bindings)", "q2_solver(bindings)", 1)
    code.write_text(source, encoding="utf-8", newline="\n")
    if register_code:
        register(root, "问题二", code, "matlab", ["input.json", f"{QUESTION}/问题一求解结果.xlsx"])
    return code


def prepare(source_root: Path, project: Path) -> None:
    source_root, project = Path(source_root).resolve(), Path(project).resolve()
    if project.exists():
        raise ValueError("Same-backend smoke requires a fresh project directory.")
    source_state = yaml.safe_load((source_root / "state/project_state.yaml").read_text(encoding="utf-8"))
    assert source_state["subproblems"]["Q1"]["primary_execution_status"] == "accepted"
    assert source_state["subproblems"]["Q1"]["analysis_execution_status"] == "accepted"
    assert source_state["execution"]["solver_backend"] == "matlab"
    for stage in ("primary", "analysis"):
        native = json.loads((source_root / f"{stage}_matlab_report.json").read_text(encoding="utf-8"))
        assert native["actual_matlab_execution"] and native["status"] == "passed"
    matlab_project = project / "matlab-project"
    matlab_project.mkdir(parents=True)
    shutil.copytree(source_root / QUESTION, matlab_project / QUESTION)
    shutil.copyfile(source_root / "input.json", matlab_project / "input.json")
    save_state(matlab_project, source_state)
    matlab_downstream(matlab_project)
    python_project = project / "python-project"
    python_project.mkdir()
    shutil.copyfile(source_root / "input.json", python_project / "input.json")
    python_primary(python_project, "问题一", False)
    accepted_python_sha = file_hash(python_project / QUESTION / "问题一求解结果.xlsx")
    python_primary(python_project, "问题二", True)
    python_analysis(python_project)
    assert file_hash(python_project / QUESTION / "问题一求解结果.xlsx") == accepted_python_sha
    (project / "synthetic_fixture.json").write_text(json.dumps({
        "fixture": "same_backend_solver_native_v1",
        "source_matlab_sha256": file_hash(source_root / QUESTION / "问题一求解结果.xlsx"),
        "accepted_python_sha256": accepted_python_sha,
        "purpose": "repository_test"}), encoding="utf-8")


def verify(project: Path) -> None:
    project = Path(project).resolve()
    marker = json.loads((project / "synthetic_fixture.json").read_text(encoding="utf-8"))
    assert marker["fixture"] == "same_backend_solver_native_v1" and marker["purpose"] == "repository_test"
    report = json.loads((project / "same_backend_matlab_report.json").read_text(encoding="utf-8"))
    assert report["actual_matlab_execution"] and report["status"] == "passed"
    matlab_project = project / "matlab-project"
    python_project = project / "python-project"
    assert file_hash(matlab_project / QUESTION / "问题一求解结果.xlsx") == marker["source_matlab_sha256"]
    assert file_hash(python_project / QUESTION / "问题一求解结果.xlsx") == marker["accepted_python_sha256"]
    assert report["upstream_primary_unchanged"]
    accept(matlab_project, "问题二", "matlab", 1.5)
    receipt = load_module("same_backend_verify_receipt", "scripts/validate_user_execution.py")
    for root, backend in ((python_project, "python"), (matlab_project, "matlab")):
        state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
        assert state["execution"]["solver_backend"] == backend
        assert all(state["subproblems"][key]["primary_execution_status"] == "accepted" for key in ("Q1", "Q2"))
        assert state["subproblems"]["Q1"]["analysis_execution_status"] == "accepted"
        for name in ("问题一求解结果.xlsx", "问题一结果深化分析.xlsx"):
            workbook = root / QUESTION / name
            assert receipt.validate_one(root, workbook, state, False) == []
        workbook = root / "问题二求解" / "问题二求解结果.xlsx"
        assert receipt.validate_one(root, workbook, state, False) == []
        analysis = openpyxl.load_workbook(root / QUESTION / "问题一结果深化分析.xlsx", data_only=True)
        try:
            check_ordinary_experiments(analysis, {"SENS-Q1-SIGN": [4, 3, 2], "SENS-Q1-CHANGE": [1, 0, 1]},
                                       {"SENS-Q1-SIGN": True, "SENS-Q1-CHANGE": True})
        finally:
            analysis.close()
    assert json.loads((python_project / "analysis_python_report.json").read_text(encoding="utf-8"))["actual_python_execution"]
    negative = project / "mixed-rejected"
    negative.mkdir()
    shutil.copytree(python_project / QUESTION, negative / QUESTION)
    shutil.copyfile(python_project / "input.json", negative / "input.json")
    negative_state = deepcopy(yaml.safe_load((python_project / "state/project_state.yaml").read_text(encoding="utf-8")))
    negative_state["subproblems"].pop("Q2")
    save_state(negative, negative_state)
    opposite = matlab_downstream(negative, register_code=False)
    delivery = load_module("same_backend_rejection_delivery", "scripts/validate_code_delivery.py")
    before_state = (negative / "state/project_state.yaml").read_bytes()
    before_primary = file_hash(negative / QUESTION / "问题一求解结果.xlsx")
    issues, config = delivery.validate_script(negative, opposite, "primary")
    assert any("项目后端与源码/RUN_CONFIG/协议不一致" in issue for issue in issues), issues
    assert not any("缺少" in issue or "不存在" in issue for issue in issues), issues
    try:
        delivery.update_state(negative, config, opposite)
    except ValueError as exc:
        assert "项目后端与源码/RUN_CONFIG/协议不一致" in str(exc), str(exc)
    else:
        raise AssertionError("Opposite-backend Q2 delivery was accepted")
    assert (negative / "state/project_state.yaml").read_bytes() == before_state
    assert file_hash(negative / QUESTION / "问题一求解结果.xlsx") == before_primary
    negative_state["subproblems"]["Q2"] = {"solver_execution": {
        "primary": {"backend": "matlab", "selection_reason": "Retired mixed-stage history"}}}
    save_state(negative, negative_state)
    q1_issues, _ = delivery.validate_script(negative, negative / QUESTION / "问题一求解.py", "primary")
    assert any("legacy stage selectors" in issue or "历史" in issue for issue in q1_issues), q1_issues
    (project / "same_backend_acceptance_report.json").write_text(json.dumps({"status": "passed", "cases": [
        "Python project: accepted Q1 -> real Q2 = 1.5 and required Q1 analysis = [4,3,2]",
        "MATLAB project: accepted Q1 -> native Q2 = 1.5 and native Q1 analysis = [4,3,2]",
        "Python project rejects opposite MATLAB Q2 delivery and mixed Q2 history even when checking Q1"],
        "common_receipt_version": "2.0.0", "matlab_release": report["matlab_release"]}), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "verify"])
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        assert args.source is not None
        prepare(args.source.resolve(), args.project.resolve())
    else:
        verify(args.project.resolve())
