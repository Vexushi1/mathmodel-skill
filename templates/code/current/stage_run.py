"""Capture a user-run stage and publish its workbook to a fresh candidate directory."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import re
import time
from uuid import uuid4

import openpyxl
from role_inputs import capture_roles, role_bindings_cli


def current_config(config):
    retired = {"ordinary_experiment_protocol_version", "analysis_comparison_protocol_version",
               "primary_quality_protocol_version", "data_paths", "auxiliary_data_paths", "data_identity_mode",
               "data_sha256", "auxiliary_data_sha256"}
    if config["run_receipt_protocol_version"] != "2.0.0" or config["solver_backend"] != "python" or retired.intersection(config):
        raise ValueError("Use the current Python stage configuration")
    for name, stage in (("primary_quality_spec_sha256", "primary"), ("analysis_comparison_plan_sha256", "analysis")):
        if name in config and (config["stage"] != stage or not re.fullmatch(r"[0-9a-fA-F]{64}", str(config[name]))):
            raise ValueError("Use a valid digest for the declared stage")


def stage_root(code, config):
    stage, problem = config["stage"], config["problem_name"]
    if stage == "preprocessing" and problem == "数据预处理":
        directory, workbook = "数据预处理", "数据预处理结果.xlsx"
    elif stage in {"primary", "analysis"} and re.fullmatch(r"问题[一二三四五六七八九十百]+", problem):
        directory = problem + "求解"
        workbook = problem + ("求解结果.xlsx" if stage == "primary" else "结果深化分析.xlsx")
    else:
        raise ValueError("Use a declared numerical stage and problem name")
    if config["expected_workbook"] != directory + "/" + workbook or code.parent.name != directory:
        raise ValueError("Place the entrypoint in the standard stage directory")
    if any(os.path.lexists(code.parent / name) for name in ("state", "模型论文框架.md")):
        raise ValueError("The entrypoint is in a project root; place it in its stage directory")
    return code.parent.parent


def scan_state_line(raw, quote, flow):
    i, end, previous = 0, len(raw), ""
    while i < len(raw):
        char = raw[i]
        if quote:
            if quote == '"' and char == "\\":
                i += 2
                continue
            if char == quote:
                if quote == "'" and i + 1 < len(raw) and raw[i + 1] == "'":
                    i += 2
                    continue
                quote = ""
        elif char == "#" and (i == 0 or raw[i - 1].isspace()):
            end = i
            break
        elif char in "\"'" and (not previous or previous in ":,[{-?"):
            quote = char
        elif char in "[{" and (flow or not previous or previous in ":,[{-?"):
            flow.append(char)
        elif char in "]}" and flow:
            if (flow.pop(), char) not in (("[", "]"), ("{", "}")):
                raise ValueError("Unsupported project State flow value")
        if not char.isspace():
            previous = char
        i += 1
    return raw[:end].strip(), quote, flow


def state_lines(text):
    """Expose mapping lines outside quoted, flow and block scalar values."""
    quote, flow, block = "", [], None
    for raw in text.replace("\r\n", "\n").split("\n"):
        if "\r" in raw or "\x00" in raw or "\t" in raw[:len(raw) - len(raw.lstrip())]:
            raise ValueError("Unsupported project State text")
        indent = len(raw) - len(raw.lstrip(" "))
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if block is not None:
            if indent > block:
                continue
            block = None
        continued = bool(quote or flow)
        visible, quote, flow = scan_state_line(raw, quote, flow)
        if continued:
            continue
        if not quote and not flow and re.search(r"(?:^|[:\-])\s*[|>][0-9+\-]*$", visible):
            block = indent
        yield indent, visible
    if quote or flow:
        raise ValueError("Unclosed project State value")


def require_candidate_context(root):
    state = root / "state/project_state.yaml"
    if os.path.lexists(root / "state/.project_transaction.yaml"):
        raise ValueError("Recover the pending project transaction before running a numerical stage")
    if not os.path.lexists(state):
        markers = ("state", "模型论文框架.md", "sync_report.yaml", "final_latex", "draft_docx")
        if any(os.path.lexists(root / name) for name in markers):
            raise ValueError("Incomplete project State; use the project's fixed version to recover it")
        return
    if state.is_symlink() or not state.is_file() or state.resolve() != state:
        raise ValueError("Project State must be an ordinary file")
    try:
        text = state.read_bytes().decode("utf-8-sig", errors="strict")
    except (OSError, UnicodeError) as exc:
        raise ValueError("Cannot read project State as UTF-8") from exc
    require_state_marker(text)


def require_state_marker(text):
    projects, markers = 0, 0
    for indent, key, value in direct_state_fields(text):
        if indent == 0 and key == "project":
            projects += 1
            if value:
                raise ValueError("Project State needs a plain project mapping")
        elif indent == 2 and key == "evidence_format":
            markers += 1
            if value not in ("2.0.0", "'2.0.0'", '"2.0.0"'):
                raise ValueError("Use project.evidence_format: '2.0.0'; replay older projects at their fixed version")
    if projects != 1 or markers != 1:
        raise ValueError("Project State needs one project.evidence_format: '2.0.0'")


def direct_state_fields(text):
    in_project, seen_child, list_indent = False, False, None
    for indent, line in state_lines(text):
        if not line:
            continue
        if in_project and indent > 2 and not seen_child:
            raise ValueError("Unsupported project State indentation")
        if indent == 0 or (in_project and indent == 2):
            if re.match(r"^-(?:\s|$)", line):
                if list_indent != indent:
                    raise ValueError("Unsupported project State sequence")
                continue
            match = re.fullmatch(r"([A-Za-z_][A-Za-z_0-9]*):(?:\s+(.*))?", line)
            if not match:
                raise ValueError("Unsupported project State mapping")
            key, value = match[1], match[2] or ""
            if indent == 0:
                in_project = key == "project"
                seen_child = False
            if indent == 2:
                seen_child = True
            list_indent = indent if not value and key not in {"project", "evidence_format"} else None
            yield indent, key, value
        elif in_project and indent < 2:
            raise ValueError("Unsupported project State indentation")


def bounded(root, relative):
    path = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts or path != path.resolve():
        raise ValueError(f"Use a project-relative path: {relative}")
    return path


def source_identity(root, code, config):
    entry = code.relative_to(root).as_posix()
    files = {entry: sha256(code.read_bytes()).hexdigest()}
    for dep in config["code_dependencies"]:
        path = dep["path"]
        digest = sha256(bounded(root, path).read_bytes()).hexdigest()
        if path in files or digest != dep["sha256"]:
            raise ValueError(f"Source dependency changed: {path}")
        files[path] = digest
    bundle = sha256()
    for path in sorted(files):
        bundle.update(path.encode("utf-8") + b"\0" + bytes.fromhex(files[path]))
    return {"code_sha256": files[entry], "code_bundle_sha256": bundle.hexdigest()}


class StageRun:
    def __init__(self, code, config, bindings=None):
        self.code = Path(code).resolve()
        self.config = config
        current_config(config)
        self.root = stage_root(self.code, config)
        require_candidate_context(self.root)
        self.run_id = uuid4().hex
        self.start = time.perf_counter()
        self.source = source_identity(self.root, self.code, config)
        self.inputs = capture_roles(config["input_roles"], bindings or role_bindings_cli(config["input_roles"]))
        self.primary = None
        if config["stage"] == "analysis":
            self.primary = bounded(self.root, config["primary_workbook"]).read_bytes()
            if sha256(self.primary).hexdigest() != config["primary_workbook_sha256"]:
                raise ValueError("Accepted primary workbook changed")

    def receipt(self, *, count, reason, solver_version):
        config = self.config
        fields = ("stage", "problem_name", "solver_backend", "solver", "random_seed", "tolerance",
                  "iteration_or_time_limit", "primary_workbook_sha256", "execution_scale_plan_sha256",
                  "primary_quality_spec_sha256", "analysis_comparison_plan_sha256")
        facts = {field: config[field] for field in fields if field in config}
        facts.update(self.source, run_id=self.run_id, run_receipt_version="2.0.0", execution_owner="user",
                     execution_profile="full_fidelity", solver_version=solver_version, actual_stop_reason=reason,
                     repetitions_or_scenarios=count, grid_or_time_range="all declared inputs", fallback_used=False,
                     elapsed_seconds=time.perf_counter()-self.start, platform=platform.platform(),
                     input_members=json.dumps(self.inputs.input_members, ensure_ascii=False), data_sha256=self.inputs.data_sha256)
        if "execution_scale_plan" in config:
            facts["actual_scale_count"] = count
        if self.inputs.auxiliary_data_sha256:
            facts["auxiliary_data_sha256"] = self.inputs.auxiliary_data_sha256
        for flag in ("reduced_data", "coarser_grid", "shorter_horizon", "fewer_repetitions", "relaxed_tolerance", "silent_solver_fallback"):
            facts["allow_" + flag] = False
        return [["项目", "值"], *facts.items()]

    def write(self, tables, serializer=None):
        require_candidate_context(self.root)
        if serializer is None:
            book = openpyxl.Workbook()
            book.remove(book.active)
            try:
                for name, rows in tables.items():
                    sheet = book.create_sheet(name)
                    for row in rows:
                        sheet.append(list(row))
                out = BytesIO()
                book.save(out)
                raw = out.getvalue()
            finally:
                book.close()
        else:
            raw = serializer(tables)
            if not isinstance(raw, bytes) or not raw:
                raise ValueError("The workbook serializer must return XLSX bytes")
        self.inputs.verify_current()
        if self.source != source_identity(self.root, self.code, self.config):
            raise ValueError("Source bundle changed during execution")
        if self.primary is not None and bounded(self.root, self.config["primary_workbook"]).read_bytes() != self.primary:
            raise ValueError("Accepted primary workbook changed during execution")
        folder = bounded(self.root, "_candidates") / self.run_id
        folder.mkdir(parents=True, exist_ok=False)
        output = folder / Path(self.config["expected_workbook"]).name
        temporary = folder / "result.tmp"
        try:
            temporary.write_bytes(raw)
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
        return output
