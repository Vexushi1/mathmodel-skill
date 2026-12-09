"""Observe the actual files used by a stage and its accepted result."""
from __future__ import annotations

from pathlib import Path, PurePosixPath, PureWindowsPath
import sys
import re
import importlib.util
from typing import Any, Mapping

from artifact_fingerprint import combined_hash, combined_hash_from_entries, sha256_file
from execution_protocol import AUXILIARY_RECEIPT_VERSION, auxiliary_config_issues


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
        raise ValueError("data_paths必须声明非空实际输入文件列表")
    root = root.resolve()
    files: list[Path] = []
    missing: list[str] = []
    seen: set[str] = set()
    for relative in declared:
        if (not isinstance(relative, str) or not relative.strip() or "\\" in relative
                or PurePosixPath(relative).is_absolute() or PureWindowsPath(relative).drive
                or any(part in {"", ".", ".."} for part in relative.split("/"))
                or "\0" in relative or ":" in relative):
            raise ValueError(f"data_paths必须使用非空项目相对POSIX文件路径: {relative!r}")
        if relative.casefold() in seen:
            raise ValueError(f"data_paths含重复或大小写别名: {relative}")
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
            raise ValueError(f"data_paths含同一文件的硬链接别名: {relative}")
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
    if config.get("run_receipt_protocol_version") == "2.0.0":
        return list(resolve_role_paths(root, config.get("input_roles"), state).values())
    from execution_protocol import declared_input_paths
    return declared_input_paths(config)


def captured_input_paths(root: Path, config: Mapping[str, Any], state: Mapping[str, Any]) -> list[Path]:
    return input_files(root, declared_role_paths(root, config, state))


def _covered_identities(root: Path, state: Mapping[str, Any]) -> tuple[set, dict, dict]:
    prep = state.get("preprocessing") or {}
    members = prep.get("input_members") or []
    byte_ids = {m["byte_sha256"] for m in members}
    table_ids = {m["canonical_value_sha256"]: m["read_policy"] for m in members if m.get("canonical_value_sha256")}
    observed = {}
    old_paths = set(prep.get("covered_raw_sources") or []) - {m["path"] for m in members}
    if old_paths:
        for path in input_files(root, sorted(old_paths)):
            digest = sha256_file(path)
            byte_ids.add(digest)
            observed[path.relative_to(root).as_posix()] = digest
    if not byte_ids:
        raise ValueError("independent auxiliary inputs need verified preprocessing source identities")
    return byte_ids, table_ids, observed


def _repeats_source(snapshot, member, covered):
    byte_ids, table_ids, _ = covered
    if member["byte_sha256"] in byte_ids or member.get("canonical_value_sha256") in table_ids:
        return True
    raw = snapshot.raw[member["role"]]
    for expected, policy in table_ids.items():
        if policy["format"] == "xlsx" and not raw.startswith(b"PK"):
            continue
        try:
            _, table = _reader.read_table(raw, policy)
        except (ValueError, UnicodeError, OSError):
            continue
        if table.get("canonical_value_sha256") == expected:
            return True
    return False


def observe_role_inputs(root: Path, config: Mapping[str, Any], state: Mapping[str, Any]) -> dict[str, Any]:
    root = root.resolve()
    roles = config.get("input_roles")
    paths = resolve_role_paths(root, roles, state)
    stage = config.get("stage")
    project_input = (state.get("preprocessing") or {}).get("decision") == "project_level" and stage != "preprocessing"
    kinds = {role["kind"] for role in roles}
    if (project_input and ("preprocessing_workbook" not in kinds or "raw" in kinds)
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
    covered = _covered_identities(root, state) if project_input and "auxiliary" in kinds else None
    for member in snapshot.trusted_members:
        member["path"] = paths[member["role"]]
        if member["kind"] == "preprocessing_workbook":
            expected = str((state["preprocessing"]).get("workbook_sha256") or "").lower()
            if member["byte_sha256"] != expected:
                issues.append("accepted preprocessing workbook bytes have changed")
        if member["kind"] == "auxiliary":
            aux.append(member)
            if covered and _repeats_source(snapshot, member, covered):
                issues.append("auxiliary role repeats a covered preprocessing source")
        else:
            base.append(member)
    snapshot.verify_current()
    observed = {m["path"]: m["byte_sha256"] for m in snapshot.trusted_members}
    if covered:
        observed.update(covered[2])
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


def observe_preprocessing_inputs(root: Path, config: Mapping[str, Any]) -> tuple[str, dict[str, str]]:
    """Observe 1.0 raw inputs once; historical single-file and combined identities are valid."""
    root = root.resolve()
    files = input_files(root, config.get("data_paths"))
    hashes = {path.relative_to(root).as_posix(): sha256_file(path) for path in files}
    combined = combined_hash_from_entries(sorted(hashes.items()))
    if len(hashes) == 1 and combined != str(config.get("data_sha256", "")).lower():
        return next(iter(hashes.values())), hashes
    assert combined is not None  # input_files requires a nonempty declaration.
    return combined, hashes


def observe_inputs(root: Path, config: Mapping[str, Any], state: Mapping[str, Any]) -> dict[str, Any]:
    """Return current input bytes and issues, never replacing delivered hashes."""
    root = root.resolve()
    if config.get("run_receipt_protocol_version") == "2.0.0":
        return observe_role_inputs(root, config, state)
    configuration_issues = auxiliary_config_issues(config)
    if configuration_issues:
        raise ValueError("; ".join(configuration_issues))
    try:
        files = input_files(root, config.get("data_paths"))
    except InputUnavailableError as exc:
        exc.observation = {"paths": [path.relative_to(root).as_posix() for path in exc.paths], "issues": []}
        raise
    mode = config.get("data_identity_mode", "combined")
    preprocessing = state.get("preprocessing") or {}
    issues: list[str] = []
    if mode == "preprocessing_workbook":
        if (preprocessing.get("decision") != "project_level" or preprocessing.get("status") != "accepted"
                or preprocessing.get("quality_status") != "passed"):
            raise ValueError("preprocessing_workbook输入必须绑定accepted/passed项目级预处理")
        accepted = input_files(root, [preprocessing.get("workbook") or "数据预处理/数据预处理结果.xlsx"])
        if len(files) != 1 or files != accepted or files[0].suffix.lower() != ".xlsx":
            raise ValueError("preprocessing_workbook的data_paths必须恰含唯一已登记预处理XLSX")
        digest = sha256_file(files[0])
        if digest != str(preprocessing.get("workbook_sha256", "")).lower():
            issues.append("预处理工作簿当前文件SHA-256与已验收身份不一致")
    elif mode == "combined":
        if preprocessing.get("decision") == "project_level":
            raise ValueError("新1.1 project_level阶段必须显式data_identity_mode=preprocessing_workbook")
        digest = combined_hash(files, root)
    else:
        raise ValueError(f"不支持的data_identity_mode: {mode!r}")
    expected = str(config.get("data_sha256", "")).lower()
    if not re.fullmatch(r"[0-9a-f]{64}", expected) or digest != expected:
        issues.append("当前实际输入data_sha256与已交付RUN_CONFIG不一致")
    result = {"paths": [path.relative_to(root).as_posix() for path in files],
              "data_sha256": digest, "data_identity_mode": mode, "issues": issues}
    if config.get("run_receipt_protocol_version") == AUXILIARY_RECEIPT_VERSION:
        try:
            auxiliaries = input_files(root, config["auxiliary_data_paths"])
        except InputUnavailableError as exc:
            # Preserve observations already made before discovering an absent
            # auxiliary; absence must not hide a real change to the base input.
            exc.observation = {**result, "auxiliary_data_paths": [
                path.relative_to(root).as_posix() for path in exc.paths]}
            raise
        if any(aux.samefile(base) for aux in auxiliaries for base in files):
            raise ValueError("auxiliary_data_paths不得重复主数据文件或其别名")
        covered = preprocessing.get("covered_raw_sources")
        if not isinstance(covered, list) or not covered or any(not isinstance(item, str) or not item.strip() for item in covered):
            raise ValueError("辅助输入核验需要有效covered_raw_sources")
        for relative in covered:
            if (PurePosixPath(relative).is_absolute() or PureWindowsPath(relative).drive
                    or "\\" in relative or any(part in {"", ".", ".."} for part in relative.split("/"))):
                raise ValueError("covered_raw_sources路径必须为规范项目相对路径")
            covered_path = (root / relative).resolve()
            if not covered_path.is_relative_to(root):
                raise ValueError("covered_raw_sources路径越出项目根目录")
            for aux in auxiliaries:
                same_name = aux.relative_to(root).as_posix().casefold() == relative.casefold()
                same_file = covered_path.is_file() and aux.samefile(covered_path)
                if same_name or same_file:
                    raise ValueError("auxiliary_data_paths不得重读covered_raw_sources已覆盖原始源")
        auxiliary_digest = combined_hash(auxiliaries, root)
        if auxiliary_digest != config["auxiliary_data_sha256"].lower():
            issues.append("当前实际auxiliary_data_sha256与已交付RUN_CONFIG不一致")
        result.update(auxiliary_data_paths=[path.relative_to(root).as_posix() for path in auxiliaries],
                      auxiliary_data_sha256=auxiliary_digest)
        result["paths"].extend(result["auxiliary_data_paths"])
    return result
