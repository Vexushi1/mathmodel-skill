"""Prepare or verify the current receipt with an actual Python or MATLAB solve."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_code_delivery as delivery
import validate_user_execution as receipt


def prepare(root, backend="matlab"):
    folder = root / "问题一求解"
    folder.mkdir(parents=True)
    (root / "model.json").write_text('{"coefficient":2,"right_hand_side":6,"sensitivity_coefficients":[1.5,2,3]}', encoding="utf-8")
    state = {"project": {"evidence_format": "2.0.0", "current_phase": "solve_validate"},
             "execution": {"solver_backend": backend, "solver_backend_selection_reason": "Fixture tests the selected native backend"},
             "preprocessing": {"decision": "not_needed", "status": "not_applicable", "quality_status": "not_applicable"},
             "data": {"active_source_mode": "raw", "sources": [{"name": "model", "path": "model.json"}]},
             "subproblems": {"Q1": {"status": "designed", "capabilities": {}, "selected_model": "a*x=b",
                                     "result_quality_status": "pending", "result_analysis_status": "pending"}}}
    (root / "state").mkdir()
    (root / "state/project_state.yaml").write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
    paths = (["current/hsk_stage_run.m", "matlab/hsk_read_roles.m"] if backend == "matlab"
             else ["current/stage_run.py", "hsk_pipeline/role_inputs.py"])
    dependencies = []
    for relative in paths:
        src = ROOT / "templates/code" / relative
        helper = folder / src.name
        shutil.copyfile(src, helper)
        dependencies.append({"path": helper.relative_to(root).as_posix(),
                             "sha256": hashlib.sha256(helper.read_bytes()).hexdigest()})
    if backend == "matlab":
        code = folder / "q1_solver.m"
        text = (ROOT / "templates/code/current/q1_solver.m").read_text(encoding="utf-8")
        config = re.search(r"RUN_CONFIG = jsondecode\('(.*?)'\);", text)
        spec = json.loads(config[1])
        spec["code_dependencies"] = dependencies
        text = text[:config.start(1)] + json.dumps(spec, ensure_ascii=False, separators=(",", ":")) + text[config.end(1):]
    else:
        code = folder / "问题一求解.py"
        text = (ROOT / "templates/code/current/q1_solver.py").read_text(encoding="utf-8")
        text = text.replace('"code_dependencies": []', '"code_dependencies": ' + repr(dependencies))
    code.write_text(text, encoding="utf-8")
    issues, config = delivery.validate_script(root, code, "primary")
    if issues:
        raise ValueError(issues)
    delivery.update_state(root, config, code)


def verify(root):
    candidate, = (root / "_candidates").glob("*/问题一求解结果.xlsx")
    issues = receipt.promote_candidate(root, candidate, write=True)
    if issues:
        raise ValueError(issues)
    with (root / "问题一求解/问题一求解结果.xlsx").open("rb") as handle:
        book = openpyxl.load_workbook(handle, data_only=True)
        try:
            assert dict(book["核心指标"].values)["解"] == 3
            facts = dict(book["运行配置"].values)
            member, = json.loads(facts["input_members"])
            assert member["role"] == "model"
            assert member["byte_sha256"] == hashlib.sha256((root / "model.json").read_bytes()).hexdigest()
            assert facts["run_id"] == candidate.parent.name
            assert facts["run_receipt_version"] == "2.0.0"
        finally:
            book.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "verify"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--backend", choices=["python", "matlab"], default="matlab")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.root.resolve(), args.backend)
    else:
        verify(args.root.resolve())
