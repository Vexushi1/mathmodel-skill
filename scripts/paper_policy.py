"""Identify the project paper format and its single selected manuscript."""
from __future__ import annotations

from collections.abc import Mapping
import re

CURRENT_FORMAT = "2.0.0"
CURRENT = (CURRENT_FORMAT, None)
SELECTED_FORMATS = (CURRENT, ("1.5.0", "enforce_selected_paper_claim_chain"))


def current_project(state):
    project = state.get("project") if isinstance(state, Mapping) else None
    return isinstance(project, Mapping) and project.get("evidence_format") == CURRENT_FORMAT


def policy_pair(policy):
    if isinstance(policy, Mapping):
        return policy.get("protocol_version"), policy.get("mode")
    return None, None


def current_issue(state, *, required=False):
    if not current_project(state):
        return None
    framework = state.get("paper_framework")
    if not isinstance(framework, Mapping) or "claim_consumption_policy" not in framework:
        return "正式交付缺少论文主张记录" if required else None
    if policy_pair(framework["claim_consumption_policy"]) != CURRENT:
        return "当前项目须使用 2.0.0 论文主张记录"


def selected_paper_source(state):
    framework = state.get("paper_framework")
    policy = framework.get("claim_consumption_policy") if isinstance(framework, Mapping) else None
    if current_issue(state) or policy_pair(policy) not in SELECTED_FORMATS:
        return None
    source = policy.get("paper_source")
    if not isinstance(source, Mapping):
        return None
    fmt, entry = source.get("format"), source.get("entrypoint")
    pattern = {"latex": r"final_latex/[^/\\:\x00-\x1f]+\.tex",
               "docx": r"draft_docx/[^/\\:\x00-\x1f]+\.docx"}.get(fmt)
    if pattern and isinstance(entry, str) and re.fullmatch(pattern, entry):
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
