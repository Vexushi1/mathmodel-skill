#!/usr/bin/env python3
"""Validate framework structure, shared traces and question-scoped evidence."""
from __future__ import annotations

import argparse
import ast
import hashlib
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage_code as STAGE_CODE
import analysis_comparison as COMPARISON
import artifact_identity as ARTIFACT_IDENTITY
from semantic_identity import (
    FENCE_RE, Q_HEADING_RE, SemanticIdentityError, question_sections as _question_sections,
)

COMPACT_HEADINGS = (
    "# 模型论文框架",
    "## 当前有效口径",
    "## 各问模型与结果",
    "## 图表证据链",
    "## 待办与缺口",
)
FULL_EXTRA_HEADINGS = (
    "## 论文整体框架",
    "### 命题与证明规划",
    "## 同步检查",
)
V08_HEADINGS = (
    "### Terminology Registry",
    "### Numeric Profile",
)
V08_FULL_HEADINGS = (
    "#### Title Claim Gate",
    "### Paper Fragment Dependency Map",
)
CROSS_QUESTION_HEADING_ALIASES = (
    "## 综合检验与跨问结论",
    "## 综合检验与跨问判断",
)
VALID_MODES = {"compact", "full"}
SOLVED_STATUSES = {"solved", "analyzed", "validated", "written", "completed"}
FRAMEWORK_REQUIRED_PHASES = {
    "model_design", "solve_validate", "figure_evidence", "writing_docx",
    "writing_latex", "ai_cleanup", "latex_compile_quality",
    "review_delivery", "completed",
}
PROPOSITION_DEFAULT_BUDGET = 4
PROPOSITION_ID_PATTERN = re.compile(r"^P[1-9][0-9]*$")
PROPOSITION_STATE_FIELDS = {
    "proposition_default_budget", "proposition_count", "proposition_status", "propositions",
}
TERM_ID_PATTERN = re.compile(r"^T[1-9][0-9]*$")
NUMERIC_ID_PATTERN = re.compile(r"^N[1-9][0-9]*$")
TITLE_CLAIM_ID_PATTERN = re.compile(r"^TC[1-9][0-9]*$")
PAPER_FRAGMENT_ID_PATTERN = re.compile(r"^paper\.[A-Za-z0-9_.-]+$")
FORMULA_ID_PATTERN = re.compile(r"^F[1-9][0-9]*$")
FORMULA_ROLES = {"final_model_relation", "key_bridge_relation", "supporting_derivation"}
FORMULA_STATUSES = {"closed", "gap", "stale"}
FORMULA_TEMPLATE_ROLE = "final_model_relation / key_bridge_relation / supporting_derivation"
FORMULA_TEMPLATE_STATUS = "closed / gap / stale"
ALGORITHM_ID_PATTERN = re.compile(r"^A[1-9][0-9]*$")
ALGORITHM_PRESENTATION_MODES = {"not_needed", "stepwise", "pseudocode"}
ALGORITHM_TRACE_MODES = {"stepwise", "pseudocode"}
ALGORITHM_TRACE_STATUSES = {"current", "stale"}
ALGORITHM_TEMPLATE_PRESENTATION = "not_needed / stepwise / pseudocode"
ALGORITHM_TEMPLATE_TRACE_MODE = "stepwise / pseudocode"
ALGORITHM_TEMPLATE_TRACE_STATUS = "current / stale"
PREFLIGHT_SUMMARY_STATES = {"required", "inline", "not_applicable", "missing"}
PREFLIGHT_PROPOSITION_STATES = {
    "not_assessed", "candidate", "planned", "current", "stale", "removed", "missing",
}
PREFLIGHT_ALGORITHM_STATES = {"not_needed", "stepwise", "pseudocode", "missing"}
PREFLIGHT_REASONING_STATES = {"yes", "no", "adjudicate"}
PREFLIGHT_STATUSES = {"current", "needs_adjudication", "review_required", "stale", "not_applicable"}
PREFLIGHT_TEMPLATE_SUMMARY = "required / inline / not_applicable / missing"
PREFLIGHT_TEMPLATE_PROPOSITION = "not_assessed / candidate / planned / current / stale / removed / missing"
PREFLIGHT_TEMPLATE_ALGORITHM = "not_needed / stepwise / pseudocode / missing"
PREFLIGHT_TEMPLATE_REASONING = "yes / no / adjudicate"
PREFLIGHT_TEMPLATE_STATUS = "current / needs_adjudication / review_required / stale / not_applicable"
FORMULA_ROLE_ALIASES = {
    "final": "final_model_relation",
    "bridge": "key_bridge_relation",
    "supporting": "supporting_derivation",
    "final_model_relation": "final_model_relation",
    "key_bridge_relation": "key_bridge_relation",
    "supporting_derivation": "supporting_derivation",
}
TRACE_HEADERS = {
    "formula": ["Formula ID", "对应小问", "Role", "Source", "Depends on", "Derivation", "Destination", "代码/证据锚点", "状态"],
    "algorithm": ["Algorithm ID", "小问", "角色", "输入/状态", "核心操作", "循环/分支/阶段", "Formula/Proposition/Constraint 锚点", "终止条件", "输出", "代码锚点", "呈现模式", "状态"],
    "preflight": ["小问", "Formula Roles", "Core Model Summary", "Proposition / Proof", "Algorithm Presentation", "需加载的条件资源", "Full Reasoning", "Preflight Status"],
}


def _read_state(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    ARTIFACT_IDENTITY.validate_state_mapping_nodes(yaml.compose(text, Loader=yaml.SafeLoader))
    value = yaml.safe_load(text)
    return {} if value is None else value


def sha256_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def infer_mode(text: str, state: Mapping[str, Any] | None, explicit: str | None) -> str:
    if explicit:
        mode = explicit
    elif isinstance(state, Mapping):
        mode = str((state.get("paper_framework", {}) or {}).get("mode", "")).strip()
    else:
        mode = ""
    if not mode:
        match = re.search(r"(?mi)^-\s*(?:框架模式|mode)\s*[:：]\s*`?(compact|full)`?\s*$", text)
        mode = match.group(1).lower() if match else "compact"
    if mode not in VALID_MODES:
        raise ValueError(f"unknown framework mode: {mode}")
    return mode


def required_headings(mode: str) -> tuple[str, ...]:
    return COMPACT_HEADINGS if mode == "compact" else (*COMPACT_HEADINGS, *FULL_EXTRA_HEADINGS)


def _extract_int(text: str, label: str) -> int | None:
    match = re.search(rf"{re.escape(label)}\s*[:：]\s*`?(\d+)`?", text)
    return int(match.group(1)) if match else None


def _extract_scalar(text: str, label: str) -> str | None:
    # Horizontal whitespace only: a blank field must never consume the next Markdown heading.
    match = re.search(
        rf"(?mi)^-?[ \t]*{re.escape(label)}[ \t]*[:：][ \t]*`?([^`\n]*?)`?[ \t]*$",
        text,
    )
    return match.group(1).strip() if match else None


def _section_between(text: str, heading: str) -> str:
    start = text.find(heading)
    if start < 0:
        return ""
    tail = text[start + len(heading):]
    next_heading = re.search(r"\n#{1,4}\s+", tail)
    return tail[:next_heading.start()] if next_heading else tail


def _proposition_section(text: str) -> str:
    return _section_between(text, "### 命题与证明规划")


def _proposition_rows(text: str) -> list[tuple[str, list[str]]]:
    rows: list[tuple[str, list[str]]] = []
    for line in _proposition_section(text).splitlines():
        match = re.match(r"^\|\s*(P\d+)\s*\|", line)
        if match:
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            rows.append((match.group(1), cells))
    return rows


def _declared_questions(value: str) -> set[str] | None:
    tokens = [part.strip("`") for part in re.split(r"[\s/,，;；、]+", value.strip("` ")) if part]
    if any(not re.fullmatch(r"Q[1-9][0-9]*", item) for item in tokens):
        return None
    return set(tokens)


class _TraceRow:
    def __init__(self, cells: list[str], owner: str | None, table: int, *, local: bool = False):
        self.cells = cells
        self.owner = owner
        self.table = table
        self.local = local

    @property
    def questions(self) -> set[str]:
        return (_declared_questions(self.cells[1]) or set()) if len(self.cells) > 1 else set()

    @property
    def associated_questions(self) -> set[str]:
        questions = self.questions
        if not questions and len(self.cells) > 1 and not self.cells[1] and self.owner:
            questions = {self.owner}
        return questions

    def relevant(self, scope: set[str] | None) -> bool:
        questions = self.associated_questions
        return scope is None or not questions or bool(questions & scope)


def _template_trace_row(kind: str, cells: list[str]) -> bool:
    if not any(cells):
        return True
    pattern = {"formula": FORMULA_ID_PATTERN, "algorithm": ALGORITHM_ID_PATTERN,
               "preflight": re.compile(r"Q[1-9][0-9]*")}[kind]
    if cells[0] and not pattern.fullmatch(cells[0]):
        return False
    if kind == "formula" and len(cells) >= 9:
        return ((not cells[1] or not cells[0]) and cells[2] == FORMULA_TEMPLATE_ROLE
                and not any(cells[3:8]) and cells[8] in {FORMULA_TEMPLATE_STATUS, "closed / gap"})
    if kind == "algorithm":
        return (not any(cells[1:]) or
                (len(cells) >= 12 and not any(cells[1:10])
                 and cells[10] == ALGORITHM_TEMPLATE_TRACE_MODE
                 and cells[11] == ALGORITHM_TEMPLATE_TRACE_STATUS))
    if kind == "preflight" and len(cells) >= 8:
        return (cells[2] == PREFLIGHT_TEMPLATE_SUMMARY
                and cells[3] == PREFLIGHT_TEMPLATE_PROPOSITION
                and cells[4] == PREFLIGHT_TEMPLATE_ALGORITHM
                and cells[6] == PREFLIGHT_TEMPLATE_REASONING
                and cells[7] == PREFLIGHT_TEMPLATE_STATUS)
    return False


class _FrameworkFacts:
    """One temporary view of real tables and Markdown question ownership."""

    def __init__(self, text: str):
        self.lines = text.splitlines(keepends=True)
        self.line_questions: list[set[str] | None] = [None] * len(self.lines)
        self.line_propositions: dict[int, str] = {}
        self.rows: dict[str, list[_TraceRow]] = {name: [] for name in ("formula", "algorithm", "preflight")}
        self.issues: list[str] = []
        self.headings: set[str] = set()
        sections: dict[str, list[str]] = {}
        owner: str | None = None
        fence: str | None = None
        table: tuple[str | None, int, int | None, int] | None = None
        legacy: tuple[str, int, int | None, int] | None = None
        legacy_headings = {
            "### 核心公式 Trace": ("formula", 9, 1),
            "### Algorithm Trace": ("algorithm", 12, 1),
            "### 逐问写作能力预检": ("preflight", 8, 0),
            "### 命题与证明规划": ("proposition", 9, 1),
        }
        for number, raw in enumerate(self.lines):
            line = raw.rstrip("\r\n")
            marker = FENCE_RE.fullmatch(line)
            if fence is not None:
                self.line_questions[number] = {owner} if owner else None
                if (marker and marker.group(1)[0] == fence[0]
                        and len(marker.group(1)) >= len(fence) and not marker.group(2).strip()):
                    fence = None
                continue
            if marker and (marker.group(1)[0] != "`" or "`" not in marker.group(2)):
                fence = marker.group(1)
                table = None
                self.line_questions[number] = {owner} if owner else None
                continue
            heading = re.match(r"^(#{1,6})[ \t]+(.+?)\s*$", line)
            if heading:
                table = None
                if len(heading.group(1)) <= 4:
                    legacy = None
                if len(heading.group(1)) <= 3:
                    owner = None
                question = Q_HEADING_RE.fullmatch(line)
                if question:
                    owner = question.group(1)
                    sections[owner] = []
                self.headings.add(line.strip())
                if line.strip() in legacy_headings:
                    legacy = (*legacy_headings[line.strip()], number)
            self.line_questions[number] = {owner} if owner else None
            if owner:
                sections[owner].append(raw)
            if not line.lstrip().startswith("|"):
                table = None
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", cell) for cell in cells):
                continue
            first = cells[0] if cells else ""
            kind = ("formula" if first == "Formula ID" else
                    "algorithm" if first == "Algorithm ID" else
                    "preflight" if first == "小问" and len(cells) > 1 and cells[1] == "Formula Roles" else None)
            if kind:
                width = 7 if kind == "formula" and len(cells) > 1 and cells[1] == "Role" else {"formula": 9, "algorithm": 12, "preflight": 8}[kind]
                qcol = None if width == 7 else 0 if kind == "preflight" else 1
                table = (kind, width, qcol, number)
                if len(cells) < width:
                    self.issues.append(f"{kind} Trace header is missing project fields at line {number + 1}")
                else:
                    expected = TRACE_HEADERS[kind]
                    if width == 7:
                        expected = [expected[index] for index in (0, 2, 3, 4, 5, 6, 8)]
                    header = cells[:width]
                    if kind == "algorithm":
                        header[2] = "角色" if header[2] == "作用" else header[2]
                        header[9] = "代码锚点" if header[9] == "Python 锚点" else header[9]
                    if header != expected:
                        self.issues.append(f"{kind} Trace header must keep the ordered project fields at line {number + 1}")
                continue
            if table is None:
                if legacy and first.startswith({"formula": "F", "algorithm": "A", "preflight": "Q", "proposition": "P"}[legacy[0]]):
                    table = legacy
                else:
                    qcol = next((i for i, cell in enumerate(cells) if cell in {"小问", "对应小问", "范围"}), None)
                    if qcol is not None:
                        table = (None, len(cells), qcol, number)
                    continue
            kind, width, qcol, table_id = table
            if qcol is not None and len(cells) > qcol:
                declared = _declared_questions(cells[qcol])
                if declared:
                    self.line_questions[number] = declared
            if PROPOSITION_ID_PATTERN.fullmatch(first):
                self.line_propositions[number] = first
            if kind not in self.rows:
                continue
            local = kind == "formula" and width == 7
            if local and len(cells) >= 7:
                # The seven-column question table projects into the existing nine fields.
                cells = [cells[0], owner or "", *cells[1:6], "", cells[6], *cells[7:]]
            if _template_trace_row(kind, cells):
                continue
            self.rows[kind].append(_TraceRow(cells, owner, table_id, local=local))
        self.sections = {question: "".join(lines) for question, lines in sections.items()}

    def placeholder_text(self, scope: set[str] | None, proposition_refs: set[str]) -> str:
        if scope is None:
            return "".join(self.lines)
        known = set(self.sections)
        return "".join(line for number, line in enumerate(self.lines)
                       if not (self.line_questions[number]
                               and self.line_questions[number] <= known
                               and not self.line_questions[number] & scope
                               and self.line_propositions.get(number) not in proposition_refs))


def _trace_question_issues(row: _TraceRow, *, known: set[str], require_known: bool) -> list[str]:
    identifier, value = row.cells[:2]
    questions = _declared_questions(value)
    issues: list[str] = []
    if questions is None or ((known or require_known) and questions - known):
        issues.append(f"{identifier} references unknown question: {value}")
    if row.local and not row.owner:
        issues.append(f"{identifier} local Formula Trace requires a question section")
    if row.owner and questions and questions != {row.owner}:
        issues.append(f"{identifier} question ownership differs from enclosing {row.owner}: {value}")
    return issues


def _table_ids(section: str, pattern: re.Pattern[str]) -> list[str]:
    ids: list[str] = []
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        first = line.strip().strip("|").split("|", 1)[0].strip()
        if pattern.fullmatch(first):
            ids.append(first)
    return ids


def _validate_unique_ids(name: str, ids: list[str]) -> list[str]:
    return [f"duplicate {name} IDs: {sorted({item for item in ids if ids.count(item) > 1})}"] if len(ids) != len(set(ids)) else []


def _validate_v08_semantic_tables(text: str, *, mode: str, strict: bool) -> tuple[list[str], dict[str, set[str]]]:
    issues: list[str] = []
    sections = {
        "terminology": _section_between(text, "### Terminology Registry"),
        "numeric": _section_between(text, "### Numeric Profile"),
        "title": _section_between(text, "#### Title Claim Gate"),
        "fragments": _section_between(text, "### Paper Fragment Dependency Map"),
    }
    ids = {
        "terminology": set(_table_ids(sections["terminology"], TERM_ID_PATTERN)),
        "numeric": set(_table_ids(sections["numeric"], NUMERIC_ID_PATTERN)),
        "title": set(_table_ids(sections["title"], TITLE_CLAIM_ID_PATTERN)),
        "fragments": set(_table_ids(sections["fragments"], PAPER_FRAGMENT_ID_PATTERN)),
    }
    for name, section, pattern in (
        ("Terminology", sections["terminology"], TERM_ID_PATTERN),
        ("Numeric", sections["numeric"], NUMERIC_ID_PATTERN),
        ("Title Claim", sections["title"], TITLE_CLAIM_ID_PATTERN),
        ("Paper Fragment", sections["fragments"], PAPER_FRAGMENT_ID_PATTERN),
    ):
        issues.extend(_validate_unique_ids(name, _table_ids(section, pattern)))

    if strict:
        if "核心答案是否属于高精度评分项" not in text:
            issues.append("v0.8 framework must record whether core answers are high-precision scoring items")
        if mode == "full" and "Title Claim Gate" in text and "选定题目：" not in text:
            issues.append("full v0.8 framework must record the selected title before Title Claim Gate")
    return issues, ids


def _validate_formula_trace(
    facts: _FrameworkFacts, *, strict: bool, question_scope: set[str] | None,
) -> tuple[list[str], dict[str, list[str]]]:
    issues: list[str] = []
    by_id: dict[str, _TraceRow] = {}
    occurrences: dict[str, int] = {}
    for row in facts.rows["formula"]:
        cells = row.cells
        formula_id = cells[0]
        if not FORMULA_ID_PATTERN.fullmatch(formula_id):
            issues.append(f"Formula Trace ID must match F1, F2, ...: {formula_id}")
        if len(cells) < 9:
            issues.append(f"{formula_id} Formula Trace row must contain all nine project fields")
            continue
        issues.extend(_trace_question_issues(row, known=set(facts.sections), require_known=False))
        occurrences[formula_id] = occurrences.get(formula_id, 0) + 1
        previous = by_id.get(formula_id)
        if previous is not None:
            projection = (0, 2, 3, 4, 5, 6, 8)
            same_projection = all(" ".join(previous.cells[i].split()) == " ".join(cells[i].split())
                                  for i in projection)
            legacy_projection = (occurrences[formula_id] == 2
                                 and previous.local != row.local and previous.table != row.table
                                 and len(row.questions) == 1 and previous.questions == row.questions
                                 and same_projection)
            if not legacy_projection:
                issues.append(f"duplicate Formula Trace IDs: {formula_id}")
            elif previous.local:
                by_id[formula_id] = row  # Keep the nine-column code/evidence field.
        else:
            by_id[formula_id] = row
        if cells[2] and cells[2] not in FORMULA_ROLES:
            issues.append(f"{formula_id} Formula Trace role is not a registered core role: {cells[2]}")
        if cells[8] and cells[8] not in FORMULA_STATUSES:
            issues.append(f"{formula_id} Formula Trace status must be closed, gap or stale")
        if not row.relevant(question_scope):
            continue
        required_indexes = {
            1: "question", 2: "role", 3: "source", 5: "derivation", 6: "destination", 8: "status",
        }
        missing = [label for index, label in required_indexes.items() if not cells[index]]
        if missing:
            issues.append(f"{formula_id} Formula Trace missing required fields: {missing}")
        if strict and cells[8] == "closed" and not cells[2]:
            issues.append(f"{formula_id} closed Formula Trace requires an adjudicated Role")
    return issues, {identifier: row.cells for identifier, row in by_id.items()}


def _derive_question_proposition_state(state: Mapping[str, Any] | None, question: str) -> str | None:
    if not isinstance(state, Mapping):
        return None
    framework = state.get("paper_framework")
    if not isinstance(framework, Mapping):
        return None
    if "proposition_status" not in framework or "propositions" not in framework:
        return "missing"
    global_status = str(framework.get("proposition_status", ""))
    entries = framework.get("propositions")
    if global_status not in {"not_assessed", "planned", "current", "stale"} or not isinstance(entries, list):
        return "missing"
    relevant = [
        item for item in entries
        if isinstance(item, Mapping) and str(item.get("related_question", "")).strip() == question
    ]
    states = {str(item.get("status", "")).strip() for item in relevant}
    if "stale" in states:
        return "stale"
    if "current" in states:
        return "current"
    if "candidate" in states:
        return "planned" if global_status == "planned" else "candidate"
    if "removed" in states:
        return "removed"
    return "not_assessed"


def _parse_preflight_formula_roles(value: str) -> tuple[dict[str, str], list[str]]:
    parsed: dict[str, str] = {}
    errors: list[str] = []
    if not value.strip():
        return parsed, errors
    for raw in re.split(r"[;；]", value):
        token = raw.strip()
        if not token:
            continue
        match = re.fullmatch(r"(F[1-9][0-9]*)\s+([A-Za-z_]+)", token)
        if not match:
            errors.append(token)
            continue
        role = FORMULA_ROLE_ALIASES.get(match.group(2))
        if role is None:
            errors.append(token)
            continue
        parsed[match.group(1)] = role
    return parsed, errors


def _validate_writing_preflight(
    facts: _FrameworkFacts,
    *,
    formula_by_id: Mapping[str, list[str]],
    algorithm_by_id: Mapping[str, list[str]],
    state: Mapping[str, Any] | None,
    strict: bool,
    required: bool,
    question_scope: set[str] | None = None,
) -> list[str]:
    issues: list[str] = []
    heading_present = "### 逐问写作能力预检" in facts.headings or bool(facts.rows["preflight"])
    question_sections = facts.sections
    if required and strict and not heading_present:
        issues.append("v0.8 framework requires 逐问写作能力预检 before strict writing/review validation")
        return issues
    if not heading_present:
        return issues

    rows = facts.rows["preflight"]
    row_ids = [row.cells[0] for row in rows]
    if len(row_ids) != len(set(row_ids)):
        issues.append("duplicate Writing Capability Preflight question rows")
    by_question = {row.cells[0]: row.cells for row in rows}
    if strict and question_sections:
        required_questions = set(question_sections)
        if question_scope is not None:
            required_questions &= question_scope
        missing_rows = sorted(required_questions - set(by_question))
        if missing_rows:
            issues.append(f"missing Writing Capability Preflight rows for questions: {missing_rows}")

    formula_by_question: dict[str, dict[str, str]] = {}
    formula_questions = {row.cells[0]: row.associated_questions for row in facts.rows["formula"]}
    for formula_id, cells in formula_by_id.items():
        if len(cells) >= 9:
            for question in formula_questions.get(formula_id, ()):
                formula_by_question.setdefault(question, {})[formula_id] = cells[2]

    algorithm_by_question: dict[str, list[list[str]]] = {}
    algorithm_questions = {row.cells[0]: row.associated_questions for row in facts.rows["algorithm"]}
    for algorithm_id, cells in algorithm_by_id.items():
        if len(cells) >= 12:
            for question in algorithm_questions.get(algorithm_id, ()):
                algorithm_by_question.setdefault(question, []).append(cells)

    for row in rows:
        cells = row.cells
        question = cells[0]
        if not re.fullmatch(r"Q[1-9][0-9]*", question):
            issues.append(f"Writing Capability Preflight question must match Q1, Q2, ...: {question}")
        if len(cells) < 8:
            issues.append(f"{question} Writing Capability Preflight row must contain all eight project fields")
            continue
        if question_sections and question not in question_sections:
            issues.append(f"Writing Capability Preflight references unknown question: {question}")
        if row.owner and question != row.owner:
            issues.append(f"Writing Capability Preflight question {question} differs from enclosing {row.owner}")
        relevant = question_scope is None or question in question_scope or question not in question_sections
        summary_state, proposition_state, algorithm_state = cells[2], cells[3], cells[4]
        reasoning_state, preflight_status = cells[6], cells[7]
        if (summary_state or relevant) and summary_state not in PREFLIGHT_SUMMARY_STATES:
            issues.append(f"{question} Core Model Summary preflight state is invalid: {summary_state}")
        if (proposition_state or relevant) and proposition_state not in PREFLIGHT_PROPOSITION_STATES:
            issues.append(f"{question} Proposition / Proof preflight state is invalid: {proposition_state}")
        if (algorithm_state or relevant) and algorithm_state not in PREFLIGHT_ALGORITHM_STATES:
            issues.append(f"{question} Algorithm Presentation preflight state is invalid: {algorithm_state}")
        if (reasoning_state or relevant) and reasoning_state not in PREFLIGHT_REASONING_STATES:
            issues.append(f"{question} Full Reasoning preflight state is invalid: {reasoning_state}")
        if (preflight_status or relevant) and preflight_status not in PREFLIGHT_STATUSES:
            issues.append(f"{question} Preflight Status is invalid: {preflight_status}")

        declared_roles, role_errors = _parse_preflight_formula_roles(cells[1])
        if role_errors:
            issues.append(f"{question} Formula Roles contain invalid entries: {role_errors}")
        for formula_id in declared_roles:
            formula = formula_by_id.get(formula_id)
            if formula is None:
                issues.append(f"{question} Formula Roles reference missing Formula Trace: {formula_id}")
            elif question not in formula_questions.get(formula_id, set()):
                issues.append(f"{question} Formula Roles reference another question's Formula Trace: {formula_id}")
        if not relevant:
            continue
        expected_roles = formula_by_question.get(question, {})
        if declared_roles != expected_roles:
            issues.append(
                f"{question} Formula Roles do not match current Formula Trace: "
                f"declared={declared_roles}, expected={expected_roles}"
            )

        expected_proposition = _derive_question_proposition_state(state, question)
        if expected_proposition is not None and proposition_state != expected_proposition:
            issues.append(
                f"{question} Proposition / Proof preflight state ({proposition_state}) does not match "
                f"question-scoped project state ({expected_proposition})"
            )

        section = question_sections.get(question, "")
        summary_declared = _extract_scalar(section, "核心模型收束") if section else None
        if summary_declared and summary_declared != "required / inline / not_applicable" and summary_state != summary_declared:
            issues.append(
                f"{question} Core Model Summary preflight state {summary_state} does not match question state {summary_declared}"
            )
        algorithm_declared = _extract_scalar(section, "算法流程呈现") if section else None
        if algorithm_declared and algorithm_declared != ALGORITHM_TEMPLATE_PRESENTATION and algorithm_state != algorithm_declared:
            issues.append(
                f"{question} Algorithm Presentation preflight state {algorithm_state} does not match question state {algorithm_declared}"
            )

        if algorithm_state in {"stepwise", "pseudocode"}:
            matches = [
                trace for trace in algorithm_by_question.get(question, [])
                if trace[10] == algorithm_state and trace[11] == "current"
            ]
            if not matches:
                issues.append(
                    f"{question} preflight requires {algorithm_state} but no current matching Algorithm Trace exists"
                )

        unresolved = (
            summary_state == "missing"
            or proposition_state == "missing"
            or algorithm_state == "missing"
            or reasoning_state == "adjudicate"
        )
        if unresolved and preflight_status not in {"needs_adjudication", "review_required", "stale"}:
            issues.append(f"{question} unresolved preflight inputs cannot use status {preflight_status}")
        if proposition_state == "stale" and preflight_status not in {"review_required", "stale"}:
            issues.append(f"{question} stale Proposition / Proof cannot use preflight status {preflight_status}")
        if preflight_status == "current" and any(
            formula_cells[8] in {"gap", "stale"} for formula_id, formula_cells in formula_by_id.items()
            if len(formula_cells) >= 9 and question in formula_questions.get(formula_id, set())
        ):
            issues.append(f"{question} current preflight cannot consume gap/stale Formula Trace entries")
    return issues


def _validate_proposition_plan(
    text: str, *, strict: bool, question_scope: set[str] | None = None,
    known_questions: set[str] | None = None, proposition_refs: set[str] | None = None,
) -> tuple[list[str], int | None, set[str]]:
    issues: list[str] = []
    known_questions = known_questions or set()
    proposition_refs = proposition_refs or set()
    declared_count = _extract_int(text, "当前计划命题数")
    rows = _proposition_rows(text)
    row_ids = [item[0] for item in rows]
    unique_ids = set(row_ids)

    if declared_count is None:
        issues.append("framework must declare 当前计划命题数")
    elif declared_count < 0:
        issues.append("当前计划命题数 must be >= 0")

    invalid_ids = sorted({item for item in row_ids if not PROPOSITION_ID_PATTERN.fullmatch(item)})
    if invalid_ids:
        issues.append(f"proposition IDs must match P1, P2, ...: {invalid_ids}")
    if len(row_ids) != len(unique_ids):
        issues.append("duplicate proposition IDs in 命题与证明规划")
    if declared_count is not None and declared_count != len(unique_ids):
        issues.append(
            f"当前计划命题数 ({declared_count}) does not match proposition table rows ({len(unique_ids)})"
        )

    if declared_count is not None and declared_count > PROPOSITION_DEFAULT_BUDGET:
        issues.append(
            f"proposition count {declared_count} exceeds full-paper body limit "
            f"{PROPOSITION_DEFAULT_BUDGET}; over-budget explanation is not an exception"
        )

    for proposition_id, cells in rows:
        if len(cells) < 9:
            issues.append(f"{proposition_id} proposition row must contain all nine project fields")
            continue
        if strict and cells[8].lower() == "current":
            if cells[5] and cells[5] not in {"A", "B", "C"}:
                issues.append(f"{proposition_id} proof level must be A, B or C")
            questions = _declared_questions(cells[1])
            if (question_scope is not None and questions and questions <= known_questions
                    and not questions & question_scope and proposition_id not in proposition_refs):
                continue
            missing = [index + 1 for index, value in enumerate(cells[:9]) if not value]
            if missing:
                issues.append(f"{proposition_id} current proposition has empty project fields: {missing}")
            if not cells[5]:
                issues.append(f"{proposition_id} proof level must be A, B or C")
    return issues, declared_count, unique_ids


def _implementation_anchor_targets(anchor: str) -> list[tuple[str, str]]:
    return re.findall(r"([^\s`,;|]+\.(?:py|m))(?:[#:](\w+))?", anchor)


def _implementation_anchor_issues(
    anchor: str, subproblem: Mapping[str, Any], project_root: Path | None,
    *, project_backend: str | None = None,
) -> list[str]:
    modern = project_backend is not None or bool(subproblem.get("solver_execution"))
    if project_root is not None:
        modern |= any(STAGE_CODE.requires_bundle_binding(
            project_root, subproblem, stage, project_backend=project_backend,
        )
                      for stage in ("primary", "analysis"))
    if not modern:
        return []  # Historical free-text anchors keep their original read contract.
    allowed = {str(subproblem.get(field)) for field in ("code", "result_analysis_code") if subproblem.get(field)}
    matches = _implementation_anchor_targets(anchor)
    if not matches:
        return ["implementation anchor requires the current project-relative solver file"]
    issues: list[str] = []
    for raw, symbol in matches:
        if raw not in allowed:
            issues.append(f"implementation anchor does not identify current stage code: {raw}")
            continue
        if project_root is None:
            continue
        path = (project_root / raw).resolve()
        if not path.is_relative_to(project_root.resolve()) or not path.is_file():
            issues.append(f"implementation anchor file is missing or outside project: {raw}")
            continue
        source = path.read_text(encoding="utf-8")
        if symbol.isdecimal():
            if not 1 <= int(symbol) <= len(source.splitlines()):
                issues.append(f"implementation line anchor is outside file: {raw}:{symbol}")
        elif symbol:
            if path.suffix == ".py":
                try:
                    names = {node.name for node in ast.walk(ast.parse(source)) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
                except SyntaxError:
                    names = set()
            else:
                from matlab_code_checks import function_signature, statements, tokenize
                try:
                    names = {function_signature(row)[0] for row in statements(tokenize(source))
                             if row[0].kind == "identifier" and row[0].value == "function"}
                except ValueError:
                    names = set()
            if symbol not in names:
                issues.append(f"implementation function anchor is missing: {raw}#{symbol}")
        stage = "primary" if raw == subproblem.get("code") else "analysis"
        issues.extend(STAGE_CODE.validate_stage_binding(
            project_root, subproblem, stage,
            require_validated=False, project_backend=project_backend,
        ))
    return issues


def _validate_algorithm_trace(
    facts: _FrameworkFacts,
    *,
    state: Mapping[str, Any] | None,
    strict: bool,
    project_root: Path | None = None,
    question_scope: set[str] | None = None,
) -> tuple[list[str], dict[str, list[str]]]:
    issues: list[str] = []
    rows = facts.rows["algorithm"]
    row_ids = [row.cells[0] for row in rows]
    if len(row_ids) != len(set(row_ids)):
        issues.append("duplicate Algorithm Trace IDs")

    by_id: dict[str, list[str]] = {}
    question_bindings: dict[str, set[str]] = {}
    question_sections = facts.sections
    bindings = {
        question: (_extract_scalar(section, "关联 Algorithm ID") or "",
                   _extract_scalar(section, "代码实现锚点") or "")
        for question, section in question_sections.items()
    }
    state_subproblems = (state.get("subproblems", {}) or {}) if isinstance(state, Mapping) else {}
    project_backend = None
    if isinstance(state, Mapping):
        try:
            project_backend = STAGE_CODE.current_project_backend(state)
        except STAGE_CODE.StageCodeError as exc:
            issues.append(f"项目数值后端: {exc}")

    for row in rows:
        cells = row.cells
        algorithm_id = cells[0]
        if not ALGORITHM_ID_PATTERN.fullmatch(algorithm_id):
            issues.append(f"Algorithm Trace ID must match A1, A2, ...: {algorithm_id}")
        if len(cells) < 12:
            issues.append(f"{algorithm_id} Algorithm Trace row must contain all twelve project fields")
            continue
        by_id.setdefault(algorithm_id, cells)
        question_bindings.setdefault(algorithm_id, row.associated_questions)
        issues.extend(_trace_question_issues(row, known=set(question_sections), require_known=True))
        if cells[10] and cells[10] not in ALGORITHM_TRACE_MODES:
            issues.append(f"{algorithm_id} Algorithm Trace mode must be stepwise or pseudocode")
        if cells[11] and cells[11] not in ALGORITHM_TRACE_STATUSES:
            issues.append(f"{algorithm_id} Algorithm Trace status must be current or stale")
        shared = len(row.questions) > 1
        if shared and cells[9]:
            issues.append(f"{algorithm_id} shared Algorithm Trace uses each question's implementation code anchor")
        for question in row.questions:
            linked, local_anchor = bindings.get(question, ("", ""))
            if linked != algorithm_id:
                local_anchor = ""
            # Compare explicit files; free-text descriptions retain their legacy meaning.
            if not shared and cells[9] and local_anchor:
                row_files = {path for path, _ in _implementation_anchor_targets(cells[9])}
                local_files = {path for path, _ in _implementation_anchor_targets(local_anchor)}
                if row_files and local_files and row_files != local_files:
                    issues.append(f"{question} {algorithm_id} has conflicting implementation code anchors")
        if not row.relevant(question_scope):
            continue
        required_indexes = {
            1: "question",
            2: "role",
            3: "inputs/state",
            4: "core operations",
            7: "termination",
            8: "outputs",
            10: "presentation mode",
            11: "status",
        }
        missing = [label for index, label in required_indexes.items() if not cells[index]]
        if missing:
            issues.append(f"{algorithm_id} Algorithm Trace missing required fields: {missing}")
        for question in sorted(row.questions):
            if question_scope is not None and question not in question_scope:
                continue
            subproblem = state_subproblems.get(question, {}) if isinstance(state_subproblems, Mapping) else {}
            status = str(subproblem.get("status", "")) if isinstance(subproblem, Mapping) else ""
            if cells[11] != "current" or status not in SOLVED_STATUSES:
                continue
            linked, local_anchor = bindings.get(question, ("", ""))
            anchors = [cells[9]] if not shared and cells[9] else []
            if linked == algorithm_id and local_anchor:
                anchors.append(local_anchor)
            if not anchors:
                issues.append(f"{question} {algorithm_id} current solved Algorithm Trace requires an implementation code anchor")
            for anchor in dict.fromkeys(anchors):
                issues.extend(f"{question} {algorithm_id}: {issue}" for issue in _implementation_anchor_issues(
                    anchor, subproblem, project_root, project_backend=project_backend,
                ))

    for question, section in question_sections.items():
        presentation = _extract_scalar(section, "算法流程呈现")
        linked_algorithm = bindings[question][0]
        trace = by_id.get(linked_algorithm)
        if linked_algorithm:
            if not ALGORITHM_ID_PATTERN.fullmatch(linked_algorithm):
                issues.append(f"{question}.关联 Algorithm ID must match A1, A2, ...: {linked_algorithm}")
            elif trace is None:
                issues.append(f"{question} links missing Algorithm Trace: {linked_algorithm}")
            elif question not in question_bindings[linked_algorithm]:
                issues.append(f"{question} links {linked_algorithm}, but trace question is {trace[1] or 'empty'}")
        if presentation and presentation not in {*ALGORITHM_PRESENTATION_MODES, ALGORITHM_TEMPLATE_PRESENTATION}:
            issues.append(
                f"{question}.算法流程呈现 must resolve to one of not_needed/stepwise/pseudocode, got: {presentation}"
            )
        if (question_scope is not None and question not in question_scope) or presentation is None:
            continue
        if presentation == ALGORITHM_TEMPLATE_PRESENTATION:
            if strict:
                issues.append(f"{question}.算法流程呈现 is unresolved; choose not_needed, stepwise or pseudocode")
            continue
        if not presentation:
            issues.append(
                f"{question}.算法流程呈现 must resolve to one of not_needed/stepwise/pseudocode, got: {presentation}"
            )
        if presentation not in ALGORITHM_PRESENTATION_MODES:
            continue
        if presentation == "not_needed":
            if linked_algorithm:
                issues.append(f"{question} is not_needed but still links Algorithm ID {linked_algorithm}")
            continue
        if not linked_algorithm:
            issues.append(f"{question} uses {presentation} but has no 关联 Algorithm ID")
            continue
        if trace is None:
            continue
        if trace[10] != presentation:
            issues.append(
                f"{question} presentation mode {presentation} does not match {linked_algorithm} mode {trace[10] or 'empty'}"
            )
        if trace[11] != "current":
            issues.append(f"{question} links non-current Algorithm Trace {linked_algorithm}: {trace[11] or 'empty'}")
    return issues, by_id


def validate_framework_text(
    text: str,
    *,
    state: Mapping[str, Any] | None = None,
    strict: bool = False,
    mode: str | None = None,
    project_root: Path | None = None,
    question_scope: Iterable[str] | None = None,
) -> list[str]:
    issues: list[str] = []
    if state is not None:
        try:
            ARTIFACT_IDENTITY.validate_project_artifact_names(state, project_root=project_root)
        except ARTIFACT_IDENTITY.ArtifactIdentityError as exc:
            return [str(exc)]
    body_versions = re.findall(r"(?mi)^-[ \t]*框架版本[ \t]*[:：][ \t]*`?([^`\n]*?)`?[ \t]*$", text)
    for version in body_versions:
        if version.strip() != ARTIFACT_IDENTITY.CURRENT_FRAMEWORK_VERSION:
            issues.append(f"框架版本 must be {ARTIFACT_IDENTITY.CURRENT_FRAMEWORK_VERSION}; got {version.strip()!r}")
    if issues:
        return issues
    current_framework = state is not None or bool(body_versions)
    scoped = set(question_scope) if question_scope is not None else None
    try:
        _question_sections(text)
    except SemanticIdentityError as exc:
        return [str(exc)]
    try:
        resolved_mode = infer_mode(text, state, mode)
    except ValueError as exc:
        return [str(exc)]
    facts = _FrameworkFacts(text)
    issues.extend(facts.issues)
    proposition_refs: set[str] = set()
    if isinstance(state, Mapping):
        for question, subproblem in (state.get("subproblems", {}) or {}).items():
            if isinstance(subproblem, Mapping) and (scoped is None or question in scoped):
                proposition_refs.update(subproblem.get("proposition_refs", []) or [])

    headings = list(required_headings(resolved_mode))
    if current_framework:
        headings.extend(V08_HEADINGS)
        if resolved_mode == "full":
            headings.extend(V08_FULL_HEADINGS)
    for heading in headings:
        count = text.count(heading)
        if count == 0:
            issues.append(f"missing required heading for {resolved_mode}: {heading}")
        elif count > 1:
            issues.append(f"duplicate required heading: {heading}")

    cross_heading_count = sum(text.count(heading) for heading in CROSS_QUESTION_HEADING_ALIASES)
    if resolved_mode == "full":
        if cross_heading_count == 0:
            issues.append(
                "missing required full-framework cross-question heading: "
                + " or ".join(CROSS_QUESTION_HEADING_ALIASES)
            )
        elif cross_heading_count > 1:
            issues.append("full framework must contain exactly one cross-question synthesis heading")
    elif cross_heading_count > 1:
        issues.append("duplicate optional cross-question synthesis heading")

    if "只保留" not in text or ("当前有效" not in text and "current" not in text):
        issues.append("framework must state that only the current effective project state is retained")

    semantic_ids: dict[str, set[str]] = {"terminology": set(), "numeric": set(), "title": set(), "fragments": set()}
    if current_framework:
        semantic_issues, semantic_ids = _validate_v08_semantic_tables(text, mode=resolved_mode, strict=strict)
        issues.extend(semantic_issues)

    formula_issues, formula_by_id = _validate_formula_trace(facts, strict=strict, question_scope=scoped)
    issues.extend(formula_issues)

    proposition_ids: set[str] = set()
    declared_count: int | None = None
    if "### 命题与证明规划" in text:
        proposition_issues, declared_count, proposition_ids = _validate_proposition_plan(
            text, strict=strict, question_scope=scoped,
            known_questions=set(facts.sections), proposition_refs=proposition_refs,
        )
        issues.extend(proposition_issues)
    elif resolved_mode == "full":
        issues.append("full framework requires proposition planning section")

    algorithm_issues, algorithm_by_id = _validate_algorithm_trace(
        facts, state=state, strict=strict, project_root=project_root, question_scope=scoped,
    )
    issues.extend(algorithm_issues)
    issues.extend(_validate_writing_preflight(
        facts,
        formula_by_id=formula_by_id,
        algorithm_by_id=algorithm_by_id,
        state=state,
        strict=strict,
        required=current_framework, question_scope=scoped,
    ))

    if strict:
        scoped_text = facts.placeholder_text(scoped, proposition_refs)
        unresolved = sorted({token for token in scoped_text.split() if token.startswith("__") and token.endswith("__")})
        if unresolved:
            issues.append(f"unresolved framework placeholders: {unresolved}")

    if not isinstance(state, Mapping):
        return issues

    framework = state.get("paper_framework", {}) or {}
    state_mode = str(framework.get("mode", resolved_mode))
    if state_mode != resolved_mode:
        issues.append(f"paper_framework.mode ({state_mode}) does not match validated mode ({resolved_mode})")
    if framework.get("sync_status") != "current":
        issues.append("paper_framework.sync_status must be current; local stale is tracked by paper_fragments")
    expected_hash = framework.get("sha256")
    if expected_hash and expected_hash.lower() != sha256_text(text):
        issues.append("paper_framework.sha256 does not match 模型论文框架.md")

    state_ids: set[str] = set()
    if PROPOSITION_STATE_FIELDS.intersection(framework):
        entries = framework.get("propositions", []) or []
        state_ids = {
            str(item.get("id", "")) for item in entries
            if isinstance(item, Mapping) and str(item.get("id", "")).strip()
        }
        state_count = framework.get("proposition_count")
        if declared_count is not None and state_count is not None and state_count != declared_count:
            issues.append("paper_framework.proposition_count does not match 当前计划命题数")
        if isinstance(state_count, int) and state_count != len(entries):
            issues.append("paper_framework.proposition_count does not match propositions array length")
        unknown_state_ids = sorted(item for item in state_ids if not PROPOSITION_ID_PATTERN.fullmatch(item))
        if unknown_state_ids:
            issues.append(f"project-state proposition IDs must match P1, P2, ...: {unknown_state_ids}")
        if proposition_ids and state_ids != proposition_ids:
            issues.append("project-state proposition IDs do not match 模型论文框架.md")
        if not proposition_ids and state_ids and resolved_mode == "full":
            issues.append("project-state propositions exist but full framework has no proposition rows")

    if current_framework:
        state_map = {
            "terminology": {str(item.get("id", "")) for item in framework.get("terminology_registry", []) or [] if isinstance(item, Mapping)},
            "numeric": {str(item.get("id", "")) for item in framework.get("numeric_profile", []) or [] if isinstance(item, Mapping)},
            "title": {str(item.get("id", "")) for item in framework.get("title_claims", []) or [] if isinstance(item, Mapping)},
            "fragments": {str(item.get("id", "")) for item in framework.get("paper_fragments", []) or [] if isinstance(item, Mapping)},
        }
        for name, ids in state_map.items():
            ids.discard("")
            if semantic_ids[name] and ids != semantic_ids[name]:
                issues.append(f"project-state {name} IDs do not match 模型论文框架.md")

    for name, subproblem in (state.get("subproblems", {}) or {}).items():
        if not isinstance(subproblem, Mapping):
            continue
        refs = set(subproblem.get("proposition_refs", []) or [])
        unknown_refs = sorted(refs - state_ids)
        if refs and unknown_refs:
            issues.append(f"{name}.proposition_refs contain unknown IDs: {unknown_refs}")
        if scoped is not None and name not in scoped:
            continue
        issues.extend(COMPARISON.decision_issues(state, name, text))
        if COMPARISON.enabled(subproblem):
            try:
                comparison_result = COMPARISON.inspect_plan(
                    subproblem, question=str(name), specs=text)
                issues.extend(f"{name}: {item}" for item in comparison_result["issues"])
            except (ValueError, TypeError, KeyError) as exc:
                issues.append(f"{name}: malformed comparison specifications: {exc}")
        section = str(subproblem.get("framework_section", "")).strip()
        if not section:
            issues.append(f"{name}.framework_section is empty")
        elif section not in text:
            issues.append(f"{name}.framework_section is not present in 模型论文框架.md: {section}")
        status = str(subproblem.get("status", ""))
        summary_status = str(subproblem.get("result_summary_status", ""))
        anchor = str(subproblem.get("result_summary_anchor", "")).strip()
        if status in SOLVED_STATUSES:
            summary_pending = status in {"solved", "analyzed"} and subproblem.get("artifacts_stale") is True and summary_status == "stale"
            if not summary_pending and summary_status != "current":
                issues.append(f"{name}.result_summary_status must be current when status is {status}")
            if not summary_pending and not anchor:
                issues.append(f"{name}.result_summary_anchor is required when status is {status}")
            elif anchor and anchor not in text:
                issues.append(f"{name}.result_summary_anchor is not present in 模型论文框架.md: {anchor}")
        if subproblem.get("artifacts_stale") is True and summary_status == "current":
            issues.append(f"{name}.result_summary_status cannot be current while artifacts_stale is true")
    return issues


def validate_framework_file(
    framework_path: Path,
    *,
    state_path: Path | None = None,
    strict: bool = False,
    mode: str | None = None,
) -> list[str]:
    try:
        state = _read_state(state_path) if state_path and state_path.is_file() else None
        if not framework_path.is_file():
            return [f"framework file not found: {framework_path}"]
        return validate_framework_text(
            framework_path.read_text(encoding="utf-8"), state=state, strict=strict, mode=mode,
            project_root=framework_path.resolve().parent,
        )
    except (OSError, UnicodeError, yaml.YAMLError, ARTIFACT_IDENTITY.ArtifactIdentityError) as exc:
        return [str(exc)]


def framework_required_from_state(state: Mapping[str, Any]) -> bool:
    phase = str((state.get("project", {}) or {}).get("current_phase", ""))
    return phase in FRAMEWORK_REQUIRED_PHASES


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("framework", nargs="?", default="模型论文框架.md")
    parser.add_argument("--state", default="state/project_state.yaml")
    parser.add_argument("--mode", choices=sorted(VALID_MODES))
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    framework_path = Path(args.framework).resolve()
    state_path = Path(args.state).resolve()
    try:
        state = _read_state(state_path) if state_path.is_file() else None
        if state is not None:
            ARTIFACT_IDENTITY.validate_project_artifact_names(state, project_root=framework_path.parent)
        if state and not framework_path.is_file() and not framework_required_from_state(state):
            print("HSK model paper framework: NOT REQUIRED YET")
            return 0
        issues = (
            validate_framework_text(
                framework_path.read_text(encoding="utf-8"), state=state,
                strict=args.strict, mode=args.mode, project_root=framework_path.parent,
            ) if framework_path.is_file() else [f"framework file not found: {framework_path}"]
        )
    except (OSError, UnicodeError, yaml.YAMLError, ARTIFACT_IDENTITY.ArtifactIdentityError) as exc:
        issues = [str(exc)]
    if issues:
        print("HSK model paper framework: ISSUES FOUND")
        for issue in issues:
            print("-", issue)
        return 1
    print("HSK model paper framework: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
