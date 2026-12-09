"""Current auxiliary-role smoke, also used by unit tests and MATLAB CI."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
import analysis_prerequisites as prerequisites
import stage_code
import validate_code_delivery as delivery
import validate_user_execution as receipts
from tests.current_receipt_fixture import (instantiate_stage as copy_stage, file_hash, promote_stage, save_state)
from tests.test_solver_backend_preprocessing import MODEL_ROLE, prepare_native_preprocessing


def instantiate_stage(root, backend, stage, state):
    root = Path(root).resolve()
    entry = state["subproblems"]["Q1"]
    suffix = "m" if backend == "matlab" else "py"
    stem = "q1_solver" if stage == "primary" else "q1_analysis"
    name = stem + ".m" if backend == "matlab" else ("问题一求解.py" if stage == "primary" else "问题一结果深化分析.py")
    updates = {"input_roles": [MODEL_ROLE, {"role": "constraints", "kind": "auxiliary", "format": "bytes"}]}
    if stage == "analysis":
        updates["primary_workbook_sha256"] = file_hash(root / entry["solution_workbook"])
        entry.update(result_analysis_status="pending", analysis_methods=["参数敏感性"],
                     result_analysis_requirement_reason="Synthetic coefficient stress test")
    save_state(root, state)
    code, config, _ = copy_stage(root, ROOT / f"templates/code/current/{stem}.{suffix}",
                                  "问题一求解/" + name, updates=updates)
    return code, config


def prepare_project(root, backend):
    root = Path(root).resolve()
    state, _ = prepare_native_preprocessing(root)
    (root / "constraints.json").write_text('{"right_hand_side_offset":2}', encoding="utf-8")
    state["data"]["sources"].append({"name": "constraints", "path": "constraints.json", "role": "auxiliary constraint"})
    state["execution"] = {"solver_backend": backend, "solver_backend_selection_reason": "Synthetic whole-project auxiliary fixture"}
    state["subproblems"]["Q1"].update(selected_model="a*x=b+offset", result_quality_status="pending",
                                        result_analysis_status="pending", capabilities={"requires_equilibrium_residual": True})
    save_state(root, state)
    return state


def deliver_stage(root, backend, stage, state, matlab_command=None):
    root = Path(root).resolve()
    code, config = instantiate_stage(root, backend, stage, state)
    native = {}
    errors, parsed = delivery.validate_script(root, code, stage, matlab_command=matlab_command,
                                              require_native=backend == "matlab" and bool(matlab_command), native_report=native)
    assert errors == [], errors
    delivery.update_state(root, parsed, code)
    state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
    return state, code, config, native


def run_smoke(root, backend, matlab_command=None):
    root = Path(root).resolve()
    state = prepare_project(root, backend)
    preprocessing_bytes = (root / state["preprocessing"]["workbook"]).read_bytes()
    outcomes = []
    primary_bytes = None
    for stage in ("primary", "analysis"):
        state, code, config, native = deliver_stage(root, backend, stage, state, matlab_command)
        if backend == "python":
            command = [sys.executable, str(code), "--input", f"model={root / state['preprocessing']['workbook']}",
                       "--input", f"constraints={root / 'constraints.json'}"]
        else:
            assert matlab_command, "Native MATLAB command required"
            directory = str(code.parent).replace("'", "''")
            quote = lambda p: str(p).replace("'", "''")
            model = quote(root / state["preprocessing"]["workbook"])
            auxiliary = quote(root / "constraints.json")
            command = [matlab_command, "-batch", f"cd('{directory}'); {code.stem}(struct('model','{model}','constraints','{auxiliary}'));"]
        result = subprocess.run(command, capture_output=True, text=True, env={**os.environ, "PYTHONUTF8": "1"})
        (root / f"{stage}_native.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        assert result.returncode == 0, result.stdout + result.stderr
        candidate, = (root / "_candidates").glob("*/" + Path(config["expected_workbook"]).name)
        errors, workbook, state = promote_stage(root, candidate)
        assert errors == [], errors
        metadata, errors = receipts.configuration_map(workbook)
        assert errors == [] and metadata["run_receipt_version"] == "2.0.0"
        assert metadata["auxiliary_data_sha256"] == hashlib.sha256(
            b"constraints\0" + bytes.fromhex(file_hash(root / "constraints.json"))).hexdigest()
        book = openpyxl.load_workbook(workbook, data_only=True)
        try:
            if stage == "primary":
                values = dict(book["核心指标"].iter_rows(min_row=2, values_only=True))
                assert values["解"] == 4, values  # Auxiliary input changes the actual result.
                primary_bytes = workbook.read_bytes()
            else:
                rows = book["参数敏感性"].iter_rows(values_only=True)
                headers = next(rows)
                records = [dict(zip(headers, row)) for row in rows]
                identifier = stage_code.parse_stage_config(code, backend)[1]["ordinary_experiments"][0]["id"]
                values = [row["结果指标"] for row in records if row["检验ID"] == identifier]
                assert len(values) == 3 and all(abs(a-b) < 1e-12 for a,b in zip(values, [8/1.5, 4, 8/3]))
                assert (root / state["subproblems"]["Q1"]["solution_workbook"]).read_bytes() == primary_bytes
        finally:
            book.close()
        save_state(root, state)
        outcomes.append({"stage": stage, "native_exit": result.returncode, "code_analyzer": native, "receipt_accepted": True})
    assert (root / state["preprocessing"]["workbook"]).read_bytes() == preprocessing_bytes
    before = (root / "constraints.json").read_bytes()
    (root / "constraints.json").write_text('{"right_hand_side_offset":99}', encoding="utf-8")
    try:
        assert prerequisites.primary_issues(root, state, state["subproblems"]["Q1"], require_project_policy=True)
        assert receipts.validate_one(root, root / state["subproblems"]["Q1"]["solution_workbook"], deepcopy(state), False)
    finally:
        (root / "constraints.json").write_bytes(before)
    result = {"backend": backend, "synthetic_only": True, "auxiliary_changes_answer": True,
              "preprocessing_preserved": True, "primary_preserved": True, "drift_rejected": True, "stages": outcomes}
    (root / "auxiliary_smoke_report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--backend", choices=("python", "matlab"), required=True)
    parser.add_argument("--matlab-command")
    args = parser.parse_args()
    print(json.dumps(run_smoke(args.project.resolve(), args.backend, args.matlab_command), ensure_ascii=False))
