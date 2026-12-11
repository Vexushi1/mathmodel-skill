#!/usr/bin/env python3
"""Artifact identity containers and current stage-name checks."""
from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from pathlib import PurePath, PurePosixPath
import posixpath
import re
from typing import Any

import yaml

PRIMARY_CODE_KEY = "primary_code"
ANALYSIS_CODE_KEY = "analysis_code"
CURRENT_FRAMEWORK_VERSION = "v0.8-project-memory"
RETIRED_QUESTION_FIELDS = (
    "problem_types", "model_hash", "validated_model_hash", "semantic_hash",
    "validated_semantic_hash", "approved_semantic_hash", "validation_status",
)
ARTIFACT_PATH_FIELDS = (
    "code", "result_analysis_code", "solution_workbook", "result_analysis_workbook",
    "matlab_script", "plot_script", "result_analysis_report",
)


class ArtifactIdentityError(ValueError):
    """A consumed State field is malformed or retired."""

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
    """Check current consumed fields before reading, recovering or writing a project."""
    _require_mapping(state, "State")
    project = state.get("project")
    if project is not None:
        _require_mapping(project, "project")
        _reject_fields(project, ("problem_types",), "project")
    subproblems = state.get("subproblems", {})
    _require_mapping(subproblems, "subproblems")
    for question, entry in subproblems.items():
        validate_identity_container_shapes(entry, scope=f"subproblems.{question}", project_root=project_root)
    if "paper_framework" in state:
        framework = state["paper_framework"]
        _require_mapping(framework, "paper_framework")
        _reject_fields(framework, ("proposition_limit", "proposition_budget_status",
                                    "proposition_budget_reason"), "paper_framework")
        if "version" in framework and framework["version"] != CURRENT_FRAMEWORK_VERSION:
            field = "paper_framework.version"
            raise ArtifactIdentityError(f"{field} must be {CURRENT_FRAMEWORK_VERSION}", field=field)
    # Keep graph and plotting semantics with their existing authorities.
    from state_transitions import dependency_edges
    from plot_backend import inspect_plotting
    try:
        dependency_edges(subproblems)
    except ValueError as exc:
        raise ArtifactIdentityError(str(exc), field=getattr(exc, "field", "subproblems")) from exc
    plotting = inspect_plotting(state)
    if plotting["issues"]:
        raise ArtifactIdentityError("; ".join(plotting["issues"]), field="plotting")


def _require_mapping(value: Any, scope: str) -> None:
    if not isinstance(value, Mapping):
        raise ArtifactIdentityError(f"{scope} must be a mapping", field=scope)


def _reject_fields(values: Mapping[str, Any], retired: Sequence[str], scope: str) -> None:
    for name in retired:
        if name in values:
            field = f"{scope}.{name}"
            raise ArtifactIdentityError(f"{field}已退役；请使用当前项目字段", field=field)


def validate_state_mapping_nodes(node: Any) -> None:
    """Check consumed mapping keys before YAML construction can discard duplicates."""
    def mapping(value: Any, scope: str) -> dict[str, Any]:
        if not isinstance(value, yaml.MappingNode):
            return {}  # Parsed shape checks handle non-mappings and nullable fields.
        pairs: dict[str, Any] = {}
        for key, child in value.value:
            if (not isinstance(key, yaml.ScalarNode) or key.tag != "tag:yaml.org,2002:str"
                    or key.value == "<<"):
                raise ArtifactIdentityError(f"{scope or 'State'} requires string keys without merge", field=scope or "State")
            field = f"{scope}.{key.value}" if scope else key.value
            if key.value in pairs:
                raise ArtifactIdentityError(f"{field} has a duplicate key", field=field)
            pairs[key.value] = child
        return pairs

    root = mapping(node, "")
    for name in ("project", "paper_framework", "plotting"):
        mapping(root.get(name), name)
    questions = mapping(root.get("subproblems"), "subproblems")
    for question, value in questions.items():
        scope = f"subproblems.{question}"
        entry = mapping(value, scope)
        for name in ("classification", "artifact_hashes", "validated_artifact_hashes"):
            mapping(entry.get(name), f"{scope}.{name}")
        dependencies = entry.get("depends_on")
        if isinstance(dependencies, yaml.SequenceNode):
            for index, dependency in enumerate(dependencies.value):
                mapping(dependency, f"{scope}.depends_on[{index}]")


def _hash_container(values: Any) -> dict[str, Any]:
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        raise ArtifactIdentityError("must be a mapping")
    if any(not isinstance(key, str) or value is not None and not isinstance(value, str)
           for key, value in values.items()):
        raise ArtifactIdentityError("must contain string keys and string or null hash values")
    for name in ("model", "robustness_workbook"):
        if name in values:
            replacement = PRIMARY_CODE_KEY if name == "model" else "result_analysis_workbook"
            raise ArtifactIdentityError(f"{name}已退役；使用{replacement}", field=name)
    return dict(values)


def _stale_container(values: Any) -> Sequence[str] | Set[str]:
    if values is None:
        return ()
    if isinstance(values, (str, bytes)) or not isinstance(values, (Sequence, Set)):
        raise ArtifactIdentityError("must be a sequence or set of layer names")
    if any(not isinstance(item, str) for item in values):
        raise ArtifactIdentityError("must contain string layer names")
    for name in ("model", "robustness_workbook"):
        if name in values:
            raise ArtifactIdentityError(f"包含已退役层{name}")
    return values


def validate_identity_container_shapes(entry: Mapping[str, Any], *, scope: str,
                                        project_root: str | PurePath | None = None) -> None:
    """Check current question fields, containers and declared stage names."""
    _require_mapping(entry, scope)
    _reject_fields(entry, RETIRED_QUESTION_FIELDS, scope)
    if "classification" in entry:
        classification = entry["classification"]
        _require_mapping(classification, f"{scope}.classification")
        _reject_fields(classification, ("capabilities", "legacy_task_packs"), f"{scope}.classification")
    for field, check in (("artifact_hashes", _hash_container),
                         ("validated_artifact_hashes", _hash_container),
                         ("stale_layers", _stale_container)):
        try:
            check(entry.get(field))
        except ArtifactIdentityError as exc:
            location = f"{scope}.{field}" + (f".{exc.field}" if exc.field else "")
            raise ArtifactIdentityError(f"{scope}.{field} {exc}", field=location) from exc
    validate_artifact_names(entry, scope=scope, project_root=project_root)


def normalize_artifact_hashes(values: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return a checked copy of current artifact hashes."""
    return _hash_container(values)


def normalize_stale_layers(values: Any) -> list[str]:
    """Return sorted, distinct current layer names."""
    return sorted(set(_stale_container(values)))


def entry_issues(entry: Mapping[str, Any], *, scope: str = "subproblem") -> list[str]:
    """Report malformed or retired question fields without changing the entry."""
    try:
        validate_identity_container_shapes(entry, scope=scope)
    except ArtifactIdentityError as exc:
        return [str(exc)]
    return []


def canonicalize_entry_hashes(entry: dict[str, Any]) -> None:
    """Normalize current containers after checking the entire question entry."""
    validate_identity_container_shapes(entry, scope="subproblem")
    current = normalize_artifact_hashes(entry.get("artifact_hashes"))
    validated = normalize_artifact_hashes(entry.get("validated_artifact_hashes"))
    if current or "artifact_hashes" in entry:
        entry["artifact_hashes"] = current
    if validated or "validated_artifact_hashes" in entry:
        entry["validated_artifact_hashes"] = validated
    if "stale_layers" in entry:
        entry["stale_layers"] = normalize_stale_layers(entry.get("stale_layers"))
