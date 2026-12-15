"""Observe the actual files used by a stage and its accepted result."""
from __future__ import annotations

from pathlib import Path, PurePosixPath, PureWindowsPath
import csv
import sys
import importlib.util
from typing import Any, Mapping

from artifact_fingerprint import sha256_file
from execution_protocol import current_format_issues


class InputUnavailableError(ValueError):
    """A declared file is absent; this does not establish a bad numerical run."""

    def __init__(self, message: str, *, paths: list[Path], missing: list[str]) -> None:
        super().__init__(message)
        self.paths = paths
        self.missing = missing
        self.observation: dict[str, Any] = {}


def input_files(root: Path, declared: Any) -> list[Path]:
    """Resolve actual files without accepting escapes or filesystem aliases."""
    if not isinstance(declared, (list, tuple)) or not declared:
        raise ValueError("输入必须声明非空实际输入文件列表")
    root = root.resolve()
    files: list[Path] = []
    missing: list[str] = []
    seen: set[str] = set()
    for relative in declared:
        if (not isinstance(relative, str) or not relative.strip() or "\\" in relative
                or PurePosixPath(relative).is_absolute() or PureWindowsPath(relative).drive
                or any(part in {"", ".", ".."} for part in relative.split("/"))
                or "\0" in relative or ":" in relative):
            raise ValueError(f"输入必须使用非空项目相对POSIX文件路径: {relative!r}")
        if relative.casefold() in seen:
            raise ValueError(f"输入含重复或大小写别名: {relative}")
        seen.add(relative.casefold())
        path = root
        for part in PurePosixPath(relative).parts:
            if path.is_dir():
                matches = [item.name for item in path.iterdir() if item.name.casefold() == part.casefold()]
                if len(matches) > 1 or (matches and matches[0] != part):
                    raise ValueError(f"输入路径大小写不唯一或不一致: {relative}")
            path /= part
            if path.is_symlink():
                raise ValueError(f"输入文件不接受符号链接别名: {relative}")
        path = path.resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"输入文件路径越出项目根目录: {relative}")
        if not path.exists():
            missing.append(relative)
            continue
        if not path.is_file():
            raise ValueError(f"输入文件不存在或不是文件: {relative}")
        if any(path.samefile(previous) for previous in files):
            raise ValueError(f"输入含同一文件的硬链接别名: {relative}")
        files.append(path)
    if missing:
        raise InputUnavailableError("输入文件不存在: " + ", ".join(missing), paths=files, missing=missing)
    return files


# Load the delivered reader without importing the solver pipeline or changing sys.path.
READER_SOURCE = "templates/code/hsk_pipeline/role_inputs.py"
_reader_spec = importlib.util.spec_from_file_location(
    "_hsk_role_reader", Path(__file__).resolve().parents[1] / READER_SOURCE)
_reader = importlib.util.module_from_spec(_reader_spec)
sys.modules[_reader_spec.name] = _reader
_reader_spec.loader.exec_module(_reader)
capture_roles, member_digest, validate_roles = _reader.capture_roles, _reader.member_digest, _reader.validate_roles


def resolve_role_paths(root: Path, roles: list, state: Mapping[str, Any]) -> dict[str, str]:
    """Resolve only the verifier's own project sources, in declared member order."""
    validate_roles(roles)
    sources = (state.get("data") or {}).get("sources") or []
    prep = state.get("preprocessing") or {}
    paths = {}
    for spec in roles:
        name, kind = spec["role"], spec["kind"]
        if kind == "preprocessing_workbook":
            if (prep.get("decision"), prep.get("status"), prep.get("quality_status")) != (
                "project_level", "accepted", "passed"
            ):
                raise ValueError("the approved preprocessing workbook is not current")
            paths[name] = prep.get("workbook") or "数据预处理/数据预处理结果.xlsx"
            continue
        matches = [s for s in sources if isinstance(s, Mapping) and s.get("name") == name]
        if len(matches) != 1 or not isinstance(matches[0].get("path"), str):
            raise ValueError(f"declare exactly one trusted data.sources path for role {name}")
        paths[name] = matches[0]["path"]
    return paths


def declared_role_paths(root: Path, config: Mapping[str, Any], state: Mapping[str, Any]) -> list[str]:
    issues = current_format_issues(config, state)
    if issues:
        raise ValueError("; ".join(issues))
    return list(resolve_role_paths(root, config.get("input_roles"), state).values())


def captured_input_paths(root: Path, config: Mapping[str, Any], state: Mapping[str, Any]) -> list[Path]:
    return input_files(root, declared_role_paths(root, config, state))


def _covered_identities(state: Mapping[str, Any]) -> tuple[set, dict, set]:
    prep = state.get("preprocessing") or {}
    members = prep.get("input_members")
    if not isinstance(members, list) or not members or not all(
        isinstance(m, Mapping) and m.get("kind") == "raw" and m.get("byte_sha256")
        and isinstance(m.get("path"), str) and m.get("role") for m in members
    ):
        raise ValueError("independent inputs need verified preprocessing source identities")
    byte_ids = {m["byte_sha256"] for m in members}
    table_ids = {m["canonical_value_sha256"]: m["read_policy"] for m in members if m.get("canonical_value_sha256")}
    paths = {m["path"] for m in members}
    sources = (state.get("data") or {}).get("sources") or []
    for member in members:
        matches = [source for source in sources if isinstance(source, Mapping) and source.get("name") == member["role"]]
        if len(matches) == 1 and isinstance(matches[0].get("path"), str):
            paths.add(matches[0]["path"])
    covered = prep.get("covered_raw_sources")
    if (not isinstance(covered, list) or not covered or not all(isinstance(path, str) for path in covered)
            or not set(covered).issubset(paths)):
        raise ValueError("covered_raw_sources must name verified preprocessing source identities")
    paths.add(prep.get("workbook") or "数据预处理/数据预处理结果.xlsx")
    if prep.get("workbook_sha256"):
        byte_ids.add(prep["workbook_sha256"])
    return byte_ids, table_ids, paths


def _covered_member(member, covered):
    byte_ids, table_ids, paths = covered
    return (any(member["path"].casefold() == path.casefold() for path in paths)
            or member["byte_sha256"] in byte_ids or member.get("canonical_value_sha256") in table_ids)


def _repeats_source(root, snapshot, member, covered):
    _, table_ids, paths = covered
    candidate = root / member["path"]
    if _covered_member(member, covered) or any(
            (root / path).is_file() and candidate.samefile(root / path) for path in paths):
        return True
    raw = snapshot.raw[member["role"]]
    for expected, policy in table_ids.items():
        if policy["format"] == "xlsx" and not raw.startswith(b"PK"):
            continue
        try:
            _, table = _reader.read_table(raw, policy)
        except (ValueError, OSError, csv.Error):
            continue
        if table.get("canonical_value_sha256") == expected:
            return True
    return False


def raw_base(roles) -> bool:
    return (isinstance(roles, list)
            and all(isinstance(m, Mapping) and m.get("kind") in ("raw", "auxiliary") for m in roles)
            and any(m["kind"] == "raw" for m in roles))


def independent_primary(entry: Mapping[str, Any], state: Mapping[str, Any]) -> bool:
    """Only a bound raw receipt establishes independence from the shared workbook."""
    if not isinstance(entry, Mapping) or not isinstance(state, Mapping):
        return False
    execution = entry.get("solver_execution")
    primary = execution.get("primary") if isinstance(execution, Mapping) else None
    members = primary.get("input_members") if isinstance(primary, Mapping) else None
    if not raw_base(members):
        return False
    try:
        covered = _covered_identities(state)
        if any(_covered_member(m, covered) for m in members):
            return False
        digest = member_digest([m for m in members if m["kind"] == "raw"], semantic=True)
        return digest == entry.get("data_hash") == entry.get("validated_data_hash")
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def observe_role_inputs(root: Path, config: Mapping[str, Any], state: Mapping[str, Any]) -> dict[str, Any]:
    root = root.resolve()
    roles = config.get("input_roles")
    paths = resolve_role_paths(root, roles, state)
    stage = config.get("stage")
    project_input = (state.get("preprocessing") or {}).get("decision") == "project_level" and stage != "preprocessing"
    kinds = {role["kind"] for role in roles}
    if (project_input and "preprocessing_workbook" in kinds and "raw" in kinds
            or not project_input and "preprocessing_workbook" in kinds
            or kinds == {"auxiliary"} or stage == "preprocessing" and kinds != {"raw"}):
        raise ValueError("input roles differ from the approved preprocessing decision and stage")
    try:
        files = input_files(root, list(paths.values()))
    except InputUnavailableError as exc:
        # A missing base must not hide a separately observable change in an auxiliary.
        available = {p.relative_to(root).as_posix() for p in exc.paths}
        aux = [spec for spec in roles if spec["kind"] == "auxiliary"]
        observed = {p.relative_to(root).as_posix(): sha256_file(p) for p in exc.paths}
        evidence = {"paths": list(observed), "issues": [], "observed_sources": {"project": observed, "skill": {}}}
        if aux and all(paths[s["role"]] in available for s in aux):
            part = capture_roles(aux, {s["role"]: root / paths[s["role"]] for s in aux})
            evidence.update(auxiliary_data_sha256=part.auxiliary_data_sha256,
                            semantic_auxiliary_data_sha256=member_digest(part.trusted_members, semantic=True))
        base = [spec for spec in roles if spec["kind"] != "auxiliary"]
        if base and all(paths[s["role"]] in available for s in base):
            part = capture_roles(base, {s["role"]: root / paths[s["role"]] for s in base})
            evidence.update(data_sha256=part.data_sha256,
                            semantic_data_sha256=member_digest(part.trusted_members, semantic=True))
        exc.observation = evidence
        raise
    snapshot = capture_roles(roles, dict(zip(paths, files)))
    issues = []
    base, aux = [], []
    covered = _covered_identities(state) if project_input and kinds & {"raw", "auxiliary"} else None
    for member in snapshot.trusted_members:
        member["path"] = paths[member["role"]]
        if member["kind"] == "preprocessing_workbook":
            expected = str((state["preprocessing"]).get("workbook_sha256") or "").lower()
            if member["byte_sha256"] != expected:
                issues.append("accepted preprocessing workbook bytes have changed")
        elif covered and _repeats_source(root, snapshot, member, covered):
            issues.append(f"{member['kind']} role repeats a covered preprocessing source")
        if member["kind"] == "auxiliary":
            aux.append(member)
        else:
            base.append(member)
    snapshot.verify_current()
    observed = {m["path"]: m["byte_sha256"] for m in snapshot.trusted_members}
    result = {"input_members": snapshot.input_members, "trusted_members": snapshot.trusted_members,
              "paths": list(observed), "data_sha256": snapshot.data_sha256,
              "semantic_data_sha256": member_digest(base, semantic=True), "issues": issues,
              "observed_sources": {"project": observed, "skill": {}}}
    if aux:
        result.update(auxiliary_data_paths=[m["path"] for m in aux],
                      auxiliary_data_sha256=snapshot.auxiliary_data_sha256,
                      semantic_auxiliary_data_sha256=member_digest(aux, semantic=True))
    return result


def accepted_receipt_observation(trusted_members: list, observed: Mapping[str, Any]) -> dict[str, Any]:
    """Bind the original receipt bytes after verifying today's files under the accepted read policy."""
    if not isinstance(trusted_members, list) or not trusted_members or not all(isinstance(m, Mapping) for m in trusted_members):
        raise ValueError("缺少已验收的输入角色记录")
    if member_digest(trusted_members, semantic=True) != member_digest(observed["trusted_members"], semantic=True):
        raise ValueError("当前输入的角色、读取范围或内容与已验收记录不符")
    base = [m for m in trusted_members if m["kind"] != "auxiliary"]
    auxiliary = [m for m in trusted_members if m["kind"] == "auxiliary"]
    return {
        "input_members": [dict(current, byte_sha256=original["byte_sha256"])
                          for current, original in zip(observed["input_members"], trusted_members)],
        "data_sha256": member_digest(base),
        "auxiliary_data_sha256": member_digest(auxiliary) if auxiliary else None,
    }


def reobserve_accepted_roles(root: Path, trusted_members: list, state: Mapping[str, Any], *, stage=None) -> dict[str, Any]:
    if not isinstance(trusted_members, list) or not trusted_members:
        raise ValueError("accepted input members are missing")
    if stage is None:
        stage = "primary" if any(m["kind"] == "preprocessing_workbook" for m in trusted_members) else (
            "preprocessing" if (state.get("preprocessing") or {}).get("decision") == "project_level" else "primary")
    roles = [dict(m["read_policy"], **{k: m[k] for k in ("acquisition", "distributable") if k in m})
             for m in trusted_members]
    result = observe_role_inputs(root, {"input_roles": roles, "stage": stage}, state)
    for kind, key, label in ((False, "semantic_data_sha256", "base"), (True, "semantic_auxiliary_data_sha256", "auxiliary")):
        members = [m for m in trusted_members if (m["kind"] == "auxiliary") == kind]
        if members and member_digest(members, semantic=True) != result[key]:
            result["issues"].append(f"previously accepted {label} input differs in role, scope or content")
    return result


def observe_inputs(root: Path, config: Mapping[str, Any], state: Mapping[str, Any]) -> dict[str, Any]:
    """Observe the declared roles and their current bytes."""
    issues = current_format_issues(config, state)
    if issues:
        raise ValueError("; ".join(issues))
    return observe_role_inputs(root.resolve(), config, state)


def auxiliary_identity_issues(observation: Mapping[str, Any], selection: Mapping[str, Any]) -> list[str]:
    """Compare a completed auxiliary observation with its source-delivery identity."""
    actual = observation.get("semantic_auxiliary_data_sha256")
    expected = selection.get("delivery_auxiliary_sha256")
    if (actual is not None or "trusted_members" in observation) and actual != expected:
        return ["auxiliary input differs from the delivered role identity"]
    return []
