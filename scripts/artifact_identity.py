#!/usr/bin/env python3
"""Artifact identity containers and current stage-name checks."""
from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from pathlib import PurePath, PurePosixPath
import posixpath
import re
from typing import Any

LEGACY_PRIMARY_CODE_KEY = "model"
PRIMARY_CODE_KEY = "primary_code"
ANALYSIS_CODE_KEY = "analysis_code"
ARTIFACT_PATH_FIELDS = (
    "code", "result_analysis_code", "solution_workbook", "result_analysis_workbook",
    "matlab_script", "plot_script", "result_analysis_report",
)


class ArtifactIdentityError(ValueError):
    """Raised when legacy and canonical artifact identities cannot be used safely."""

    def __init__(self, detail: str, *, field: str | None = None) -> None:
        self.field = field
        super().__init__(detail)


def retired_stage_path_issue(relative: str, *, project_root: str | PurePath | None = None) -> str | None:
    """Recognize retired output names; callers select artifact paths, never inputs."""
    if not isinstance(relative, str) or not relative:
        return None
    raw = relative.replace("\\", "/")
    for spelling in (raw, posixpath.normpath(raw)):
        path = PurePosixPath(spelling)
        if project_root is not None:
            try:
                path = path.relative_to(PurePosixPath(str(project_root).replace("\\", "/")))
            except ValueError:
                pass
        parts = path.parts
        if not parts:
            continue
        if parts[0] == "结果数据表":
            return f"已退役阶段目录：{relative}；使用问题X求解/"
        if len(parts) == 1 and re.fullmatch(r"问题[一二三四五六七八九十]+(?:求解|结果深化分析)\.py", parts[0]):
            return f"已退役根目录数值入口：{relative}；放入问题X求解/"
        if re.fullmatch(r"问题[一二三四五六七八九十]+敏感性与鲁棒性结果\.xlsx", parts[-1]):
            return f"已退役工作簿名：{relative}；使用问题X结果深化分析.xlsx"
    return None


def validate_artifact_names(entry: Mapping[str, Any], *, scope: str,
                            project_root: str | PurePath | None = None) -> None:
    """Reject retired stage declarations without changing their values."""
    field = f"{scope}.robustness_workbook"
    if "robustness_workbook" in entry:
        raise ArtifactIdentityError(f"{field}已退役；使用result_analysis_workbook", field=field)
    for container in ("artifact_hashes", "validated_artifact_hashes"):
        hashes = entry.get(container)
        if isinstance(hashes, Mapping) and "robustness_workbook" in hashes:
            field = f"{scope}.{container}.robustness_workbook"
            raise ArtifactIdentityError(f"{field}已退役；使用result_analysis_workbook", field=field)
    stale = entry.get("stale_layers")
    if (isinstance(stale, (Sequence, Set)) and not isinstance(stale, (str, bytes))
            and "robustness_workbook" in stale):
        field = f"{scope}.stale_layers"
        raise ArtifactIdentityError(f"{field}包含已退役层robustness_workbook", field=field)
    for name in ARTIFACT_PATH_FIELDS:
        issue = retired_stage_path_issue(entry.get(name), project_root=project_root)
        if issue:
            field = f"{scope}.{name}"
            raise ArtifactIdentityError(f"{field}: {issue}", field=field)


def validate_project_artifact_names(state: Mapping[str, Any], *,
                                    project_root: str | PurePath | None = None) -> None:
    """Check current artifact declarations independently of project format or recovery."""
    subproblems = state.get("subproblems")
    if isinstance(subproblems, Mapping):
        for question, entry in subproblems.items():
            if isinstance(entry, Mapping):
                validate_artifact_names(entry, scope=f"subproblems.{question}", project_root=project_root)


def _same_hash(left: Any, right: Any) -> bool:
    return str(left).strip().lower() == str(right).strip().lower()


def _hash_container(values: Any) -> dict[str, Any]:
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        raise ArtifactIdentityError("must be a mapping")
    if any(not isinstance(key, str) or value is not None and not isinstance(value, str)
           for key, value in values.items()):
        raise ArtifactIdentityError("must contain string keys and string or null hash values")
    if "robustness_workbook" in values:
        raise ArtifactIdentityError("robustness_workbook已退役；使用result_analysis_workbook",
                                    field="robustness_workbook")
    return dict(values)


def _stale_container(values: Any) -> Sequence[str] | Set[str]:
    if values is None:
        return ()
    if isinstance(values, (str, bytes)) or not isinstance(values, (Sequence, Set)):
        raise ArtifactIdentityError("must be a sequence or set of layer names")
    if any(not isinstance(item, str) for item in values):
        raise ArtifactIdentityError("must contain string layer names")
    if "robustness_workbook" in values:
        raise ArtifactIdentityError("包含已退役层robustness_workbook")
    return values


def validate_identity_container_shapes(entry: Mapping[str, Any], *, scope: str,
                                        project_root: str | PurePath | None = None) -> None:
    """Check consumed container shapes and stage names; leave model aliases separate."""
    for field, check in (("artifact_hashes", _hash_container),
                         ("validated_artifact_hashes", _hash_container),
                         ("stale_layers", _stale_container)):
        try:
            check(entry.get(field))
        except ArtifactIdentityError as exc:
            location = f"{scope}.{field}" + (f".{exc.field}" if exc.field else "")
            raise ArtifactIdentityError(f"{scope}.{field} {exc}", field=location) from exc
    validate_artifact_names(entry, scope=scope, project_root=project_root)


def normalize_artifact_hashes(
    values: Mapping[str, Any] | None,
    *,
    legacy_primary_fallback: Any = None,
) -> dict[str, Any]:
    """Return canonical hashes for read-only audit/migration compatibility.

    The legacy key is never returned. If both keys exist they must denote the same hash;
    otherwise migration is blocked rather than choosing one truth silently. Active project
    writers must call ``canonicalize_entry_hashes`` and therefore cannot rely on these
    read-only aliases.
    """
    normalized = _hash_container(values)
    legacy = normalized.get(LEGACY_PRIMARY_CODE_KEY)
    primary = normalized.get(PRIMARY_CODE_KEY)
    if legacy not in (None, "") and primary not in (None, "") and not _same_hash(legacy, primary):
        raise ArtifactIdentityError(
            "artifact_hashes.model conflicts with artifact_hashes.primary_code; "
            "legacy/new implementation identities must agree before migration"
        )
    if primary in (None, ""):
        if legacy not in (None, ""):
            normalized[PRIMARY_CODE_KEY] = legacy
        elif legacy_primary_fallback not in (None, ""):
            normalized[PRIMARY_CODE_KEY] = legacy_primary_fallback
    normalized.pop(LEGACY_PRIMARY_CODE_KEY, None)
    return normalized


def normalize_stale_layers(values: Any) -> list[str]:
    """Map the v8 implementation layer name model -> primary_code for read-only comparison."""
    return sorted({PRIMARY_CODE_KEY if item == LEGACY_PRIMARY_CODE_KEY else item for item in _stale_container(values)})


def entry_alias_issues(entry: Mapping[str, Any], *, scope: str = "subproblem") -> list[str]:
    """Report contradictory legacy/canonical identities without treating aliases as current."""
    try:
        validate_artifact_names(entry, scope=scope)
    except ArtifactIdentityError as exc:
        return [str(exc)]
    issues: list[str] = []
    for field, fallback in (
        ("artifact_hashes", entry.get("model_hash")),
        ("validated_artifact_hashes", entry.get("validated_model_hash")),
    ):
        try:
            normalize_artifact_hashes(entry.get(field), legacy_primary_fallback=fallback)
        except ArtifactIdentityError as exc:
            issues.append(f"{scope}.{field}: {exc}")
    return issues


def active_alias_issues(entry: Mapping[str, Any], *, scope: str = "subproblem") -> list[str]:
    """Return legacy implementation aliases that block an active project-state write."""
    issues = list(entry_alias_issues(entry, scope=scope))
    for field, canonical in (
        ("artifact_hashes", "artifact_hashes.primary_code"),
        ("validated_artifact_hashes", "validated_artifact_hashes.primary_code"),
    ):
        values = entry.get(field)
        if isinstance(values, Mapping) and values.get(LEGACY_PRIMARY_CODE_KEY) not in (None, ""):
            issues.append(
                f"{scope}.{field}.model is historical read-only compatibility; "
                f"migrate to {canonical} before active project writes"
            )
    for field, canonical in (
        ("model_hash", "artifact_hashes.primary_code"),
        ("validated_model_hash", "validated_artifact_hashes.primary_code"),
    ):
        if entry.get(field) not in (None, ""):
            issues.append(
                f"{scope}.{field} is historical read-only compatibility; "
                f"migrate to {canonical} before active project writes"
            )
    try:
        stale = _stale_container(entry.get("stale_layers"))
    except ArtifactIdentityError as exc:
        issues.append(f"{scope}.stale_layers {exc}")
        stale = ()
    if LEGACY_PRIMARY_CODE_KEY in stale:
        issues.append(
            f"{scope}.stale_layers contains historical layer 'model'; "
            "migrate it to 'primary_code' before active project writes"
        )
    return list(dict.fromkeys(issues))


def canonicalize_entry_hashes(entry: dict[str, Any]) -> None:
    """Require canonical implementation identity before mutating active project state.

    Phase I I3a retires the old behavior that silently migrated artifact aliases inside
    active writers. Historical readers may still use ``normalize_artifact_hashes`` and
    ``normalize_stale_layers`` for audit/migration diagnostics, but any active write must
    begin from canonical ``primary_code`` state.
    """
    validate_artifact_names(entry, scope="subproblem")
    issues = active_alias_issues(entry)
    if issues:
        raise ArtifactIdentityError("active project write requires canonical artifact identity: " + "; ".join(issues))

    current = normalize_artifact_hashes(entry.get("artifact_hashes"))
    validated = normalize_artifact_hashes(entry.get("validated_artifact_hashes"))
    if current or "artifact_hashes" in entry:
        entry["artifact_hashes"] = current
    if validated or "validated_artifact_hashes" in entry:
        entry["validated_artifact_hashes"] = validated
    if "stale_layers" in entry:
        entry["stale_layers"] = normalize_stale_layers(entry.get("stale_layers"))
