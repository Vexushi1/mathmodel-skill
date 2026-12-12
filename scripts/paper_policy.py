"""Identify the project paper format and its single selected manuscript."""
from __future__ import annotations

from collections.abc import Mapping
import re

CURRENT_FORMAT = "2.0.0"


def current_project(state):
    project = state.get("project") if isinstance(state, Mapping) else None
    return isinstance(project, Mapping) and project.get("evidence_format") == CURRENT_FORMAT


def current_policy(policy):
    return (isinstance(policy, Mapping)
            and policy.get("protocol_version") == CURRENT_FORMAT
            and "mode" not in policy)


def current_issue(state, *, required=False):
    if not isinstance(state, Mapping):
        return "项目 State 必须为映射"
    if required and not current_project(state):
        return "正式论文交付要求 State.project.evidence_format=2.0.0；旧项目按原固定提交运行"
    framework = state.get("paper_framework")
    if framework is not None and not isinstance(framework, Mapping):
        return "paper_framework 必须为映射"
    if not isinstance(framework, Mapping) or "claim_consumption_policy" not in framework:
        return "正式交付缺少论文主张记录" if required else None
    if not current_policy(framework["claim_consumption_policy"]):
        return "当前项目须使用 2.0.0 论文主张记录且不含 mode；旧记录按原固定提交运行"


def selected_paper_source(state):
    if current_issue(state):
        return None
    framework = state.get("paper_framework")
    policy = framework.get("claim_consumption_policy") if isinstance(framework, Mapping) else None
    if not current_policy(policy):
        return None
    source = policy.get("paper_source")
    if not isinstance(source, Mapping):
        return None
    fmt, entry = source.get("format"), source.get("entrypoint")
    if not isinstance(fmt, str) or not isinstance(entry, str):
        return None
    pattern = {"latex": r"final_latex/[^/\\:\x00-\x1f\x7f-\x9f]+\.tex",
               "docx": r"draft_docx/[^/\\:\x00-\x1f\x7f-\x9f]+\.docx"}.get(fmt)
    if pattern and re.fullmatch(pattern, entry):
        return fmt, entry
    return None


def preprocessing_figure_required(state):
    preprocessing = state.get("preprocessing") or {}
    return (preprocessing.get("decision") in {"project_level", "question_local"}
            and bool(preprocessing.get("operations")))


def has_preprocessing_figure(state):
    approved = (state.get("artifacts") or {}).get("approved_figures") or []
    return preprocessing_figure_required(state) or any(
        isinstance(path, str) and path.startswith("数据预处理/") for path in approved)
