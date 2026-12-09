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
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import validate_code_delivery as delivery
import validate_user_execution as receipt
from stage_inputs import capture_roles
from tests.test_solver_backend_end_to_end import check_ordinary_experiments

TABLE_ROLE = {
    "role": "samples", "kind": "raw", "format": "xlsx", "sheet": "Samples",
    "fields": [{"name": "Id", "type": "text", "unit": "1"},
               {"name": "Rate", "type": "number", "unit": "L/s"},
               {"name": "Count", "type": "integer", "unit": "1"}],
    "keys": ["Id"], "rows": [3, 4],
}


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
    deliver_stage(root, backend, "primary", dependencies)


def deliver_stage(root, backend, stage, dependencies, primary_sha=None):
    stem = "q1_solver" if stage == "primary" else "q1_analysis"
    extension = ".m" if backend == "matlab" else ".py"
    template = ROOT / "templates/code/current" / (stem + extension)
    name = template.name if backend == "matlab" else ("问题一求解.py" if stage == "primary" else "问题一结果深化分析.py")
    code = root / "问题一求解" / name
    text = template.read_text(encoding="utf-8")
    if primary_sha is not None:
        text = text.replace("__ACCEPTED_PRIMARY_SHA256__", primary_sha)
    if backend == "matlab":
        config = re.search(r"RUN_CONFIG = jsondecode\('(.*?)'\);", text)
        spec = json.loads(config[1])
        spec["code_dependencies"] = dependencies
        text = text[:config.start(1)] + json.dumps(spec, ensure_ascii=False, separators=(",", ":")) + text[config.end(1):]
    else:
        text, count = re.subn(r"""(["']code_dependencies["']:\s*)\[\]""",
                              lambda match: match[1] + repr(dependencies), text, count=1)
        assert count == 1
    code.write_text(text, encoding="utf-8")
    issues, config = delivery.validate_script(root, code, stage)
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


def prepare_analysis(root):
    state_path = root / "state/project_state.yaml"
    state = yaml.safe_load(state_path.read_bytes())
    q1 = state["subproblems"]["Q1"]
    q1.update(result_analysis_requirement_reason="检验系数变化后解的数值与符号", analysis_methods=["参数敏感性"])
    state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
    config = delivery.STAGE_CODE.parse_stage_config(root / q1["code"])[1]
    deliver_stage(root, config["solver_backend"], "analysis", config["code_dependencies"],
                  q1["validated_artifact_hashes"]["solution_workbook"])
    if config["solver_backend"] == "matlab":
        (root / "table-role.json").write_text(json.dumps([TABLE_ROLE]), encoding="utf-8")
        book = openpyxl.Workbook()
        try:
            sheet = book.active
            sheet.title = "Samples"
            for row in (("Count", "Id", "Rate"), (0, "unused", 0), (3, "001", 1.25), (5, "002", -2.5)):
                sheet.append(row)
            book.save(root / "base.xlsx")
            sheet.row_dimensions[1].height = 30
            book.save(root / "restyled.xlsx")
            sheet["C4"] = -2.25
            book.save(root / "changed.xlsx")
        finally:
            book.close()


def verify_native_tables(root):
    native = json.loads((root / "native-table-reads.json").read_text(encoding="utf-8-sig"))
    canonical = {}
    for name in ("base", "restyled", "changed"):
        observed = capture_roles([TABLE_ROLE], {"samples": root / f"{name}.xlsx"})
        member, = observed.trusted_members
        assert observed.values["samples"].values.tolist() == [
            ["001", 1.25, 3], ["002", -2.25 if name == "changed" else -2.5, 5]]
        assert native[name]["input_members"] == observed.input_members
        assert native[name]["data_sha256"] == observed.data_sha256
        canonical[name] = member["canonical_value_sha256"]
    assert native["base"]["data_sha256"] != native["restyled"]["data_sha256"]
    assert canonical["base"] == canonical["restyled"] != canonical["changed"]


def verify_analysis(root):
    path = root / "state/project_state.yaml"
    state = yaml.safe_load(path.read_bytes())
    primary = root / state["subproblems"]["Q1"]["solution_workbook"]
    primary_sha = state["subproblems"]["Q1"]["validated_artifact_hashes"]["solution_workbook"]
    candidate, = (root / "_candidates").glob("*/问题一结果深化分析.xlsx")
    issues = receipt.promote_candidate(root, candidate, write=True)
    if issues:
        raise ValueError(issues)
    saved = yaml.safe_load(path.read_bytes())
    q1 = saved["subproblems"]["Q1"]
    assert q1["analysis_execution_status"] == "accepted" and q1["result_analysis_status"] == "passed"
    official = root / q1["result_analysis_workbook"]
    assert q1["result_analysis_workbook"] == "问题一求解/问题一结果深化分析.xlsx"
    assert official.read_bytes() == candidate.read_bytes()
    assert q1["validated_artifact_hashes"]["result_analysis_workbook"] == hashlib.sha256(official.read_bytes()).hexdigest()
    assert hashlib.sha256(primary.read_bytes()).hexdigest() == primary_sha == q1["validated_artifact_hashes"]["solution_workbook"]
    with official.open("rb") as handle:
        book = openpyxl.load_workbook(handle, read_only=True, data_only=True)
        try:
            expected = {"SENS-Q1-SIGN": [4, 3, 2], "SENS-Q1-CHANGE": [1, 0, 1]}
            check_ordinary_experiments(book, expected, {key: True for key in expected})
            facts = dict(book["运行配置"].values)
        finally:
            book.close()
    assert facts["run_id"] == candidate.parent.name and facts["run_receipt_version"] == "2.0.0"
    assert facts["primary_workbook_sha256"] == primary_sha
    assert facts["repetitions_or_scenarios"] == 3 and facts["actual_stop_reason"] == "all_scenarios_completed"
    if state["execution"]["solver_backend"] == "matlab":
        assert facts["matlab_release"] == "2024b"
        verify_native_tables(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "verify", "prepare-analysis", "verify-analysis"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--backend", choices=["python", "matlab"], default="matlab")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.root.resolve(), args.backend)
    elif args.action == "verify":
        verify(args.root.resolve())
    elif args.action == "prepare-analysis":
        prepare_analysis(args.root.resolve())
    else:
        verify_analysis(args.root.resolve())
