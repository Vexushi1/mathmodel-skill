"""Shared raw-State cases for the offline Python and native MATLAB producers."""
from pathlib import Path
import json
import shutil

import openpyxl
import yaml

from tests.current_receipt_fixture import instantiate_stage

ROOT = Path(__file__).resolve().parents[1]
CONTEXT_CASES = ROOT / "tests/fixtures/solver_backends/project_context_cases.json"


def context_cases():
    return json.loads(CONTEXT_CASES.read_text(encoding="utf-8"))


def full_machine_state():
    payload = yaml.safe_load((ROOT / "state/project_state.example.yaml").read_bytes())
    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)


def changed_state_text(case):
    return case.get("after_start_state_text", "project:\n  evidence_format: 1.0.0\n")


def prepare_case(root, backend, case):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    suffix = ".m" if backend == "matlab" else ".py"
    code_name = "q1_solver.m" if backend == "matlab" else "问题一求解.py"
    roles = [{"role": "model", "kind": "raw", "format": "bytes"}]
    if case.get("raw_named_attachment"):
        roles = [{"role": "model", "kind": "raw", "format": "xlsx", "sheet": "模型输入",
                  "fields": [{"name": "coefficient", "type": "number", "unit": "1"},
                             {"name": "right_hand_side", "type": "number", "unit": "1"}]}]
    if not case["allowed"] and not case.get("after_start"):
        roles = [{"role": "model", "kind": "raw", "format": "xlsx", "sheet": "模型输入"}]
    code, _, _ = instantiate_stage(root, ROOT / "templates/code/current" / ("q1_solver" + suffix),
        "问题一求解/" + code_name, updates={"input_roles": roles, **case.get("config_overrides", {})})
    model = root / "input.json"
    model.write_text('{"coefficient":2,"right_hand_side":6}', encoding="utf-8")
    if case.get("raw_named_attachment"):
        model = root / "结果数据表/问题一/问题一求解结果.xlsx"
        model.parent.mkdir(parents=True)
        book = openpyxl.Workbook()
        book.active.title = "模型输入"
        book.active.append(["coefficient", "right_hand_side"])
        book.active.append([2, 6])
        book.save(model)
        book.close()
    if "state_text" in case:
        state = root / "state/project_state.yaml"
        state.parent.mkdir()
        state.write_bytes(case["state_text"].encode("utf-8"))
    if "state_hex" in case:
        state = root / "state/project_state.yaml"
        state.parent.mkdir(exist_ok=True)
        state.write_bytes(bytes.fromhex(case["state_hex"]))
    for marker in case.get("directories", []):
        (root / marker).mkdir(parents=True, exist_ok=True)
    for marker in case.get("files", []):
        path = root / marker
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")
    if case.get("root_entry"):
        for item in list(code.parent.iterdir()):
            shutil.move(str(item), str(root / item.name))
        code.parent.rmdir()
        code = root / code_name
    if case.get("after_start"):
        source = code.read_text(encoding="utf-8")
        raw = changed_state_text(case).encode("utf-8")
        if backend == "python":
            source = source.replace("    return run.write(tables)",
                f"    (run.root / 'state/project_state.yaml').write_bytes(bytes.fromhex({raw.hex()!r}))\n"
                "    return run.write(tables)")
        else:
            values = " ".join(str(byte) for byte in raw)
            source = source.replace("stage.finish(sheets);",
                "fid=fopen(fullfile(fileparts(fileparts(entrypoint)),'state','project_state.yaml'),'wb');\n"
                f"assert(fid>=0); fwrite(fid,uint8([{values}]),'uint8'); fclose(fid);\n"
                "stage.finish(sheets);")
        code.write_text(source, encoding="utf-8", newline="\n")
    return code, model if case["allowed"] or case.get("after_start") else root / "missing.xlsx"


def extra_cases():
    return [
        {"name": "no_state", "allowed": True},
        {"name": "raw_named_attachment", "allowed": True, "raw_named_attachment": True, "repeat": True},
        {"name": "invalid_utf8", "allowed": False, "state_hex": "70726f6a6563743a0a202065766964656e63655f666f726d61743a20322e302e300aff"},
        {"name": "state_directory", "allowed": False, "directories": ["state/project_state.yaml"]},
        {"name": "empty_state_directory", "allowed": False, "directories": ["state"]},
        {"name": "state_parent_file", "allowed": False, "files": ["state"]},
        {"name": "framework_only", "allowed": False, "files": ["模型论文框架.md"]},
        {"name": "sync_report_only", "allowed": False, "files": ["sync_report.yaml"]},
        {"name": "final_latex_only", "allowed": False, "directories": ["final_latex"]},
        {"name": "draft_docx_only", "allowed": False, "directories": ["draft_docx"]},
        {"name": "pending_transaction", "allowed": False, "state_text": "project:\n  evidence_format: 2.0.0\n", "files": ["state/.project_transaction.yaml"]},
        {"name": "root_entry", "allowed": False, "root_entry": True, "state_text": "project:\n  evidence_format: 2.0.0\n"},
        {"name": "root_entry_same_name", "allowed": False, "root_entry": True, "same_named_root": True,
         "state_text": "project:\n  evidence_format: 2.0.0\n"},
        {"name": "state_changes_after_start", "allowed": False, "after_start": True,
         "state_text": "project:\n  evidence_format: 2.0.0\n"},
        {"name": "retired_field_after_start", "allowed": False, "after_start": True,
         "state_text": "project:\n  evidence_format: 2.0.0\n",
         "after_start_state_text": "project:\n  evidence_format: 2.0.0\nsubproblems: {Q1: {semantic_hash: null}}\n"},
        {"name": "untyped_dependency_after_start", "allowed": False, "after_start": True,
         "state_text": "project:\n  evidence_format: 2.0.0\n",
         "after_start_state_text": "project:\n  evidence_format: 2.0.0\nsubproblems: {Q1: {depends_on: [Q2]}}\n"},
        {"name": "unselected_plot_hash_after_start", "allowed": False, "after_start": True,
         "state_text": "project:\n  evidence_format: 2.0.0\n",
         "after_start_state_text": "project:\n  evidence_format: 2.0.0\nsubproblems: {Q1: {artifact_hashes: {matlab_script: null}}}\n"},
    ]


def prepare_native_context_cases(root, canonical_state):
    root = Path(root).resolve()
    cases = [*context_cases(), *extra_cases(),
             {"name": "canonical_project", "allowed": True, "state_text": canonical_state},
             {"name": "full_machine_state", "allowed": True, "state_text": full_machine_state()}]
    retired = {"ordinary_experiment_protocol_version": "1.0.0", "analysis_comparison_protocol_version": "1.0.0",
               "primary_quality_protocol_version": "1.1.0", "data_paths": ["input.json"],
               "auxiliary_data_paths": [], "data_identity_mode": "combined", "data_sha256": "a" * 64,
               "auxiliary_data_sha256": "b" * 64}
    cases.extend({"name": "retired_" + key, "allowed": False, "config_overrides": {key: value},
                  "expected_identifier": "HSK:Configuration"} for key, value in retired.items())
    cases.extend([
        {"name": "invalid_quality_digest", "allowed": False, "config_overrides": {"primary_quality_spec_sha256": "z" * 64},
         "expected_identifier": "HSK:Configuration"},
        {"name": "comparison_digest_wrong_stage", "allowed": False, "config_overrides": {"analysis_comparison_plan_sha256": "a" * 64},
         "expected_identifier": "HSK:Configuration"},
    ])
    manifest = []
    for case in cases:
        project = root / "context-cases" / case["name"]
        if case.get("same_named_root"):
            project = project / "问题一求解"
        code, model = prepare_case(project, "matlab", case)
        manifest.append({"name": case["name"], "allowed": case["allowed"],
                         "project": project.relative_to(root).as_posix(),
                         "directory": code.parent.relative_to(root).as_posix(),
                         "model": model.relative_to(root).as_posix(),
                         "state_changes_after_start": bool(case.get("after_start")),
                         "expected_state_text": changed_state_text(case) if case.get("after_start") else "",
                         "repeat": bool(case.get("repeat")),
                         "expected_identifier": case.get("expected_identifier", "HSK:ProjectContext")})
    (root / "context-cases.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
