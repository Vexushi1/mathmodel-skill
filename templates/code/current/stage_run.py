"""Capture a user-run stage and publish its workbook to a fresh candidate directory."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import posixpath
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


def state_lines(text, *, complete=False):
    """Read logical lines while keeping scalar contents outside mapping scope."""
    quote, flow, block, pending = "", [], None, None
    for raw in text.replace("\r\n", "\n").split("\n"):
        indent = state_indent(raw)
        if block is not None:
            if not raw.strip() or indent > block[0]:
                block[4].append(raw)
                continue
            if complete:
                yield block[1], block[2] + json.dumps(state_block_text(block), ensure_ascii=False)
            block = None
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        continued = bool(quote or flow)
        visible, quote, flow = scan_state_line(raw, quote, flow)
        if complete:
            pending = (pending[0], pending[1] + " " + visible) if continued else (indent, visible)
            if quote or flow:
                continue
            indent, visible = pending
        if continued:
            if not complete:
                continue
        marker = re.search(r"(?:^|[:\-])\s*([|>][0-9+\-]*)$", visible) if not quote and not flow else None
        if marker:
            block = [indent + (2 if visible.startswith("- ") else 0), indent,
                     visible[:marker.start(1)], marker[1], []]
            if complete:
                continue
        yield indent, visible
    if quote or flow:
        raise ValueError("Unclosed project State value")
    if complete and block is not None:
        yield block[1], block[2] + json.dumps(state_block_text(block), ensure_ascii=False)


def state_indent(raw):
    if "\r" in raw or "\x00" in raw or "\t" in raw[:len(raw) - len(raw.lstrip())]:
        raise ValueError("Unsupported project State text")
    return len(raw) - len(raw.lstrip(" "))


def state_block_text(block):
    rows = block[4]
    padding = min((len(row) - len(row.lstrip(" ")) for row in rows if row.strip()), default=0)
    values = [row[padding:] for row in rows]
    text = (" " if block[3].startswith(">") else "\n").join(values)
    return text.rstrip("\n") if "-" in block[3] else text.rstrip("\n") + ("\n" if values else "")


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
    require_current_state(text, root)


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


def state_parts(text, delimiter):
    """Split one flow value at unquoted, unnested delimiters."""
    parts, start, quote, depth, index, previous = [], 0, "", [], 0, ""
    while index < len(text):
        char = text[index]
        if quote:
            if quote == '"' and char == "\\":
                index += 2
                continue
            if char == quote:
                if quote == "'" and index + 1 < len(text) and text[index + 1] == "'":
                    index += 2
                    continue
                quote = ""
        elif char in "\"'" and (not previous or previous in ":,[{-?"):
            quote = char
        elif char in "[{":
            depth.append(char)
        elif char in "]}":
            if not depth or (depth.pop(), char) not in (("[", "]"), ("{", "}")):
                raise ValueError("Unsupported State flow value")
        elif not depth and char == delimiter and state_separator(text, index, delimiter, previous):
            parts.append(text[start:index].strip())
            start = index + 1
        if not char.isspace():
            previous = char
        index += 1
    if quote or depth:
        raise ValueError("Unclosed State value")
    return [*parts, text[start:].strip()]


def state_separator(text, index, delimiter, previous):
    return (delimiter != ":" or index + 1 == len(text) or text[index + 1].isspace()
            or text[index + 1] in "[{" or previous in "\"'")


def state_scalar(node):
    if not isinstance(node, str):
        raise ValueError("Expected a State scalar")
    value = node.strip()
    if value.startswith("'") and value.endswith("'"):
        body = value[1:-1]
        if "'" in body.replace("''", ""):
            raise ValueError("Unsupported quoted State scalar")
        return body.replace("''", "'")
    if value.startswith('"'):
        try:
            return json.loads(value)
        except (ValueError, TypeError) as exc:
            raise ValueError("Unsupported quoted State scalar") from exc
    if value.startswith(("&", "*", "!", "? ", "[", "{", "|", ">", "@", "`", "%")):
        raise ValueError("Use plain, quoted or block State scalars without aliases or tags")
    if state_scalar_null(value):
        return None
    if value in {form for word in ("true", "false", "yes", "no", "on", "off")
                 for form in (word, word.title(), word.upper())}:
        return False
    number = (r"[-+]?(?:0b[01_]+|0[0-7_]+|0|[1-9][0-9_]*|0x[0-9a-fA-F_]+|[1-9][0-9_]*(?::[0-5]?[0-9])+)"
              r"|[-+]?[0-9][0-9_]*\.[0-9_]*(?:[eE][-+][0-9]+)?|\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?"
              r"|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)")
    timestamp = (r"[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}"
                 r"(?:[Tt]|[ \t]+)[0-9]{1,2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]*)?"
                 r"(?:[ \t]*(?:Z|[-+][0-9]{1,2}(?::[0-9]{2})?))?")
    if re.fullmatch(number, value) or re.fullmatch(timestamp, value):
        return 0  # Only the scalar type matters to the consumed State fields.
    return value


def state_children(lines, index, indent):
    end = index + 1
    while end < len(lines) and (lines[end][0] > indent or
                              lines[end][0] == indent and lines[end][1].startswith("- ")):
        end += 1
    return lines[index + 1:end], end


def state_mapping(node):
    if isinstance(node, str):
        if not node.startswith("{") or not node.endswith("}"):
            raise ValueError("Expected a State mapping without aliases or tags")
        rows = [(0, part) for part in state_flow_items(node[1:-1])]
    else:
        rows = node
    pairs, index = {}, 0
    indent = rows[0][0] if rows else 0
    while index < len(rows):
        level, line = rows[index]
        if level != indent or line.startswith(("- ", "? ")):
            raise ValueError("Unsupported State mapping indentation or complex key")
        parts = state_parts(line, ":")
        if len(parts) != 2:
            raise ValueError("Expected a State mapping pair")
        key = state_scalar(parts[0])
        if not isinstance(key, str) or key == "<<" or key in pairs:
            raise ValueError("State mapping needs unique string keys without merge")
        value = parts[1]
        children, index = state_children(rows, index, indent)
        pairs[key] = value if value else children if children else ""
        if value and children:
            pairs[key] = value + " " + " ".join(row[1] for row in children)
    return pairs


def state_sequence(node):
    if isinstance(node, str):
        if not node.startswith("[") or not node.endswith("]"):
            raise ValueError("Expected a State sequence without aliases or tags")
        return state_flow_items(node[1:-1])
    values, index = [], 0
    indent = node[0][0] if node else 0
    while index < len(node):
        level, line = node[index]
        if level != indent or not re.match(r"^-(?:\s|$)", line):
            raise ValueError("Unsupported State sequence indentation")
        value = line[1:].strip()
        end = index + 1
        while end < len(node) and node[end][0] > indent:
            end += 1
        children = node[index + 1:end]
        if len(state_parts(value, ":")) > 1 and not value.startswith(("{", "[", "'", '"')):
            values.append([(indent + 2, value), *children])
        else:
            values.append(value if value else children)
        index = end
    return values


def state_flow_items(text):
    if not text.strip():
        return []
    parts = state_parts(text, ",")
    if parts[-1] == "":
        parts.pop()
    if any(not part for part in parts):
        raise ValueError("Empty State flow item")
    return parts


def reject_state_fields(values, retired):
    if set(values).intersection(retired):
        raise ValueError("Use current State fields: " + ", ".join(sorted(set(values).intersection(retired))))


def state_dependencies(entry):
    if "depends_on" not in entry:
        return
    for node in state_sequence(entry["depends_on"]):
        edge = state_mapping(node)
        if set(edge) - {"question", "kind", "note"} or not {"question", "kind"} <= set(edge):
            raise ValueError("State dependency needs question and kind")
        question, kind = state_scalar(edge["question"]), state_scalar(edge["kind"])
        if not isinstance(question, str) or not re.fullmatch(r"Q[1-9][0-9]*", question):
            raise ValueError("State dependency question must be Qn")
        if kind not in {"data", "parameter", "model", "result"}:
            raise ValueError("State dependency kind is invalid")
        if "note" in edge and not isinstance(state_scalar(edge["note"]), str):
            raise ValueError("State dependency note must be a string")


def state_artifact_path(value, root):
    if not isinstance(value, str) or not value:
        return
    raw = value.replace("\\", "/")
    for spelling in (raw, posixpath.normpath(raw)):
        prefix = root.as_posix() + "/"
        relative = spelling[len(prefix):] if spelling.startswith(prefix) else spelling
        parts = [part for part in relative.split("/") if part not in {"", "."}]
        if (parts and parts[0] == "结果数据表" or
                len(parts) == 1 and re.fullmatch(r"问题[一二三四五六七八九十]+(?:求解|结果深化分析)\.py", parts[0]) or
                parts and re.fullmatch(r"问题[一二三四五六七八九十]+敏感性与鲁棒性结果\.xlsx", parts[-1])):
            raise ValueError("Use current State artifact paths")


def state_question(node, root):
    entry = state_mapping(node)
    reject_state_fields(entry, {"problem_types", "model_hash", "validated_model_hash", "semantic_hash",
        "validated_semantic_hash", "approved_semantic_hash", "validation_status", "robustness_workbook"})
    if "classification" in entry:
        reject_state_fields(state_mapping(entry["classification"]), {"capabilities", "legacy_task_packs"})
    declared = set()
    for field in ("artifact_hashes", "validated_artifact_hashes"):
        value = entry.get(field, "")
        hashes = {} if isinstance(value, str) and state_scalar_null(value) else state_mapping(value)
        reject_state_fields(hashes, {"model", "robustness_workbook"})
        if any(state_scalar(value) is not None and not isinstance(state_scalar(value), str) for value in hashes.values()):
            raise ValueError("State hashes must be string or null")
        declared.update(backend for key, backend in (("plot_script", "python"), ("matlab_script", "matlab")) if key in hashes)
    stale = entry.get("stale_layers", "")
    if not isinstance(stale, str) or not state_scalar_null(stale):
        names = [state_scalar(value) for value in state_sequence(stale)]
        if any(not isinstance(name, str) or name in {"model", "robustness_workbook"} for name in names):
            raise ValueError("Use current string State stale layers")
    for key in ("code", "result_analysis_code", "solution_workbook", "result_analysis_workbook",
                "matlab_script", "plot_script", "result_analysis_report"):
        value = entry.get(key, "")
        if isinstance(value, str) and not value.startswith(("{", "[")):
            state_artifact_path(state_scalar(value), root)
    for key, backend, suffix in (("plot_script", "python", ".py"), ("matlab_script", "matlab", ".m")):
        if key in entry:
            value = state_scalar(entry[key])
            if not isinstance(value, str) or not value.endswith(suffix):
                raise ValueError("State Figure source has the wrong file type")
            declared.add(backend)
    state_dependencies(entry)
    return declared


def state_scalar_null(value):
    return value.strip() in {"", "null", "Null", "NULL", "~"}


def require_current_state(text, root):
    state = state_mapping(list(state_lines(text, complete=True)))
    project = state_mapping(state["project"])
    reject_state_fields(project, {"problem_types"})
    if state_scalar(project.get("evidence_format", "")) != "2.0.0":
        raise ValueError("Use project.evidence_format: 2.0.0")
    selected = None
    if "plotting" in state:
        plotting = state_mapping(state["plotting"])
        selected = state_scalar(plotting.get("backend", ""))
        reason = state_scalar(plotting.get("selection_reason", ""))
        if selected not in {"python", "matlab"} or not isinstance(reason, str) or not reason.strip():
            raise ValueError("Choose the project plotting backend and record its reason")
    declared = set()
    for question, node in state_mapping(state.get("subproblems", "{}")).items():
        if not re.fullmatch(r"Q[1-9][0-9]*", question):
            raise ValueError("State question keys must be Qn")
        declared.update(state_question(node, root))
    if declared - {selected}:
        raise ValueError("State Figure sources require one matching project plotting selection")
    if "paper_framework" in state:
        framework = state_mapping(state["paper_framework"])
        reject_state_fields(framework, {"proposition_limit", "proposition_budget_status", "proposition_budget_reason"})
        if "version" in framework and state_scalar(framework["version"]) != "v0.8-project-memory":
            raise ValueError("Use paper_framework.version: v0.8-project-memory")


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
        require_candidate_context(self.root)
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
