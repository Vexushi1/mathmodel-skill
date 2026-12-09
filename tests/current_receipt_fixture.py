"""Shared current-stage fixtures: copy source, deliver, run and promote its candidate."""
from __future__ import annotations

import ast
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import validate_code_delivery as delivery
import validate_user_execution as receipt


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def load_state(root: Path) -> dict:
    return yaml.safe_load((root / "state/project_state.yaml").read_bytes())


def save_state(root: Path, state: dict) -> None:
    path = root / "state/project_state.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n")


def replace_config(source: str, config: dict, backend: str = "python") -> str:
    if backend == "matlab":
        matches = list(re.finditer(r"(?m)^\s*RUN_CONFIG\s*=\s*jsondecode\('((?:''|[^'])*)'\);", source))
        if len(matches) != 1:
            raise ValueError("Expected one MATLAB RUN_CONFIG declaration")
        match = matches[0]
        literal = json.dumps(config, ensure_ascii=False, separators=(",", ":")).replace("'", "''")
        return source[:match.start(1)] + literal + source[match.end(1):]
    if backend != "python":
        raise ValueError(f"Unknown solver backend: {backend}")
    declarations = [node.value for node in ast.parse(source).body
                    if isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "RUN_CONFIG"]
    if len(declarations) != 1:
        raise ValueError("Expected one Python RUN_CONFIG declaration")
    value = declarations[0]
    lines = source.encode("utf-8").splitlines(keepends=True)
    start = sum(map(len, lines[:value.lineno - 1])) + value.col_offset
    end = sum(map(len, lines[:value.end_lineno - 1])) + value.end_col_offset
    raw = source.encode("utf-8")
    return (raw[:start] + repr(config).encode("utf-8") + raw[end:]).decode("utf-8")


def instantiate_stage(root: Path, template: Path, relative_code: str, *, updates=None,
                      helper_sources=None) -> tuple[Path, dict, list[dict]]:
    root = root.resolve()
    template = Path(template)
    code = root / relative_code
    code.parent.mkdir(parents=True, exist_ok=True)
    backend = "matlab" if code.suffix == ".m" else "python"
    if helper_sources is None:
        helpers = (["current/hsk_stage_run.m", "matlab/hsk_read_roles.m"] if backend == "matlab"
                   else ["current/stage_run.py", "hsk_pipeline/role_inputs.py"])
        helper_sources = [ROOT / "templates/code" / path for path in helpers]
    dependencies = []
    for original in helper_sources:
        original = Path(original)
        copied = code.parent / original.name
        shutil.copyfile(original, copied)
        dependencies.append({"path": copied.relative_to(root).as_posix(), "sha256": file_hash(copied)})
    config = deepcopy(delivery.STAGE_CODE.parse_stage_config(template)[1])
    config.update(deepcopy(updates or {}))
    config["code_dependencies"] = dependencies
    source = replace_config(template.read_text(encoding="utf-8"), config, backend)
    code.write_text(source, encoding="utf-8", newline="\n")
    return code, config, dependencies


def deliver_stage(root: Path, code: Path, *, matlab_command=None, require_native=False,
                  native_report=None) -> dict:
    root, code = Path(root).resolve(), Path(code).resolve()
    config = delivery.STAGE_CODE.parse_stage_config(code)[1]
    issues, parsed = delivery.validate_script(root, code, config["stage"], matlab_command=matlab_command,
                                              require_native=require_native, native_report=native_report)
    if issues:
        raise ValueError(issues)
    delivery.update_state(root, parsed, code)
    return parsed


def run_python_stage(root: Path, code: Path, bindings: dict) -> Path:
    root, code = root.resolve(), code.resolve()
    config = delivery.STAGE_CODE.parse_stage_config(code)[1]
    output = Path(config["expected_workbook"]).name
    candidates = root / "_candidates"
    previous = set(candidates.glob(f"*/{output}"))
    command = [sys.executable, str(code)]
    for role, value in bindings.items():
        path = Path(value)
        command += ["--input", f"{role}={path if path.is_absolute() else root / path}"]
    subprocess.run(command, cwd=root, capture_output=True, text=True, check=True)
    created = set(candidates.glob(f"*/{output}")) - previous
    if len(created) != 1:
        raise ValueError(f"Expected one new {output} candidate, found {len(created)}")
    return created.pop()


def promote_stage(root: Path, candidate: Path, *, write=True) -> tuple[list[str], Path, dict]:
    root, candidate = root.resolve(), candidate.resolve()
    official = receipt._candidate_destination(root, candidate)
    issues = receipt.promote_candidate(root, candidate, write=write)
    return issues, official, load_state(root)


def check_ordinary_experiments(book, expected, kept):
    def records(sheet):
        rows = book[sheet].iter_rows(values_only=True)
        headers = next(rows)
        return [dict(zip(headers, row)) for row in rows]

    design = {row["检验ID"]: row for row in records("分析设计")}
    summary = {row["检验ID"]: row for row in records("结论稳定性汇总")}
    detail = records("参数敏感性")
    assert set(design) == set(summary) == set(expected) == {row["检验ID"] for row in detail}
    observed = {}
    for identifier, values in expected.items():
        rows = [row for row in detail if row["检验ID"] == identifier]
        observed[identifier] = [row["结果指标"] for row in rows]
        assert observed[identifier] == values
        assert all(row["观测状态"] == "completed" for row in rows)
        claim = summary[identifier]
        assert claim["是否保持"] == kept[identifier]
        assert claim["主张处置"] == ("support" if kept[identifier] else "reject")
        assert claim["证据工作表"] == "参数敏感性"
    return observed
