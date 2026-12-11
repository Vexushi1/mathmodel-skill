#!/usr/bin/env python3
"""Replay one fixed maintenance project, migrate a copy, and restore its old pin."""
from __future__ import annotations

import argparse
import ast
from copy import deepcopy
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import importlib
import importlib.metadata
import importlib.util
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zipfile

import openpyxl
import yaml


REFERENCE = "287b4ed0f8a2185750872cd181a2b5674070b9ed"
DRIVER = ".github/maintenance/v12_release_rehearsal.py"
STATE = "state/project_state.yaml"
FRAMEWORK = "模型论文框架.md"
PIN = "PROJECT_PIN.json"
DIRECTORY = "问题一求解"
SCRIPTS = {"primary": f"{DIRECTORY}/问题一求解.py", "analysis": f"{DIRECTORY}/问题一结果深化分析.py"}
BOOKS = {"primary": f"{DIRECTORY}/问题一求解结果.xlsx", "analysis": f"{DIRECTORY}/问题一结果深化分析.xlsx"}
INPUT = b"x,y\n0,5\n1,-2\n"
APPROVAL_FIELDS = (
    "model_challenge_status", "human_model_approval_status", "semantic_revision",
    "approved_semantic_revision", "semantic_identity_schema_version", "semantic_identity_hash",
    "validated_semantic_identity_hash", "approved_semantic_identity_hash", "semantic_text_hash",
)
NUMERIC_LAYERS = {"data", "primary_code", "analysis_code", "solution_workbook", "result_analysis_workbook"}
PLAN = {"id": "SENS-Q1-COST", "method": "parameter_sensitivity", "target": "正比例成本扰动",
        "claim": "所测成本尺度下最优决策不变"}
PROSE = """两个成本对象按 data.csv 的行键 0、1 排列，成本为 5、-2 CNY。
决策 z_0、z_1 属于 {0,1}，工作簿 x_0、x_1 与它们逐项对应，决策单位为 1。
目标为最小化 5*z_0-2*z_1，无跨对象约束；完整枚举四个二元组合。
输入为完整有限成本，不需预处理。深化对成本整体乘 0.8、1、1.2，逐尺度重新枚举。
Q1-REQ-01：主簿核心指标给出最小成本及 CNY 单位。
Q1-REQ-02：主簿决策变量明细返回两个对象的决策。
Q1-REQ-03：主簿约束违反检查逐对象核二元可行性。
Q1-REQ-04：深化簿参数敏感性返回三个成本尺度的实际目标。
Q1-REQ-05：两簿记录完整运行数量和停止理由，深化记录决策稳定性。
批准字段来自固定旧版维护夹具，不是真实用户批准或已执行的独立双审。"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def read_state(root):
    return yaml.safe_load((root / STATE).read_bytes())


def save_state(root, state):
    write_text(root / STATE, yaml.safe_dump(state, allow_unicode=True, sort_keys=False))


def field_changes(before, after, prefix=""):
    if isinstance(before, dict) and isinstance(after, dict):
        changes = []
        for key in sorted(set(before) | set(after)):
            name = f"{prefix}.{key}" if prefix else key
            if key not in before or key not in after:
                changes.append({"field": name, "before_present": key in before,
                                "after_present": key in after, "before": before.get(key), "after": after.get(key)})
            else:
                changes.extend(field_changes(before[key], after[key], name))
        return changes
    return [] if before == after else [{"field": prefix, "before": before, "after": after}]


def inventory(root):
    """Observe ordinary files and every directory, including hidden and empty ones."""
    result = {}

    def visit(path):
        info = path.lstat()
        relative = path.relative_to(root).as_posix()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(path, "is_junction", lambda: False)(),
                f"unexpected link in maintenance project: {relative}")
        row = {"mtime_ns": info.st_mtime_ns}
        if stat.S_ISDIR(info.st_mode):
            row["type"] = "directory"
            result[relative] = row
            for child in sorted(path.iterdir(), key=lambda p: p.name):
                visit(child)
        else:
            require(stat.S_ISREG(info.st_mode), f"unexpected file type: {relative}")
            raw = path.read_bytes()
            result[relative] = {**row, "type": "file", "bytes": len(raw), "sha256": digest(raw)}

    visit(root)
    return result


def content_inventory(value):
    return {path: {key: item for key, item in row.items() if key != "mtime_ns"}
            for path, row in value.items()}


def manifest_diff(before, after):
    return [{"path": name, "before": before.get(name), "after": after.get(name)}
            for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)]


def snapshot(root, target):
    before = inventory(root)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative, row in before.items():
            name = "project/" + ("" if relative == "." else relative)
            if row["type"] == "directory":
                archive.writestr(name.rstrip("/") + "/", b"")
            else:
                archive.write(root / relative, name)
    require(inventory(root) == before, "snapshot changed its project")
    write_json(target.with_suffix(".inventory.json"), before)
    with zipfile.ZipFile(target) as archive:
        require(archive.testzip() is None, "snapshot CRC failed")
    return {"path": str(target), "bytes": target.stat().st_size, "sha256": digest(target.read_bytes()),
            "manifest": str(target.with_suffix(".inventory.json")), "members": len(before)}


def restore(archive_path, target):
    require(not target.exists(), f"restore destination already exists: {target}")
    target.mkdir(parents=True)
    with zipfile.ZipFile(archive_path) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), "duplicate snapshot members")
        for member in archive.infolist():
            parts = PurePosixPath(member.filename).parts
            require(parts and parts[0] == "project" and ".." not in parts and not member.filename.startswith("/"),
                    "unexpected snapshot path")
            path = target.joinpath(*parts[1:])
            if member.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(member))
    expected = json.loads(archive_path.with_suffix(".inventory.json").read_text(encoding="utf-8"))
    require(content_inventory(inventory(target)) == content_inventory(expected), "restored content differs from snapshot")


def clean_environment():
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    return env


def constants(repo):
    path = repo / "tests/reading_numeric_fixture.py"
    raw = path.read_bytes()
    values = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in {"HEADER", "BINARY_PROGRAM", "HISTORICAL_RUN"}:
                values[name] = ast.literal_eval(node.value)
    require(set(values) == {"HEADER", "BINARY_PROGRAM", "HISTORICAL_RUN"}, "numerical source constants are incomplete")
    require(all(isinstance(value, str) for value in values.values()), "numerical constants must be text")
    return values, {"path": "tests/reading_numeric_fixture.py", "file_sha256": digest(raw),
                    "constants_sha256": {key: digest(value.encode("utf-8")) for key, value in values.items()}}


def binary_identity():
    return {
        "schema_version": "1.0.0", "question": "Q1", "research_object": "两个独立对象的二元成本选择",
        "data_scope": [{"id": "D1", "source": "data.csv", "role": "model", "rows": [0, 1],
                        "columns": {"x": "对象行键", "y": "成本 CNY"}}],
        "variables": [{"id": f"V{i}", "symbol": f"z_{i}", "role": "decision", "domain": "binary",
                       "unit": "1", "workbook_name": f"x_{i}"} for i in range(2)],
        "parameters": [{"id": "P0", "symbol": "c_0", "value": 5, "unit": "CNY"},
                       {"id": "P1", "symbol": "c_1", "value": -2, "unit": "CNY"},
                       {"id": "P2", "symbol": "s", "values": [0.8, 1, 1.2], "unit": "1"}],
        "assumptions": [{"id": "A1", "statement": "两行成本完整、有限且确定"},
                        {"id": "A2", "statement": "对象间没有耦合约束"},
                        {"id": "A3", "statement": "深化只对全部成本作声明的正比例缩放"}],
        "objective": {"sense": "minimize", "expression": "5*z_0-2*z_1"},
        "constraints": [{"id": f"C{i}", "expression": f"z_{i} in {{0,1}}"} for i in range(2)],
        "preprocessing_decision": "not_needed",
        "algorithm_semantics": {"model_family": "binary_linear_optimization", "solver_role": "exhaustive_enumeration",
                                "candidate_count": 4, "cost_scales": [0.8, 1, 1.2]},
        "dependencies": [],
    }


def inspect_model(semantic, root):
    text = (root / FRAMEWORK).read_text(encoding="utf-8")
    return semantic.inspect_question_semantics(semantic.question_sections(text)["Q1"], "Q1")


def load_old_helper(repo):
    path = repo / "tests/test_v900_semantic_identity_binding.py"
    spec = importlib.util.spec_from_file_location("e_fixed_old_approval_fixture", path)
    require(spec is not None and spec.loader is not None, "old approval helper cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def initialize_old(repo, root, evidence, semantic):
    helper = load_old_helper(repo)
    state = yaml.safe_load((repo / "state/project_state.example.yaml").read_bytes())
    state["project"].update(objectives=["optimization"], current_phase="solve_validate", state_generation=0,
                            version="synthetic-binary-maintenance", updated_at=utc())
    state["requirements"] = {"total": 1, "completed": [], "pending": ["Q1"]}
    state["data"].update(sources=[{"name": "model", "path": "data.csv", "role": "两个成本对象的原始输入"}],
                         locked_scope="两行，行键顺序 0/1，y 单位 CNY", active_source_mode="raw", version_hashes={})
    state["preprocessing"].update(decision="not_needed", level="none", status="not_applicable",
                                  quality_status="not_applicable", downstream_data_source="raw", operations=[],
                                  evidence=["两行成本均有限、行键唯一且顺序固定"], note="完整枚举直接读取两行原始成本")
    model = "二元成本最小化，全枚举"
    state["decisions"] = {"Q1": {"selected_model": model, "rejected_models": [],
                                 "key_reason": "四个二元组合可完整枚举", "solver_candidates": ["全枚举"],
                                 "validation_plan": ["逐对象二元可行性", "枚举完整性"],
                                 "result_analysis_candidates": ["正成本尺度敏感性"]}}
    question = state["subproblems"]["Q1"]
    state["subproblems"] = {"Q1": question}
    question.update(selected_model=model, classification={"objective": "optimization", "structures": ["static_tabular"]},
                    framework_section="### Q1：第一问", primary_execution_status="pending", analysis_execution_status="pending",
                    model_challenge_status="pending", human_model_approval_status="pending", semantic_revision=3,
                    complexity_sanity_note="两变量、四个二元组合，无跨对象耦合或隐藏缩量")
    state["variables"] = {"locked": ["z_0", "z_1", "c_0", "c_1", "s"],
                          "source": {"z_0": "对象 0 的二元决策，输出 x_0", "z_1": "对象 1 的二元决策，输出 x_1",
                                     "c_0": "data.csv 第一行成本 CNY", "c_1": "data.csv 第二行成本 CNY", "s": "正成本尺度"}}
    state["paper_framework"].update(last_synced_at=utc(), last_sync_scope="Q1 模型与 SIB 已登记，数值尚未运行")
    state["execution"] = {"solver_backend": "python", "solver_backend_selection_reason": "两变量全枚举无需额外求解器，统一使用 Python",
                          "python_version": platform.python_version(), "platform": platform.platform(),
                          "dependencies": {name: importlib.metadata.version(name)
                                           for name in ("PyYAML", "jsonschema", "pandas", "openpyxl", "pypdf")}}
    state["artifacts"] = {name: [] for name in ("code", "results", "figures", "papers")}
    state["risks"] = []
    state["next_gate"] = {"module": "solve_validate", "condition": "完整 State 与批准入口通过后交付主代码，尚未运行"}
    root.mkdir(parents=True, exist_ok=True)
    (root / ".rehearsal-empty").mkdir()
    (root / "data.csv").write_bytes(INPUT)
    sib = binary_identity()
    write_text(root / FRAMEWORK, helper.framework(sib, prose=PROSE))
    write_json(root / PIN, {"source_commit": REFERENCE, "startup_profile": "v11_full_read", "purpose": "synthetic_maintenance_fixture"})
    save_state(root, state)
    write_text(evidence / "before-approval-state.yaml", (root / STATE).read_text(encoding="utf-8"))
    (evidence / "frozen-model-framework.md").write_bytes((root / FRAMEWORK).read_bytes())
    write_json(evidence / "frozen-sib.json", sib)
    question.update(helper.structured_question(sib))
    question["semantic_text_hash"] = inspect_model(semantic, root)["semantic_text_hash"]
    save_state(root, state)
    (evidence / "approved-before-delivery-state.yaml").write_bytes((root / STATE).read_bytes())
    return {"sib": sib, "approval": {key: question[key] for key in APPROVAL_FIELDS},
            "helper_sha256": digest((repo / "tests/test_v900_semantic_identity_binding.py").read_bytes()),
            "framework_sha256": digest((root / FRAMEWORK).read_bytes()), "data_sha256": digest(INPUT)}


def migrate_copy(root, evidence, candidate_sha, semantic, state_validator):
    state = read_state(root)
    before = deepcopy(state)
    question = state["subproblems"]["Q1"]
    model = inspect_model(semantic, root)
    approval = {key: question[key] for key in APPROVAL_FIELDS}
    require(set(state["subproblems"]) == {"Q1"} and state["preprocessing"]["decision"] == "not_needed", "unsupported old fixture scope")
    require(not question["depends_on"] and "review_receipt_policy" not in state, "unexpected dependency or review policy")
    require((root / "data.csv").read_bytes() == INPUT, "old input changed")
    require(not (root / "state/.project_transaction.yaml").exists(), "old transaction must be resolved at its fixed pin")
    retired_directory = evidence / "retired-old-stage"
    require(not retired_directory.exists(), "retired output already exists")
    shutil.move(str(root / DIRECTORY), str(retired_directory))
    state["project"]["evidence_format"] = "2.0.0"
    question.pop("validation_status", None)
    for key in ("proposition_budget_status", "proposition_budget_reason"):
        state["paper_framework"].pop(key, None)
    for key in ("code", "result_analysis_code", "primary_code_sha256", "analysis_code_sha256", "solution_workbook",
                "result_analysis_workbook", "solver_execution", "data_hash", "validated_data_hash", "result_analysis_requirement_reason"):
        question.pop(key, None)
    for key in ("artifact_hashes", "validated_artifact_hashes"):
        for layer in NUMERIC_LAYERS:
            question[key].pop(layer, None)
    question.update(status="designed", primary_execution_status="pending", analysis_execution_status="pending",
                    result_quality_status="pending", result_analysis_status="pending", analysis_methods=[], evidence=[],
                    result_summary_status="stale", stale_layers=["framework"], artifacts_stale=True)
    state["artifacts"]["code"] = []
    state["artifacts"]["results"] = []
    state["project"]["current_phase"] = "solve_validate"
    state["requirements"] = {"total": 1, "completed": [], "pending": ["Q1"]}
    state["next_gate"] = {"module": "solve_validate", "condition": "旧结果保留在原快照，当前协议待重新交付与验收"}
    text = (root / FRAMEWORK).read_text(encoding="utf-8")
    write_text(root / FRAMEWORK, text + "\n本副本显式迁移：以上旧结果待当前协议重新运行与验收，原件保留在完整旧快照。\n")
    state["paper_framework"]["sha256"] = state_validator._sha256_text(root / FRAMEWORK)
    question["artifact_hashes"]["framework"] = state_validator._framework_section_hash(root / FRAMEWORK, question["framework_section"])
    state["paper_framework"]["sync_status"] = "current"
    require(question["artifact_hashes"]["framework"] != question["validated_artifact_hashes"]["framework"], "migration note did not stale the old framework")
    require(inspect_model(semantic, root) == model, "migration changed the approved model scope")
    require({key: question[key] for key in APPROVAL_FIELDS} == approval, "migration replaced approval")
    save_state(root, state)
    write_json(root / PIN, {"source_commit": candidate_sha, "startup_contract": "core/bootstrap.yaml#startup_contract",
                           "startup_event": "maintenance", "startup_profile": "scoped", "purpose": "synthetic_maintenance_fixture"})
    return {"changes": field_changes(before, state), "retired_directory": str(retired_directory),
            "preserved_approval": approval, "sib": model["identity"], "state_generation": state["project"]["state_generation"]}


def assemble_stage(repo, shared, root, stage, current):
    source_constants, provenance = constants(shared)
    config = {"stage": stage, "problem_name": "问题一", "solver_backend": "python", "random_seed": 2026,
              "solver": "exhaustive_binary_enumeration", "tolerance": 1e-8,
              "iteration_or_time_limit": "all binary choices", "expected_workbook": BOOKS[stage], "code_dependencies": []}
    state = read_state(root)
    if stage == "analysis":
        accepted = state["subproblems"]["Q1"]["validated_artifact_hashes"]["solution_workbook"]
        require(digest((root / BOOKS["primary"]).read_bytes()) == accepted, "analysis needs the accepted primary bytes")
        config.update(solver="binary_cost_scale_sweep", iteration_or_time_limit=3,
                      primary_workbook=BOOKS["primary"], primary_workbook_sha256=accepted,
                      ordinary_experiments=[deepcopy(PLAN)])
    code = root / SCRIPTS[stage]
    code.parent.mkdir(parents=True, exist_ok=True)
    source = source_constants["HEADER"] + source_constants["BINARY_PROGRAM"]
    if current:
        config.update(run_receipt_protocol_version="2.0.0", input_roles=[{"role": "model", "kind": "raw", "format": "bytes"}])
        for relative in ("current/stage_run.py", "hsk_pipeline/role_inputs.py"):
            original = repo / "templates/code" / relative
            target = code.parent / original.name
            if target.exists():
                require(target.read_bytes() == original.read_bytes(), "shared current stage helper changed")
            else:
                target.write_bytes(original.read_bytes())
            config["code_dependencies"].append({"path": target.relative_to(root).as_posix(), "sha256": digest(target.read_bytes())})
    else:
        fingerprints = importlib.import_module("artifact_fingerprint")
        config.update(run_receipt_protocol_version="1.1.0", data_paths=["data.csv"],
                      data_sha256=fingerprints.combined_hash([root / "data.csv"], root))
        config["primary_quality_protocol_version" if stage == "primary" else "ordinary_experiment_protocol_version"] = "1.0.0"
        require(source.count("from stage_run import StageRun") == 1, "historical adapter insertion point changed")
        source = source.replace("from stage_run import StageRun", source_constants["HISTORICAL_RUN"], 1)
    require(source.count("RUN_CONFIG = {}") == 1, "source configuration insertion point changed")
    source = source.replace("RUN_CONFIG = {}", "RUN_CONFIG = " + repr(config), 1)
    ast.parse(source)
    write_text(code, source)
    return {"source": SCRIPTS[stage], "source_sha256": digest(code.read_bytes()), "config": config, "shared_source": provenance}


def close_results(root, observation, semantic, state_validator):
    state = read_state(root)
    question = state["subproblems"]["Q1"]
    require(question["status"] == "analyzed", "both numerical stages must finish before framework closure")
    require(all(question[f"{stage}_execution_status"] == "accepted" for stage in SCRIPTS), "unaccepted numerical stage")
    require(question["result_quality_status"] == question["result_analysis_status"] == "passed", "unpassed numerical quality")
    require(not state["artifacts"]["figures"] and not state["artifacts"]["papers"], "unexpected figure/paper scope")
    for pattern in ("*.png", "*.svg", "*.pdf", "*.tex", "*.docx", "*.drawio"):
        require(not list(root.rglob(pattern)), "this maintenance project must not contain figures or papers")
    remaining = set(question.get("stale_layers", []))
    require(remaining <= {"framework", "matlab_script", "plot_script", "figure_bundle"}, "numeric or unknown stale layers remain")
    model = inspect_model(semantic, root)
    text = (root / FRAMEWORK).read_text(encoding="utf-8")
    prefix, separator, _ = text.partition("#### 结果摘要")
    require(bool(separator), "missing actual result-summary heading")
    summary = ("#### 结果摘要\n"
               f"实际主簿目标 {observation['primary']['objective']} CNY，x_0=0、x_1=1；两项二元违反量为 0。\n"
               "深化尺度 0.8、1、1.2 的实际成本为 -1.6、-2、-2.4 CNY，所测决策保持。\n"
               f"主结果来源：{BOOKS['primary']}；SHA-256={observation['primary']['workbook_sha256']}。\n"
               f"深化来源：{BOOKS['analysis']}；SHA-256={observation['analysis']['workbook_sha256']}。\n"
               "本记录只完成维护样例的数值与框架核对，没有生成图、论文或真实用户审批。\n")
    write_text(root / FRAMEWORK, prefix + summary)
    require(inspect_model(semantic, root) == model, "result closure changed model meaning or text")
    framework_hash = state_validator._framework_section_hash(root / FRAMEWORK, question["framework_section"])
    require(bool(framework_hash), "framework question heading not found")
    question["artifact_hashes"]["framework"] = framework_hash
    question["validated_artifact_hashes"]["framework"] = framework_hash
    question.update(result_summary_status="current", result_summary_anchor="#### 结果摘要", stale_layers=[], artifacts_stale=False)
    state["paper_framework"].update(sha256=state_validator._sha256_text(root / FRAMEWORK), sync_status="current",
                                    last_synced_at=utc(), last_sync_scope="Q1 两阶段真实数值及来源锚已核对")
    state["artifacts"]["code"] = list(SCRIPTS.values())
    state["artifacts"]["results"] = list(BOOKS.values())
    state["requirements"] = {"total": 1, "completed": ["Q1"], "pending": []}
    state["next_gate"] = {"module": "result_analysis", "condition": "两阶段数值已验，维护演练待只读重入与回滚核对"}
    save_state(root, state)
    return {"closed_stale_layers": sorted(remaining), "framework_sha256": state["paper_framework"]["sha256"],
            "question_framework_sha256": framework_hash, "semantic_text_hash": model["semantic_text_hash"]}


def worker(request_path):
    request = json.loads(request_path.read_text(encoding="utf-8"))
    repo, root, output = (Path(request[key]).resolve() for key in ("repo", "project", "owner_output"))
    require(root.is_relative_to(output / "projects") and request_path.is_relative_to(output / "workers"), "worker paths escape owned output")
    require(not repo.is_relative_to(output) and not output.is_relative_to(repo), "worker source/output overlap")
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(repo / "scripts"), str(repo / "tests")]
    semantic = importlib.import_module("semantic_identity")
    state_validator = importlib.import_module("validate_project_state")
    evidence, response = (Path(request[key]).resolve() for key in ("evidence", "response"))
    require(evidence.is_relative_to(output / "workers") and response.is_relative_to(output / "workers"),
            "worker evidence paths escape owned output")
    evidence.mkdir(parents=True, exist_ok=True)
    operation = request["operation"]
    if operation == "initialize_old":
        result = initialize_old(repo, root, evidence, semantic)
    elif operation == "migrate":
        result = migrate_copy(root, evidence, request["candidate_sha"], semantic, state_validator)
    elif operation == "assemble":
        result = assemble_stage(repo, Path(request["shared_root"]), root, request["stage"], request["current"])
    elif operation == "analysis_plan":
        state = read_state(root)
        question = state["subproblems"]["Q1"]
        require(question["primary_execution_status"] == "accepted" and question["result_quality_status"] == "passed", "primary must be accepted before analysis planning")
        question.update(result_analysis_requirement_reason="检查正成本尺度对二元最优决策的影响", analysis_methods=["参数敏感性"])
        save_state(root, state)
        result = {"analysis_methods": question["analysis_methods"], "reason": question["result_analysis_requirement_reason"]}
    elif operation == "close_results":
        result = close_results(root, request["observation"], semantic, state_validator)
    elif operation == "validated_copy":
        state = read_state(root)
        question = state["subproblems"]["Q1"]
        require(question["status"] == "analyzed" and not question["artifacts_stale"], "validated copy requires a closed analyzed project")
        require(request["max_constraint_violation"] == "0", "validated copy lacks actual feasibility evidence")
        question.update(status="validated", evidence=[*BOOKS.values(), FRAMEWORK], max_constraint_violation=0)
        save_state(root, state)
        result = {"status": "validated", "evidence": question["evidence"], "max_constraint_violation": 0}
    elif operation == "identity":
        question = read_state(root)["subproblems"]["Q1"]
        result = {"semantics": inspect_model(semantic, root), "approval": {key: question[key] for key in APPROVAL_FIELDS},
                  "validated_semantic_revision_present": "validated_semantic_revision" in question}
    else:
        raise ValueError(f"unknown worker operation: {operation}")
    imports = {}
    roots = [Path(request[key]).resolve() for key in ("reference_root", "shared_root")]
    for name, module in list(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if not filename:
            continue
        path = Path(filename).resolve()
        if path == Path(__file__).resolve():
            continue
        if any(path.is_relative_to(source) for source in roots):
            require(path.is_relative_to(repo), f"worker imported the other checkout: {name}")
            imports[name] = {"path": path.relative_to(repo).as_posix(), "sha256": digest(path.read_bytes())}
    require("semantic_identity" in imports and "validate_project_state" in imports, "worker source provenance incomplete")
    write_json(response, {"result": result, "imports": imports})
    return 0


def number(value, label):
    require(type(value) in (int, float, Decimal), f"{label}: expected a number, got {value!r}")
    result = Decimal(str(value))
    require(result.is_finite(), f"{label}: non-finite number")
    return result


def parsed_config(path):
    values = [ast.literal_eval(node.value) for node in ast.parse(path.read_bytes()).body
              if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "RUN_CONFIG"
                                                     for target in node.targets)]
    require(len(values) == 1 and isinstance(values[0], dict), "expected one literal RUN_CONFIG")
    return values[0]


def workbook_tables(path):
    """Read cells without calculating formulas or accepting cached formula values."""
    book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        tables = {}
        for sheet in book:
            values = []
            for row in sheet.iter_rows():
                for cell in row:
                    location = f"{sheet.title}!{getattr(cell, 'coordinate', 'empty cell')}"
                    require(cell.data_type not in {"f", "e"}, f"{location}: formula/error cell")
                    if type(cell.value) is float:
                        require(math.isfinite(cell.value), f"{location}: non-finite value")
                values.append([cell.value for cell in row])
            require(values and all(isinstance(name, str) and name for name in values[0]),
                    f"{sheet.title}: missing named columns")
            header = values[0]
            require(len(header) == len(set(header)), f"{sheet.title}: duplicate columns")
            tables[sheet.title] = {
                "columns": header,
                "rows": [(index, dict(zip(header, row))) for index, row in enumerate(values[1:], 2)
                         if any(value is not None for value in row)],
            }
        return tables
    finally:
        book.close()


def rows(tables, sheet, columns):
    require(sheet in tables, f"missing worksheet: {sheet}")
    table = tables[sheet]
    require(table["columns"] == columns, f"{sheet}: unexpected columns {table['columns']!r}")
    return table["rows"]


def receipt_values(tables):
    values = rows(tables, "运行配置", ["项目", "值"])
    keys = [row["项目"] for _, row in values]
    require(all(isinstance(key, str) and key for key in keys) and len(keys) == len(set(keys)), "duplicate/empty receipt keys")
    return {row["项目"]: row["值"] for _, row in values}


def independent_receipt(root, stage, current, tables):
    receipt = receipt_values(tables)
    source = root / SCRIPTS[stage]
    config = parsed_config(source)
    files = {SCRIPTS[stage]: digest(source.read_bytes())}
    expected_dependencies = [f"{DIRECTORY}/stage_run.py", f"{DIRECTORY}/role_inputs.py"] if current else []
    require([item["path"] for item in config["code_dependencies"]] == expected_dependencies, "unexpected source dependencies")
    for item in config["code_dependencies"]:
        actual = digest((root / item["path"]).read_bytes())
        require(actual == item["sha256"], "declared helper hash differs from actual bytes")
        files[item["path"]] = actual
    bundle = hashlib.sha256()
    for name in sorted(files):
        bundle.update(name.encode("utf-8") + b"\0" + bytes.fromhex(files[name]))
    raw_input = (root / "data.csv").read_bytes()
    input_sha = digest(raw_input)
    data_sha = digest((b"model\0" if current else b"data.csv\0") + bytes.fromhex(input_sha))
    expected = {
        "stage": stage, "problem_name": "问题一", "solver_backend": "python",
        "solver": "exhaustive_binary_enumeration" if stage == "primary" else "binary_cost_scale_sweep",
        "iteration_or_time_limit": "all binary choices" if stage == "primary" else 3,
        "run_receipt_version": "2.0.0" if current else "1.1.0",
        "execution_owner": "user", "execution_profile": "full_fidelity",
        "code_sha256": files[SCRIPTS[stage]], "code_bundle_sha256": bundle.hexdigest(),
        "data_sha256": data_sha,
        "actual_stop_reason": "all_binary_choices_enumerated" if stage == "primary" else "all_cost_scales_enumerated",
        "grid_or_time_range": "all declared inputs",
    }
    for key, value in expected.items():
        require(receipt.get(key) == value, f"{stage} receipt {key}: {receipt.get(key)!r} != {value!r}")
    for key, value in {"random_seed": Decimal(2026), "tolerance": Decimal("1e-8"),
                       "repetitions_or_scenarios": Decimal(4 if stage == "primary" else 3)}.items():
        require(number(receipt.get(key), f"{stage}.{key}") == value, f"{stage}: wrong {key}")
    require(receipt.get("fallback_used") is False, "fallback was used")
    for flag in ("reduced_data", "coarser_grid", "shorter_horizon", "fewer_repetitions", "relaxed_tolerance", "silent_solver_fallback"):
        require(receipt.get("allow_" + flag) is False, f"non-full-fidelity flag: {flag}")
    for key, value in (("solver_version", platform.python_version()), ("platform", platform.platform())):
        require(receipt.get(key) == value, f"receipt {key} differs from its actual runtime")
    if current:
        require(config["input_roles"] == [{"role": "model", "kind": "raw", "format": "bytes"}], "unexpected input role policy")
        members = json.loads(receipt["input_members"])
        require(members == [{"role": "model", "name": "data.csv", "byte_sha256": input_sha}], "receipt did not bind actual CSV bytes")
        require(re.fullmatch(r"[0-9a-f]{32}", str(receipt.get("run_id", ""))) is not None, "invalid run_id")
        require(number(receipt.get("elapsed_seconds"), "elapsed_seconds") >= 0, "negative elapsed time")
    else:
        key = "primary_quality_protocol_version" if stage == "primary" else "ordinary_experiment_protocol_version"
        require(receipt.get(key) == "1.0.0" and config.get("data_sha256") == data_sha, "old protocol/input identity differs")
    if stage == "analysis":
        primary_sha = digest((root / BOOKS["primary"]).read_bytes())
        require(config["primary_workbook"] == BOOKS["primary"] and config["primary_workbook_sha256"] == primary_sha
                and receipt.get("primary_workbook_sha256") == primary_sha, "analysis bound a different primary workbook")
        require(config["ordinary_experiments"] == [PLAN], "analysis experiment differs from the frozen plan")
    return receipt


def oracle(root, current, stages=("primary", "analysis"), *, bind_state=True):
    """Calculate this model independently from its CSV, then inspect the real XLSX cells."""
    raw = (root / "data.csv").read_bytes()
    require(raw == INPUT, "the fixed two-object input changed")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    data = list(reader)
    require(reader.fieldnames == ["x", "y"] and [row["x"] for row in data] == ["0", "1"], "CSV schema/object order differs")
    costs = [Decimal(row["y"]) for row in data]
    require(all(value.is_finite() and value != 0 for value in costs), "non-finite or tied zero cost")
    decisions = [int(value < 0) for value in costs]
    objective = sum((value * decision for value, decision in zip(costs, decisions)), Decimal(0))
    scales = [Decimal("0.8"), Decimal(1), Decimal("1.2")]
    expected_analysis = {scale: objective * scale for scale in scales}
    proofs, result = [], {"data_sha256": digest(raw), "oracle": "Decimal separable binary minimization"}
    state = read_state(root)
    question = state["subproblems"]["Q1"]
    for stage in stages:
        path = root / BOOKS[stage]
        tables = workbook_tables(path)
        actual_sha = digest(path.read_bytes())
        receipt = independent_receipt(root, stage, current, tables)
        layer = "solution_workbook" if stage == "primary" else "result_analysis_workbook"
        quality = "result_quality_status" if stage == "primary" else "result_analysis_status"
        if bind_state:
            require(question[f"{stage}_execution_status"] == "accepted" and question[quality] == "passed",
                    f"{stage}: State is not accepted/passed")
            require(question[layer] == BOOKS[stage] and question["validated_artifact_hashes"][layer] == actual_sha
                    and question["artifact_hashes"][layer] == actual_sha, f"{stage}: State does not bind actual accepted workbook")
            code_layer = "primary_code" if stage == "primary" else "analysis_code"
            require(question[code_layer + "_sha256"] == receipt["code_sha256"]
                    and question["validated_artifact_hashes"][code_layer] == receipt["code_sha256"],
                    f"{stage}: State does not bind actual accepted source")
            if current:
                selection = question["solver_execution"][stage]
                require(selection["bundle_sha256"] == selection["validated_bundle_sha256"] == receipt["code_bundle_sha256"],
                        f"{stage}: State does not bind actual accepted source bundle")
                require(selection["input_members"] == [{
                    "role": "model", "name": "data.csv", "byte_sha256": digest(raw), "kind": "raw",
                    "read_policy": {"role": "model", "kind": "raw", "format": "bytes"}, "path": "data.csv",
                }], f"{stage}: accepted State input members differ from actual CSV/policy")
        if bind_state and stage == "primary":
            data_hash = receipt["data_sha256"]
            if current:
                policy = json.dumps({"role": "model", "kind": "raw", "format": "bytes"},
                                    ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
                data_hash = digest(b"model\0raw\0" + len(policy).to_bytes(8, "big") + policy + bytes.fromhex(digest(raw)))
            require(question["data_hash"] == question["validated_data_hash"]
                    == question["artifact_hashes"]["data"] == question["validated_artifact_hashes"]["data"] == data_hash,
                    "State input identity differs from the actual fixed CSV and read policy")
        result[stage] = {"workbook_sha256": actual_sha, "receipt": receipt}
        if stage == "primary":
            metrics = rows(tables, "核心指标", ["指标", "数值", "单位"])
            require(len(metrics) == 1 and metrics[0][1]["指标"] == "目标函数值", "wrong primary metric key set")
            actual = metrics[0][1]
            require(number(actual["数值"], "objective") == objective and actual["单位"] == "CNY", "objective value/unit differs from independent oracle")
            proofs.append({"requirement": "Q1-REQ-01", "workbook": BOOKS[stage], "sheet": "核心指标", "row": metrics[0][0],
                           "value": str(number(actual["数值"], "objective")), "expected": str(objective), "unit": actual["单位"]})
            variables = rows(tables, "决策变量明细", ["变量", "取值", "单位"])
            require([row["变量"] for _, row in variables] == ["x_0", "x_1"], "decision object/order differs")
            for (index, row), expected in zip(variables, decisions):
                require(number(row["取值"], row["变量"]) == expected and row["单位"] == "1", "decision value/unit differs")
                proofs.append({"requirement": "Q1-REQ-02", "workbook": BOOKS[stage], "sheet": "决策变量明细",
                               "row": index, "object": row["变量"], "value": str(number(row["取值"], row["变量"])),
                               "expected": str(expected), "unit": row["单位"]})
            residuals = rows(tables, "约束违反检查", ["约束编号", "约束含义", "违反量", "容差", "是否满足", "Verification ID", "单位"])
            require([row["约束编号"] for _, row in residuals] == ["C0", "C1"], "constraint key/order differs")
            for index, row in residuals:
                require(row["Verification ID"] == "PQ-Q1-01" and row["单位"] == "1" and row["是否满足"] is True,
                        "wrong constraint identity/unit/pass flag")
                require(number(row["违反量"], "violation") == 0 and number(row["容差"], "tolerance") == Decimal("1e-8"),
                        "wrong binary feasibility residual/tolerance")
                proofs.append({"requirement": "Q1-REQ-03", "workbook": BOOKS[stage], "sheet": "约束违反检查",
                               "row": index, "object": row["约束编号"], "value": "0", "expected": "0", "unit": row["单位"]})
            quality_rows = rows(tables, "主结果质量门", ["Verification ID", "检查项", "是否通过", "证据", "判定关系",
                                                      "阈值或容差", "实际值", "证据工作表", "阈值来源", "单位"])
            require(len(quality_rows) == 1, "wrong quality item count")
            quality_row = quality_rows[0][1]
            require(quality_row["Verification ID"] == "PQ-Q1-01" and quality_row["是否通过"] is True
                    and quality_row["判定关系"] == "abs<=" and quality_row["证据工作表"] == "约束违反检查"
                    and quality_row["阈值来源"] == "mathematical_definition" and quality_row["单位"] == "1"
                    and number(quality_row["实际值"], "quality actual") == 0
                    and number(quality_row["阈值或容差"], "quality tolerance") == Decimal("1e-8"), "quality evidence differs")
            require(bool(rows(tables, "数据审计", ["等级", "检查项", "信息", "处理方式"])), "missing actual data audit")
            result[stage].update(objective=str(objective), decisions=decisions, max_constraint_violation="0", unit="CNY")
        else:
            design = rows(tables, "分析设计", ["风险来源", "分析问题", "方法", "指标", "通过标准", "检验ID"])
            require(len(design) == 1 and design[0][1]["检验ID"] == PLAN["id"] and design[0][1]["方法"] == "参数敏感性",
                    "wrong analysis design identity")
            sensitivity = rows(tables, "参数敏感性", ["参数", "基准值", "变化值", "结果指标", "检验ID", "观测状态"])
            keys = [(row["检验ID"], number(row["变化值"], "scale")) for _, row in sensitivity]
            require(len(keys) == 3 and set(keys) == {(PLAN["id"], scale) for scale in scales}, "wrong sensitivity composite key set")
            for index, row in sensitivity:
                scale = number(row["变化值"], "scale")
                observed = number(row["结果指标"], "sensitivity objective")
                require(row["观测状态"] == "completed" and row["参数"] == "成本比例"
                        and number(row["基准值"], "base scale") == 1 and observed == expected_analysis[scale],
                        "sensitivity result differs from independent oracle")
                proofs.append({"requirement": "Q1-REQ-04", "workbook": BOOKS[stage], "sheet": "参数敏感性",
                               "row": index, "key": [row["检验ID"], str(scale)], "value": str(observed),
                               "expected": str(expected_analysis[scale]), "unit_source": "frozen SIB and primary CNY; no analysis unit column"})
            stability = rows(tables, "结论稳定性汇总", ["核心结论", "分析方法", "稳定范围", "是否保持", "检验ID", "证据工作表", "主张处置"])
            require(len(stability) == 1 and stability[0][1]["检验ID"] == PLAN["id"]
                    and stability[0][1]["是否保持"] is True and stability[0][1]["证据工作表"] == "参数敏感性"
                    and stability[0][1]["主张处置"] == "support", "analysis stability evidence differs")
            result[stage]["objectives_by_scale"] = {str(scale): str(value) for scale, value in expected_analysis.items()}
            result[stage]["decision_trace_available"] = False
        proofs.append({"requirement": "Q1-REQ-05", "workbook": BOOKS[stage], "sheet": "运行配置",
                       "keys": ["repetitions_or_scenarios", "actual_stop_reason", "execution_profile"],
                       "count": receipt["repetitions_or_scenarios"], "stop_reason": receipt["actual_stop_reason"],
                       "profile": receipt["execution_profile"]})
    result["requirements"] = proofs
    return result


class Rehearsal:
    def __init__(self, reference, candidate, candidate_sha, output):
        self.reference, self.candidate, self.candidate_sha, self.output = reference, candidate, candidate_sha, output
        for name in ("logs", "projects", "snapshots", "workers", "sources"):
            (output / name).mkdir(parents=True, exist_ok=True)
        self.report = {
            "schema_version": "1.0.0", "status": "running", "started_at": utc(),
            "reference_sha": REFERENCE, "candidate_sha": candidate_sha,
            "driver": {"path": str(Path(__file__).resolve()), "sha256": digest(Path(__file__).read_bytes())},
            "approval_kind": "synthetic_maintenance_fixture", "human_statement": None,
            "independent_review_performed": False,
            "scope": "one fixed CSV project; no figure, paper, or real-user approval claim",
            "runner": {"python": platform.python_version(), "platform": platform.platform(),
                       **{key: os.environ.get(key) for key in
                          ("GITHUB_REPOSITORY", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "GITHUB_SHA")}},
            "commands": [], "checks": {}, "final_snapshots": {},
        }
        self.flush()

    def flush(self):
        write_json(self.output / "v12-release-rehearsal.json", self.report)

    def command(self, label, argv, cwd, *, reject=None):
        index = len(self.report["commands"]) + 1
        stem = f"{index:03d}-{label}"
        stdout_path, stderr_path = (self.output / "logs" / f"{stem}.{stream}.txt" for stream in ("stdout", "stderr"))
        command = [str(value) for value in argv]
        started, clock = utc(), time.perf_counter()
        exception = None
        try:
            completed = subprocess.run(command, cwd=cwd, env=clean_environment(), capture_output=True, timeout=120)
            code, stdout, stderr = completed.returncode, completed.stdout, completed.stderr
        except (OSError, subprocess.TimeoutExpired) as exc:
            code, stdout, stderr = None, getattr(exc, "stdout", None) or b"", getattr(exc, "stderr", None) or b""
            exception = f"{type(exc).__name__}: {exc}"
        stdout_path.write_bytes(stdout)
        stderr_path.write_bytes(stderr)
        result = {
            "label": label, "argv": command, "cwd": str(cwd), "started_at": started, "finished_at": utc(),
            "elapsed_seconds": time.perf_counter() - clock, "returncode": code, "exception": exception,
            "stdout": {"path": str(stdout_path), "bytes": len(stdout), "sha256": digest(stdout)},
            "stderr": {"path": str(stderr_path), "bytes": len(stderr), "sha256": digest(stderr)},
            "expected": "business rejection" if reject else "success",
        }
        self.report["commands"].append(result)
        self.flush()
        require(exception is None, f"{label}: {exception}")
        text = (stdout + b"\n" + stderr).decode("utf-8", errors="replace")
        if reject:
            require(code != 0 and any(token in text for token in reject), f"{label}: expected business rejection {reject!r}; got exit {code}")
            require(not any(token in text for token in ("ModuleNotFoundError", "ImportError", "unrecognized arguments", "usage:")),
                    f"{label}: setup/argument failure is not a business rejection")
        else:
            require(code == 0, f"{label}: exit {code}; see raw stdout/stderr")
        return stdout.decode("utf-8", errors="strict").strip()

    def python(self, label, script, args, cwd, *, reject=None):
        return self.command(label, [sys.executable, "-B", "-X", "utf8", script, *args], cwd, reject=reject)

    def cli(self, label, repo, root, script, args=(), *, reject=None):
        return self.python(label, repo / "scripts" / script, [root, *args], root, reject=reject)

    def work(self, operation, repo, root, **extra):
        number = len(list((self.output / "workers").glob("*.request.json"))) + 1
        stem = f"{number:03d}-{root.name}-{operation}"
        request_path = self.output / "workers" / f"{stem}.request.json"
        response_path = self.output / "workers" / f"{stem}.response.json"
        request = {"operation": operation, "repo": str(repo), "project": str(root), "owner_output": str(self.output),
                   "reference_root": str(self.reference), "shared_root": str(self.candidate),
                   "candidate_sha": self.candidate_sha, "response": str(response_path),
                   "evidence": str(self.output / "workers" / stem), **extra}
        write_json(request_path, request)
        self.python(stem, Path(__file__).resolve(), ["--worker-request", request_path], self.output)
        response = json.loads(response_path.read_text(encoding="utf-8"))
        require(bool(response["imports"]), "missing worker import provenance")
        return response["result"]

    def check(self, name, action, *, available=True):
        require(name not in self.report["checks"], f"duplicate check: {name}")
        row = {"status": "running", "started_at": utc()}
        self.report["checks"][name] = row
        started = time.perf_counter()
        try:
            if not available:
                row.update(status="blocked", reason="required completed project/source check is unavailable")
                return None
            result = action()
            row.update(status="passed", result=result)
            return result
        except Exception as exc:
            path = self.output / "logs" / f"{name}.traceback.txt"
            write_text(path, traceback.format_exc())
            row.update(status="failed", error=f"{type(exc).__name__}: {exc}", traceback=str(path))
            return None
        finally:
            row.update(finished_at=utc(), elapsed_seconds=time.perf_counter() - started)
            self.flush()

    def sources(self, label):
        result = {}
        for name, repo, expected in (("reference", self.reference, REFERENCE), ("candidate", self.candidate, self.candidate_sha)):
            prefix = ["git", "--no-optional-locks", "-C", repo]
            head = self.command(f"{label}-{name}-head", [*prefix, "rev-parse", "HEAD"], self.output)
            tree = self.command(f"{label}-{name}-tree", [*prefix, "rev-parse", "HEAD^{tree}"], self.output)
            status = self.command(f"{label}-{name}-clean", [*prefix, "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching"], self.output)
            require(head == expected and re.fullmatch(r"[0-9a-f]{40}", tree) is not None, f"{name}: wrong checkout identity")
            require(not status, f"{name}: checkout is dirty (including ignored files)")
            result[name] = {"root": str(repo), "head": head, "tree": tree, "status": status,
                            "requirements_sha256": digest((repo / "requirements-dev.txt").read_bytes())}
        require((self.candidate / DRIVER).read_bytes() == Path(__file__).read_bytes(), "executed driver differs from candidate source")
        source_constants, source_provenance = constants(self.candidate)
        require(bool(source_constants), "missing actual numerical source constants")
        result["numerical_source"] = source_provenance
        result["candidate_driver_sha256"] = digest((self.candidate / DRIVER).read_bytes())
        write_json(self.output / "sources" / f"{label}.json", result)
        return result

    def unchanged(self, label, root, action):
        before = inventory(root)
        write_json(self.output / "snapshots" / f"{label}.before.json", before)
        try:
            result = action()
        finally:
            after = inventory(root)
            write_json(self.output / "snapshots" / f"{label}.after.json", after)
            changes = manifest_diff(before, after)
            write_json(self.output / "snapshots" / f"{label}.diff.json", changes)
        require(not changes, f"{label}: project bytes, paths, or mtime changed")
        return result

    def readonly(self, label, repo, root, *, books=True):
        def actions():
            self.python(f"{label}-state", repo / "scripts/validate_project_state.py",
                        [root / STATE, "--project-root", root], root)
            self.cli(f"{label}-approval", repo, root, "validate_model_approval.py", ["--question", "Q1", "--strict"])
            if books:
                for stage in SCRIPTS:
                    self.cli(f"{label}-{stage}", repo, root, "validate_user_execution.py",
                             ["--workbook", BOOKS[stage], "--strict"])
            return {"state": "passed", "approval": "passed", "formal_books": books}
        return self.unchanged(label, root, actions)

    def execute(self, repo, root, stage, current, label, *, deliver=True):
        if deliver:
            assembly = self.work("assemble", repo, root, stage=stage, current=current)
            self.cli(f"{label}-deliver", repo, root, "validate_code_delivery.py",
                     ["--script", SCRIPTS[stage], "--stage", stage, "--write", "--strict"])
        else:
            assembly = {"source": SCRIPTS[stage], "source_sha256": digest((root / SCRIPTS[stage]).read_bytes()),
                        "redelivered": False}
        before = read_state(root)
        state_identity = ((root / STATE).read_bytes(), (root / STATE).stat().st_mtime_ns)
        returned = self.python(f"{label}-execute", root / SCRIPTS[stage],
                               ["--input", f"model={root / 'data.csv'}"] if current else [], root)
        require(((root / STATE).read_bytes(), (root / STATE).stat().st_mtime_ns) == state_identity,
                "numeric execution wrote State before acceptance")
        require(len(returned.splitlines()) == 1, "numeric run must print exactly its result path")
        path = Path(returned).resolve()
        require(path.is_file() and path.is_relative_to(root), "numeric program returned a path outside its project")
        if current:
            relative = path.relative_to(root)
            require(len(relative.parts) == 3 and relative.parts[0] == "_candidates"
                    and re.fullmatch(r"[0-9a-f]{32}", relative.parts[1]) is not None
                    and path.name == Path(BOOKS[stage]).name, "unexpected candidate path")
            receipt = receipt_values(workbook_tables(path))
            require(receipt["run_id"] == path.parent.name, "candidate directory and receipt run_id differ")
            require(read_state(root) == before, "numeric execution mutated State before acceptance")
        else:
            require(path == root / BOOKS[stage], "old run returned the wrong official workbook")
        self.cli(f"{label}-accept", repo, root, "validate_user_execution.py",
                 ["--workbook", path.relative_to(root).as_posix(), "--write", "--strict"])
        state = read_state(root)
        question = state["subproblems"]["Q1"]
        quality = "result_quality_status" if stage == "primary" else "result_analysis_status"
        require(question[f"{stage}_execution_status"] == "accepted" and question[quality] == "passed", "CLI returned without actual acceptance")
        require((root / BOOKS[stage]).read_bytes() == path.read_bytes(), "accepted official bytes differ from actual output")
        return {"candidate": path.relative_to(root).as_posix(), "sha256": digest(path.read_bytes()),
                "assembly": assembly, "state_changes": field_changes(before, state)}

    def complete(self, repo, root, current):
        label = "current" if current else "old"
        self.readonly(f"{label}-before-delivery", repo, root, books=False)
        primary = self.execute(repo, root, "primary", current, f"{label}-primary")
        self.work("analysis_plan", repo, root)
        analysis = self.execute(repo, root, "analysis", current, f"{label}-analysis")
        observed = oracle(root, current)
        write_json(self.output / "snapshots" / f"{label}.oracle.json", observed)
        closure = self.work("close_results", repo, root, observation=observed)
        self.readonly(f"{label}-completed", repo, root)
        identity = self.work("identity", repo, root)
        require(identity["semantics"]["identity"] == binary_identity() and not identity["validated_semantic_revision_present"],
                "complete project changed model identity or fabricated an approval revision field")
        require(not (root / "state/.project_transaction.yaml").exists(), "completed project has an unfinished transaction")
        archive = snapshot(root, self.output / "snapshots" / f"frozen-{label}.zip")
        return {"root": str(root), "primary": primary, "analysis": analysis, "oracle": observed,
                "closure": closure, "identity": identity, "snapshot": archive,
                "state_generation": read_state(root)["project"]["state_generation"]}

    def branch(self, name, completed, *, validated=False):
        root = self.output / "projects" / name
        restore(Path(completed["snapshot"]["path"]), root)
        if validated:
            self.work("validated_copy", self.candidate, root,
                      max_constraint_violation=completed["oracle"]["primary"]["max_constraint_violation"])
        self.readonly(f"{name}-prerequisite", self.candidate, root)
        return root

    def repeat(self, name, completed, stage, *, validated=False):
        root = self.branch(name, completed, validated=validated)
        before = read_state(root)
        expected_status = "validated" if validated else "analyzed"
        require(before["subproblems"]["Q1"]["status"] == expected_status, "wrong repeated-candidate starting status")
        original = completed[stage]["candidate"]
        require(original.startswith("_candidates/") and digest((root / original).read_bytes()) == completed[stage]["sha256"],
                "original candidate bytes are unavailable")

        def actions():
            self.cli(f"{name}-original-candidate", self.candidate, root, "validate_user_execution.py",
                     ["--workbook", original, "--write", "--strict"])
            self.readonly(f"{name}-after", self.candidate, root)
            require(read_state(root) == before, "same accepted candidate downgraded or changed State")
            return {"candidate": original, "status_before": expected_status,
                    "status_after": read_state(root)["subproblems"]["Q1"]["status"],
                    "state_generation": before["project"]["state_generation"],
                    "all_files_directories_and_mtime_unchanged": True}
        return self.unchanged(name, root, actions)

    def new_run(self, name, completed, stage):
        root = self.branch(name, completed, validated=stage == "analysis")
        before = read_state(root)
        question_before = before["subproblems"]["Q1"]
        original = completed[stage]["candidate"]
        old_candidate = (root / original).read_bytes()
        primary_before = (root / BOOKS["primary"]).read_bytes()
        analysis_before = (root / BOOKS["analysis"]).read_bytes()
        source_before = {relative: digest((root / relative).read_bytes())
                         for relative in (*SCRIPTS.values(), f"{DIRECTORY}/stage_run.py", f"{DIRECTORY}/role_inputs.py", "data.csv")}
        execution = self.execute(self.candidate, root, stage, True, name, deliver=False)
        require(execution["candidate"] != original and execution["sha256"] != digest(old_candidate), "new run reused old candidate/run identity")
        require((root / original).read_bytes() == old_candidate, "new run overwrote the original candidate")
        require(source_before == {relative: digest((root / relative).read_bytes()) for relative in source_before},
                "new-run control changed source or input")
        after = read_state(root)
        question = after["subproblems"]["Q1"]
        require(after["project"]["state_generation"] == before["project"]["state_generation"] + 1, "new acceptance did not commit exactly one generation")
        if stage == "primary":
            require(question["status"] == "solved" and question["analysis_execution_status"] == "pending"
                    and question["result_analysis_status"] == "pending" and question["result_summary_status"] == "stale",
                    "a new primary run retained stale downstream qualification")
            require("result_analysis_requirement_reason" not in question and question["artifacts_stale"] is True
                    and "result_analysis_workbook" in question["stale_layers"], "new primary did not invalidate its analysis requirement/evidence")
            require((root / BOOKS["analysis"]).read_bytes() == analysis_before
                    and question["validated_artifact_hashes"]["result_analysis_workbook"]
                    == question_before["validated_artifact_hashes"]["result_analysis_workbook"],
                    "new primary destroyed the old analysis evidence instead of marking it stale")
            observed = oracle(root, True, stages=("primary",))
            self.unchanged(f"{name}-old-analysis", root, lambda: self.cli(
                f"{name}-old-analysis-rejected", self.candidate, root, "validate_user_execution.py",
                ["--workbook", BOOKS["analysis"], "--strict"],
                reject=["primary_workbook_sha256", "主结果", "主工作簿", "深化", "analysis"]))
        else:
            require(question["status"] == "analyzed" and (root / BOOKS["primary"]).read_bytes() == primary_before,
                    "new analysis incorrectly preserved validated progress or changed primary bytes")
            require(question["validated_artifact_hashes"]["solution_workbook"]
                    == question_before["validated_artifact_hashes"]["solution_workbook"], "new analysis changed primary qualification")
            observed = oracle(root, True)
        return {"execution": execution, "state_changes": field_changes(before, after), "oracle": observed,
                "original_candidate_retained": True, "scope": "new-run identity/invalidation control; framework not reclosed"}

    def rejection(self, name, completed, mutation, tokens):
        root = self.branch(name, completed)
        before_mutation = inventory(root)
        mutation(root)
        changed = inventory(root)
        require(changed != before_mutation, "negative control did not change its intended evidence")
        write_json(self.output / "snapshots" / f"{name}.intentional-mutation.json", manifest_diff(before_mutation, changed))
        original = completed["primary"]["candidate"]

        def actions():
            self.cli(f"{name}-original-candidate", self.candidate, root, "validate_user_execution.py",
                     ["--workbook", original, "--write", "--strict"], reject=tokens)
            return {"candidate": original, "business_rejected": True, "third_party_change_preserved": True}
        return self.unchanged(name, root, actions)

    def approval_rejection(self, name, completed, *, model_change=False):
        root = self.branch(name, completed)
        if model_change:
            framework = root / FRAMEWORK
            text = framework.read_text(encoding="utf-8")
            require(text.count("sense: minimize") == 1, "fixed SIB objective not found")
            write_text(framework, text.replace("sense: minimize", "sense: maximize", 1))
            tokens = ["SIB", "semantic_identity", "semantic identity"]
        else:
            state = read_state(root)
            question = state["subproblems"]["Q1"]
            question["human_model_approval_status"] = "pending"
            question.pop("approved_semantic_identity_hash")
            save_state(root, state)
            tokens = ["human_model_approval_status", "approved_semantic_identity_hash"]

        def actions():
            self.cli(name, self.candidate, root, "validate_model_approval.py",
                     ["--question", "Q1", "--strict"], reject=tokens)
            return {"model_change": model_change, "approval_rejected": True, "numerical_execution_attempted": False}
        return self.unchanged(name, root, actions)

    def wrong_oracle(self, name, old, current, *, unit=False):
        observed = {}
        for label, completed, is_current in (("old", old, False), ("current", current, True)):
            root = self.output / "projects" / f"{name}-{label}"
            restore(Path(completed["snapshot"]["path"]), root)
            path = root / BOOKS["primary"]
            book = openpyxl.load_workbook(path)
            try:
                book["核心指标"]["C2" if unit else "B2"] = "m" if unit else -200
                book.save(path)
            finally:
                book.close()
            try:
                oracle(root, is_current, stages=("primary",), bind_state=False)
            except ValueError as exc:
                require("objective value/unit differs from independent oracle" in str(exc), "oracle control failed before its intended numerical/unit comparison")
                observed[label] = {"rejected": True, "reason": str(exc), "workbook_sha256": digest(path.read_bytes())}
            else:
                raise ValueError(f"{label}: oracle accepted the same wrong result")
        return {"mutation": "CNY to m" if unit else "-2 to -200", "results": observed,
                "scope": "independent oracle only; State SHA checks deliberately excluded from this control"}

    def run(self):
        source_start = self.check("source_start", lambda: self.sources("start"))
        old_root, current_root = (self.output / "projects" / name for name in ("old-original", "current-migrated"))

        def old_execution():
            initial = self.work("initialize_old", self.reference, old_root)
            completed = self.complete(self.reference, old_root, False)
            completed["initial"] = initial
            require(completed["identity"]["approval"] == initial["approval"], "old execution changed its synthetic model approval")
            return completed

        old = self.check("old_execution", old_execution, available=source_start is not None)

        def old_fence():
            baseline = inventory(old_root)
            commands = (
                ("sync", "sync_project.py", ["--write", "--strict"]),
                ("delivery", "validate_code_delivery.py", ["--script", SCRIPTS["primary"], "--stage", "primary", "--write", "--strict"]),
                ("receipt", "validate_user_execution.py", ["--workbook", BOOKS["primary"], "--write", "--strict"]),
            )
            for label, script, args in commands:
                self.unchanged(f"old-root-{label}", old_root,
                               lambda label=label, script=script, args=args: self.cli(
                                   f"old-root-{label}", self.candidate, old_root, script, args,
                                   reject=["项目未登记当前格式", "原固定提交", "evidence_format"]))
            require(inventory(old_root) == baseline, "current entrypoints changed the frozen old root")
            return {"entrypoints": [item[1] for item in commands], "zero_writes_including_mtime": True}

        self.check("old_root_fence", old_fence, available=old is not None)

        def migration():
            restore(Path(old["snapshot"]["path"]), current_root)
            result = self.work("migrate", self.candidate, current_root)
            identity = self.work("identity", self.candidate, current_root)
            require(identity == old["identity"], "explicit migration replaced the approved model/text identity")
            state = read_state(current_root)
            require(state["project"]["state_generation"] == old["state_generation"],
                    "migration fabricated a new transaction generation")
            self.readonly("migration-before-delivery", self.candidate, current_root, books=False)
            result["identity"] = identity
            result["snapshot"] = snapshot(current_root, self.output / "snapshots" / "migrated-before-delivery.zip")
            return result

        migrated = self.check("migration", migration, available=old is not None)
        current = self.check("current_execution", lambda: self.complete(self.candidate, current_root, True), available=migrated is not None)
        if current:
            self.check("preserved_model_approval", lambda: self.compare_identity(old, current))
        else:
            self.check("preserved_model_approval", lambda: None, available=False)
        for name, stage, validated in (("repeat_primary", "primary", False), ("repeat_analysis", "analysis", False),
                                       ("repeat_analysis_validated", "analysis", True)):
            self.check(name, lambda name=name, stage=stage, validated=validated:
                       self.repeat(name, current, stage, validated=validated), available=current is not None)
        for stage in SCRIPTS:
            self.check(f"new_{stage}", lambda stage=stage: self.new_run(f"new_{stage}", current, stage), available=current is not None)

        def mutate_source(root):
            path = root / SCRIPTS["primary"]
            path.write_bytes(path.read_bytes() + b"\n# intentional source drift for rejection\n")

        def mutate_input(root):
            path = root / "data.csv"
            require(path.read_bytes() == INPUT, "wrong negative input baseline")
            path.write_bytes(b"x,y\n0,5\n1,-3\n")

        def mutate_official(root):
            path = root / BOOKS["primary"]
            path.write_bytes(path.read_bytes() + b"\nintentional official-byte drift\n")

        for name, mutation, tokens in (
                ("reject_source", mutate_source, ["已交付源码当前SHA-256与登记身份不一致"]),
                ("reject_input", mutate_input, ["输入内容与交付登记不一致"]),
                ("reject_official", mutate_official, ["read-set content changed"])):
            self.check(name, lambda name=name, mutation=mutation, tokens=tokens: self.rejection(name, current, mutation, tokens),
                       available=current is not None)
        for model_change in (False, True):
            name = "reject_model_change" if model_change else "reject_unapproved"
            self.check(name, lambda name=name, model_change=model_change: self.approval_rejection(name, current, model_change=model_change),
                       available=current is not None)
        for unit in (False, True):
            name = "oracle_wrong_unit" if unit else "oracle_wrong_value"
            self.check(name, lambda name=name, unit=unit: self.wrong_oracle(name, old, current, unit=unit),
                       available=old is not None and current is not None)

        def rollback():
            root = self.output / "projects" / "rollback-old"
            restore(Path(old["snapshot"]["path"]), root)
            require(json.loads((root / PIN).read_text(encoding="utf-8"))["source_commit"] == REFERENCE, "rollback lost the old pin")
            self.readonly("rollback-old", self.reference, root)
            observed = oracle(root, False)
            require(self.work("identity", self.reference, root) == old["identity"], "rollback changed original approval/semantics")
            return {"root": str(root), "source_commit": REFERENCE, "oracle": observed,
                    "snapshot": snapshot(root, self.output / "snapshots" / "rollback-old.zip"),
                    "reran_numerical_code": False}

        self.check("rollback", rollback, available=old is not None)
        source_end = self.check("source_end", lambda: self.sources("end"))
        if source_start is not None and source_end is not None:
            self.check("source_identity_unchanged", lambda: self.same_sources(source_start, source_end))
        else:
            self.check("source_identity_unchanged", lambda: None, available=False)

    def compare_identity(self, old, current):
        require(old["identity"] == current["identity"], "current execution changed the old effective model approval")
        require(old["oracle"]["primary"]["objective"] == current["oracle"]["primary"]["objective"] == "-2",
                "old/current primary objective differs")
        require(old["oracle"]["analysis"]["objectives_by_scale"] == current["oracle"]["analysis"]["objectives_by_scale"],
                "old/current sensitivity values differ")
        return {"approval_and_sib_preserved": True, "both_independently_verified": True,
                "receipt_versions": [old["oracle"]["primary"]["receipt"]["run_receipt_version"],
                                     current["oracle"]["primary"]["receipt"]["run_receipt_version"]]}

    @staticmethod
    def same_sources(before, after):
        require(before == after, "a source checkout or its tracked bytes changed during rehearsal")
        return {"head_tree_and_clean_unchanged": True}

    def finish(self):
        for root in sorted((self.output / "projects").iterdir()):
            if root.is_dir():
                try:
                    self.report["final_snapshots"][root.name] = snapshot(root, self.output / "snapshots" / f"final-{root.name}.zip")
                except Exception as exc:
                    self.report["final_snapshots"][root.name] = {"error": f"{type(exc).__name__}: {exc}"}
        checks = self.report["checks"]
        required = {
            "source_start", "old_execution", "old_root_fence", "migration", "current_execution", "preserved_model_approval",
            "repeat_primary", "repeat_analysis", "repeat_analysis_validated", "new_primary", "new_analysis",
            "reject_source", "reject_input", "reject_official", "reject_unapproved", "reject_model_change",
            "oracle_wrong_value", "oracle_wrong_unit", "rollback", "source_end", "source_identity_unchanged",
        }
        missing = sorted(required - set(checks))
        self.report["missing_checks"] = missing
        passed = not missing and "driver_error" not in self.report and all(row["status"] == "passed" for row in checks.values())
        passed = passed and bool(self.report["final_snapshots"]) and all("error" not in row for row in self.report["final_snapshots"].values())
        self.report.update(status="passed" if passed else "failed", finished_at=utc())
        self.flush()
        return 0 if passed else 1


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker-request":
        return worker(Path(sys.argv[2]).resolve())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", required=True, type=Path)
    parser.add_argument("--candidate-root", required=True, type=Path)
    parser.add_argument("--candidate-sha", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    reference, candidate, output = (path.resolve() for path in (args.reference_root, args.candidate_root, args.output))
    require(re.fullmatch(r"[0-9a-f]{40}", args.candidate_sha) is not None, "candidate SHA must be a full lowercase commit identity")
    require(reference.is_dir() and candidate.is_dir() and reference != candidate, "two independent source roots are required")
    for left, right in ((reference, candidate), (reference, output), (candidate, output)):
        require(not left.is_relative_to(right) and not right.is_relative_to(left), "source and output trees must be disjoint")
    require(not output.exists() or output.is_dir() and not any(output.iterdir()), "output must be empty")
    rehearsal = Rehearsal(reference, candidate, args.candidate_sha, output)
    try:
        rehearsal.run()
    except Exception as exc:
        path = output / "logs" / "driver.traceback.txt"
        write_text(path, traceback.format_exc())
        rehearsal.report["driver_error"] = {"error": f"{type(exc).__name__}: {exc}", "traceback": str(path)}
    finally:
        if "source_end" not in rehearsal.report["checks"]:
            end = rehearsal.check("source_end", lambda: rehearsal.sources("end"))
            start = rehearsal.report["checks"].get("source_start", {}).get("result")
            rehearsal.check("source_identity_unchanged", lambda: rehearsal.same_sources(start, end),
                            available=start is not None and end is not None)
        code = rehearsal.finish()
    print(json.dumps({"status": rehearsal.report["status"], "report": str(output / "v12-release-rehearsal.json")},
                     ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
