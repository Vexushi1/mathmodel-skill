#!/usr/bin/env python3
"""Pure deterministic project-state transition engine.

The engine deliberately performs no project-file I/O. Callers load the authoritative
`core/state_transition_contract.yaml`, pass the parsed mapping here, and persist the
returned/mutated project state themselves.
"""
from __future__ import annotations

import re
from collections import defaultdict, deque
from collections.abc import Collection, Mapping, MutableMapping
from typing import Any

from artifact_identity import validate_identity_container_shapes

VALID_DEPENDENCY_KINDS = {"data", "parameter", "model", "result"}
_EVENT_SIGNAL = "*"
_CLAIM_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z")
_FRAGMENT_ID = re.compile(r"paper\.[A-Za-z0-9_.-]+\Z")
_QUESTION_ID = re.compile(r"Q[1-9][0-9]*\Z")


class DependencyShapeError(ValueError):
    """A malformed current question dependency, with its exact State field."""

    def __init__(self, field: str, detail: str) -> None:
        self.field = field
        super().__init__(f"{field}: {detail}")


def claim_fragment_stale_closure(
    fragments: list[Mapping[str, Any]], claim_ids: Collection[str], *, fragment_ids: Collection[str] = ()
) -> list[str]:
    """Return the bounded fragment closure of exact changed-claim references.

    Only ``claim:<id>`` and fragment-ID dependencies participate. Question
    dependency tokens belong to the separate question-level fragment closure.
    This helper neither mutates its inputs nor writes project state.
    """
    if not isinstance(fragments, list) or len(fragments) > 512:
        raise ValueError("paper fragments must be a list of at most 512 entries")
    if isinstance(claim_ids, (str, bytes)) or not isinstance(claim_ids, Collection):
        raise ValueError("claim IDs must be a collection of identifiers")
    changed = set()
    for claim_id in claim_ids:
        if not isinstance(claim_id, str) or not _CLAIM_ID.fullmatch(claim_id):
            raise ValueError(f"malformed claim ID: {claim_id!r}")
        changed.add(claim_id)

    by_id: dict[str, Mapping[str, Any]] = {}
    for index, fragment in enumerate(fragments):
        if not isinstance(fragment, Mapping):
            raise ValueError(f"paper fragment at index {index} must be a mapping")
        fragment_id = fragment.get("id")
        if not isinstance(fragment_id, str) or not _FRAGMENT_ID.fullmatch(fragment_id):
            raise ValueError(f"malformed paper fragment ID at index {index}: {fragment_id!r}")
        if fragment_id in by_id:
            raise ValueError(f"duplicate paper fragment ID: {fragment_id}")
        by_id[fragment_id] = fragment
    if isinstance(fragment_ids, (str, bytes)) or not isinstance(fragment_ids, Collection):
        raise ValueError("fragment IDs must be a collection of identifiers")
    if any(not isinstance(identifier, str) or identifier not in by_id for identifier in fragment_ids):
        raise ValueError("explicit stale fragment anchor must identify an existing fragment")

    dependents: dict[str, set[str]] = defaultdict(set)
    seeds: set[str] = set(fragment_ids)
    edge_count = 0
    for fragment_id, fragment in by_id.items():
        dependencies = fragment.get("depends_on")
        if not isinstance(dependencies, list):
            raise ValueError(f"{fragment_id}.depends_on must be a list")
        edge_count += len(dependencies)
        if edge_count > 2048:
            raise ValueError("paper fragment dependency edge budget exceeded (2048)")
        seen: set[str] = set()
        for dependency in dependencies:
            if not isinstance(dependency, str) or not dependency or dependency != dependency.strip():
                raise ValueError(f"{fragment_id}.depends_on has malformed reference: {dependency!r}")
            if dependency in seen:
                raise ValueError(f"{fragment_id}.depends_on has duplicate reference: {dependency}")
            seen.add(dependency)
            if dependency.startswith("claim:"):
                claim_id = dependency[6:]
                if not _CLAIM_ID.fullmatch(claim_id):
                    raise ValueError(f"{fragment_id}.depends_on has malformed claim reference: {dependency}")
                if claim_id in changed:
                    seeds.add(fragment_id)
            elif dependency.startswith("paper."):
                if not _FRAGMENT_ID.fullmatch(dependency) or dependency not in by_id:
                    raise ValueError(f"{fragment_id}.depends_on has unknown paper fragment: {dependency}")
                dependents[dependency].add(fragment_id)

    affected = set(seeds)
    queue = deque(sorted(seeds))
    while queue:
        for dependent in sorted(dependents[queue.popleft()]):
            if dependent not in affected:
                affected.add(dependent)
                queue.append(dependent)
    return sorted(affected)


def mark_claim_fragments_stale(state: MutableMapping[str, Any], question: str, fragment_ids: Collection[str]) -> list[str]:
    """Apply an already computed exact closure without invalidating numerical artifacts."""
    if not fragment_ids:
        return []
    framework = state.get("paper_framework") or {}
    fragments = framework.get("paper_fragments", [])
    selected = set(fragment_ids)
    changed = []
    for row in fragments:
        if row.get("id") in selected and row.get("status") == "current":
            row["status"] = "stale"
            changed.append(row["id"])
    return sorted(changed)


def mark_paper_fragments_stale(framework: dict[str, Any], stale_questions: set[str]) -> list[str]:
    """Mark the existing question and fragment dependency closure in place."""
    fragments = framework.get("paper_fragments", []) or []
    by_id = {
        str(item.get("id")): item
        for item in fragments
        if isinstance(item, dict) and str(item.get("id", "")).strip()
    }
    stale_ids: set[str] = set()
    for fragment_id, fragment in by_id.items():
        scope = str(fragment.get("scope", ""))
        dependencies = [str(item) for item in fragment.get("depends_on", []) or []]
        if scope in stale_questions or any(
            dependency == question or dependency.startswith(f"{question}.")
            or dependency.startswith(f"{question}:")
            for dependency in dependencies
            for question in stale_questions
        ):
            stale_ids.add(fragment_id)

    changed = True
    while changed:
        changed = False
        for fragment_id, fragment in by_id.items():
            if fragment_id in stale_ids:
                continue
            dependencies = {str(item) for item in fragment.get("depends_on", []) or []}
            if dependencies & stale_ids:
                stale_ids.add(fragment_id)
                changed = True

    for fragment_id in stale_ids:
        by_id[fragment_id]["status"] = "stale"
    return sorted(stale_ids)


def dependency_edges(subproblems: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Validate the whole raw question graph and return deterministic typed edges."""
    if not isinstance(subproblems, Mapping):
        raise DependencyShapeError("subproblems", "must be a mapping")
    for question in subproblems:
        if not isinstance(question, str) or not _QUESTION_ID.fullmatch(question):
            raise DependencyShapeError("subproblems", "question keys must match Q1, Q2, ...")
    rows: list[dict[str, Any]] = []
    for target in sorted(subproblems):
        scope = f"subproblems.{target}"
        entry = subproblems[target]
        if not isinstance(entry, Mapping):
            raise DependencyShapeError(scope, "must be a mapping")
        dependencies = entry.get("depends_on", [])
        if not isinstance(dependencies, list):
            raise DependencyShapeError(f"{scope}.depends_on", "must be a list")
        for index, raw in enumerate(dependencies):
            field = f"{scope}.depends_on[{index}]"
            if not isinstance(raw, Mapping):
                raise DependencyShapeError(field, "must be a mapping with question and kind")
            unknown = set(raw) - {"question", "kind", "note"}
            if unknown:
                raise DependencyShapeError(field, f"has unknown fields {sorted(unknown, key=str)!r}")
            source = raw.get("question")
            if not isinstance(source, str) or not _QUESTION_ID.fullmatch(source):
                raise DependencyShapeError(f"{field}.question", "must match Q1, Q2, ...")
            kind = raw.get("kind")
            if not isinstance(kind, str) or kind not in VALID_DEPENDENCY_KINDS:
                raise DependencyShapeError(f"{field}.kind", "must be data, parameter, model or result")
            if "note" in raw and not isinstance(raw["note"], str):
                raise DependencyShapeError(f"{field}.note", "must be a string")
            rows.append(
                {
                    "source": source,
                    "target": target,
                    "kind": kind,
                    "declared_kind": kind,
                    "legacy": False,
                }
            )
    return sorted(
        rows,
        key=lambda row: (
            str(row["source"]),
            str(row["target"]),
            str(row["kind"]),
            str(row.get("declared_kind") or ""),
        ),
    )


def _canonical_cycle(nodes: list[str]) -> tuple[str, ...]:
    """Canonicalize a directed closed cycle by rotation only."""
    body = nodes[:-1]
    if not body:
        return tuple(nodes)
    rotations = [tuple(body[index:] + body[:index]) for index in range(len(body))]
    best = min(rotations)
    return (*best, best[0])


def dependency_cycles(subproblems: Mapping[str, Any]) -> list[str]:
    """Report dependency cycles deterministically without rejecting or looping."""
    edges = dependency_edges(subproblems)
    adjacency: dict[str, list[str]] = defaultdict(list)
    known = set(subproblems)
    for edge in edges:
        source = str(edge["source"])
        target = str(edge["target"])
        if source in known and target in known and target not in adjacency[source]:
            adjacency[source].append(target)
    for source in adjacency:
        adjacency[source].sort()

    visited: set[str] = set()
    active: list[str] = []
    active_set: set[str] = set()
    found: set[tuple[str, ...]] = set()

    def visit(node: str) -> None:
        visited.add(node)
        active.append(node)
        active_set.add(node)
        for target in adjacency.get(node, []):
            if target not in visited:
                visit(target)
            elif target in active_set:
                start = active.index(target)
                found.add(_canonical_cycle([*active[start:], target]))
        active.pop()
        active_set.remove(node)

    for node in sorted(known):
        if node not in visited:
            visit(node)
    return [" -> ".join(cycle) for cycle in sorted(found)]


def _profile(contract: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    profiles = contract.get("profiles", {}) or {}
    value = profiles.get(name, {}) if isinstance(profiles, Mapping) else {}
    if not isinstance(value, Mapping):
        raise ValueError(f"state transition profile {name!r} is not a mapping")
    return value


def _event_spec(contract: Mapping[str, Any], event: str) -> Mapping[str, Any]:
    events = contract.get("transition_events", {}) or {}
    value = events.get(event) if isinstance(events, Mapping) else None
    if not isinstance(value, Mapping):
        raise ValueError(f"unknown state transition event: {event}")
    return value


def _dependency_rule(contract: Mapping[str, Any], kind: str) -> Mapping[str, Any]:
    rules = contract.get("dependency_rules", {}) or {}
    value = rules.get(kind) if isinstance(rules, Mapping) else None
    if not isinstance(value, Mapping):
        raise ValueError(f"missing dependency transition rule for {kind!r}")
    return value


def _ordered_values(contract: Mapping[str, Any], field: str) -> list[str]:
    rewind = contract.get("lifecycle_rewind", {}) or {}
    values = rewind.get(field, []) if isinstance(rewind, Mapping) else []
    if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
        raise ValueError(f"state transition lifecycle_rewind.{field} must be a string list")
    return values


def _cap_status(
    entry: MutableMapping[str, Any], *, cap: str | None, contract: Mapping[str, Any]
) -> dict[str, Any]:
    """Rewind status to ``cap`` without ever advancing an earlier lifecycle."""
    if not cap:
        return {}
    order = _ordered_values(contract, "status_order")
    current = entry.get("status")
    if cap not in order or current not in order:
        raise ValueError(f"cannot apply lifecycle status cap {cap!r} to {current!r}")
    if order.index(str(current)) > order.index(cap):
        entry["status"] = cap
    return {"status": entry["status"]}


def _apply_project_restart(
    state: MutableMapping[str, Any], *, phase: str | None, condition: str,
    contract: Mapping[str, Any],
) -> dict[str, Any]:
    """Rewind project phase and next gate while preserving an earlier boundary."""
    if not phase:
        return {}
    order = _ordered_values(contract, "project_phase_order")
    project = state.get("project")
    if not isinstance(project, MutableMapping):
        raise ValueError("project state project must be a mutable mapping")
    current = project.get("current_phase")
    if phase not in order or current not in order:
        raise ValueError(f"cannot apply project phase restart {phase!r} to {current!r}")
    if order.index(str(current)) < order.index(phase):
        return {}
    rewind = contract.get("lifecycle_rewind", {}) or {}
    conditions = rewind.get("restart_conditions", {}) if isinstance(rewind, Mapping) else {}
    if isinstance(conditions, Mapping):
        condition = str(conditions.get(phase, condition))
    project["current_phase"] = phase
    gate = state.get("next_gate")
    if not isinstance(gate, MutableMapping):
        gate = {}
        state["next_gate"] = gate
    gate["module"] = phase
    gate["condition"] = condition
    return {"current_phase": phase, "next_gate": dict(gate)}


def _apply_profile(
    entry: MutableMapping[str, Any],
    *,
    profile_name: str,
    contract: Mapping[str, Any],
) -> tuple[list[str], dict[str, Any]]:
    profile = _profile(contract, profile_name)
    layer_set = {str(item) for item in profile.get("stale_layers", []) or []}
    if "matlab_script" in layer_set and entry.get("plot_script"):
        # Python uses its current Figure layer; MATLAB keeps matlab_script.
        layer_set.remove("matlab_script")
        layer_set.add("plot_script")
    stale_layers = sorted(layer_set)
    if stale_layers:
        previous = set(entry.get("stale_layers", []) or [])
        entry["stale_layers"] = sorted(previous | set(stale_layers))
        entry["artifacts_stale"] = True

    updates: dict[str, Any] = {}
    for field in profile.get("clear", []) or []:
        if str(field) in entry:
            entry.pop(str(field))
            updates[str(field)] = None
    for field, value in (profile.get("set", {}) or {}).items():
        field = str(field)
        if (field in {"result_analysis_status", "analysis_execution_status"}
                and entry.get(field) == "redo_required" and value == "pending"):
            updates[field] = "redo_required"
            continue
        if entry.get(field) != value:
            entry[field] = value
        updates[field] = entry.get(field)
    for field, value in (profile.get("set_if_present", {}) or {}).items():
        field = str(field)
        if field in entry:
            if (field in {"result_analysis_status", "analysis_execution_status"}
                    and entry.get(field) == "redo_required" and value == "pending"):
                updates[field] = "redo_required"
                continue
            if entry.get(field) != value:
                entry[field] = value
            updates[field] = entry.get(field)
    # Nested structural bindings are lifecycle evidence, not a second stale graph.
    selections = entry.get("solver_execution")
    for stage, fields in (profile.get("invalidate_conformance", {}) or {}).items():
        slot = selections.get(stage) if isinstance(selections, MutableMapping) else None
        if not isinstance(slot, MutableMapping):
            continue
        for field in fields:
            binding = slot.get(field)
            if isinstance(binding, MutableMapping):
                binding["applicability"] = "stale"
                updates[f"solver_execution.{stage}.{field}.applicability"] = "stale"
    return stale_layers, updates


def apply_local_event(
    entry: MutableMapping[str, Any],
    event: str,
    contract: Mapping[str, Any],
    *,
    context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply only an event's own-question profile to one subproblem entry."""
    validate_identity_container_shapes(entry, scope="subproblem")
    spec = _event_spec(contract, event)
    if spec.get("restart_phase"):
        raise ValueError(f"event {event!r} requires apply_transition for atomic project restart")
    profile_name = str(spec.get("own_profile", "")).strip()
    if not profile_name:
        raise ValueError(f"event {event!r} has no own_profile")
    stale_layers, updates = _apply_profile(entry, profile_name=profile_name, contract=contract)
    updates.update(_cap_status(entry, cap=spec.get("own_status_cap"), contract=contract))
    emitted = _event_impacts(spec, context or {})
    return {
        "profile": profile_name,
        "stale_layers": stale_layers,
        "status_updates": updates,
        "emitted_impacts": sorted(emitted),
    }


def _event_impacts(spec: Mapping[str, Any], context: Mapping[str, Any]) -> set[str]:
    impacts = {str(item) for item in spec.get("emitted_impacts", []) or []}
    categories = {str(item) for item in context.get("semantic_change_categories", []) or []}
    category_impacts = spec.get("category_impacts", {}) or {}
    if isinstance(category_impacts, Mapping):
        for category in sorted(categories):
            impacts.update(str(item) for item in category_impacts.get(category, []) or [])
    return impacts


def apply_transition(
    state: MutableMapping[str, Any],
    *,
    event: str,
    source_question: str,
    contract: Mapping[str, Any],
    context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply one event plus typed downstream propagation in place and return evidence."""
    subproblems = state.get("subproblems", {})
    edges = dependency_edges(subproblems)
    if not isinstance(subproblems, MutableMapping):
        raise ValueError("project state subproblems must be a mutable mapping")
    for question, entry in subproblems.items():
        validate_identity_container_shapes(entry, scope=f"subproblems.{question}")
    source_question = str(source_question)
    source_entry = subproblems.get(source_question)
    if not isinstance(source_entry, MutableMapping):
        raise ValueError(f"source question {source_question!r} is not present as a mutable mapping")

    spec = _event_spec(contract, event)
    profile_name = str(spec.get("own_profile", "")).strip()
    if not profile_name:
        raise ValueError(f"event {event!r} has no own_profile")
    if spec.get("restart_phase"):
        status_order = _ordered_values(contract, "status_order")
        phase_order = _ordered_values(contract, "project_phase_order")
        if source_entry.get("status") not in status_order:
            raise ValueError(f"cannot apply lifecycle status cap to {source_entry.get('status')!r}")
        project = state.get("project", {}) or {}
        if not isinstance(project, Mapping) or project.get("current_phase") not in phase_order:
            raise ValueError("cannot apply structured rejection without a valid project.current_phase")
        stale_layers, updates = _apply_profile(
            source_entry, profile_name=profile_name, contract=contract,
        )
        updates.update(_cap_status(
            source_entry, cap=spec.get("own_status_cap"), contract=contract,
        ))
        local = {
            "profile": profile_name,
            "stale_layers": stale_layers,
            "status_updates": updates,
            "emitted_impacts": sorted(_event_impacts(spec, context or {})),
        }
    else:
        local = apply_local_event(source_entry, event, contract, context=context)
    project_updates = _apply_project_restart(
        state,
        phase=spec.get("restart_phase"),
        condition=str(spec.get("restart_condition", f"Resolve state transition event {event}.")),
        contract=contract,
    )
    transitions: list[dict[str, Any]] = [
        {
            "question": source_question,
            "scope": "own",
            "source": source_question,
            "dependency_kind": None,
            "profile": local["profile"],
            "stale_layers": local["stale_layers"],
            "status_updates": local["status_updates"],
            "emitted_impacts": local["emitted_impacts"],
            "reason": f"direct event {event}",
        }
    ]
    affected = {source_question}

    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for edge in edges:
        by_source[str(edge["source"])].append(edge)

    queue: deque[tuple[str, str]] = deque()
    initial_impacts = set(local["emitted_impacts"])
    for signal in sorted({*initial_impacts, _EVENT_SIGNAL}):
        queue.append((source_question, signal))
    visited_signals: set[tuple[str, str]] = set()
    applied_edges: set[tuple[str, str, str]] = set()

    while queue:
        current_question, signal = queue.popleft()
        signal_key = (current_question, signal)
        if signal_key in visited_signals:
            continue
        visited_signals.add(signal_key)
        for edge in by_source.get(current_question, []):
            kind = str(edge["kind"])
            rule = _dependency_rule(contract, kind)
            trigger_impacts = {str(item) for item in rule.get("trigger_impacts", []) or []}
            triggers = signal == _EVENT_SIGNAL if _EVENT_SIGNAL in trigger_impacts else signal in trigger_impacts
            if not triggers:
                continue
            edge_key = (str(edge["source"]), str(edge["target"]), kind)
            if edge_key in applied_edges:
                continue
            applied_edges.add(edge_key)
            target = str(edge["target"])
            target_entry = subproblems.get(target)
            if not isinstance(target_entry, MutableMapping):
                continue
            profile_name = str(rule.get("target_profile", "")).strip()
            stale_layers, updates = _apply_profile(
                target_entry, profile_name=profile_name, contract=contract
            )
            status_caps = spec.get("dependency_status_caps", {}) or {}
            if not isinstance(status_caps, Mapping):
                raise ValueError(f"event {event!r} dependency_status_caps must be a mapping")
            updates.update(_cap_status(
                target_entry, cap=status_caps.get(kind), contract=contract,
            ))
            for field in spec.get("dependency_clear", []) or []:
                field = str(field)
                if field in target_entry:
                    target_entry.pop(field)
                    updates[field] = None
            restart_phases = spec.get("dependency_restart_phases", {}) or {}
            if not isinstance(restart_phases, Mapping):
                raise ValueError(f"event {event!r} dependency_restart_phases must be a mapping")
            restarted = _apply_project_restart(
                state,
                phase=restart_phases.get(kind),
                condition=str(spec.get("restart_condition", f"Resolve state transition event {event}.")),
                contract=contract,
            )
            if restarted:
                project_updates = restarted
            emitted = sorted({str(item) for item in rule.get("emitted_impacts", []) or []})
            reason = str(rule.get("reason", "typed dependency invalidation"))
            transitions.append(
                {
                    "question": target,
                    "scope": "downstream",
                    "source": current_question,
                    "dependency_kind": kind,
                    "profile": profile_name,
                    "stale_layers": stale_layers,
                    "status_updates": updates,
                    "emitted_impacts": emitted,
                    "reason": reason,
                }
            )
            affected.add(target)
            for next_signal in sorted({*emitted, _EVENT_SIGNAL}):
                queue.append((target, next_signal))

    if project_updates:
        project = state.get("project", {}) or {}
        gate = state.get("next_gate", {}) or {}
        project_updates = {
            "current_phase": project.get("current_phase"),
            "next_gate": dict(gate) if isinstance(gate, Mapping) else gate,
        }
    return {
        "event": event,
        "source": source_question,
        "affected_questions": sorted(affected),
        "transitions": transitions,
        "dependency_cycles": dependency_cycles(subproblems),
        "project_updates": project_updates,
    }


def apply_preprocessing_change(state, contract, reason):
    """Invalidate direct workbook readers and follow their typed downstream edges."""
    from stage_inputs import independent_primary

    reports = []
    affected = set()
    for key, entry in (state.get("subproblems") or {}).items():
        if independent_primary(entry, state):
            continue
        report = apply_transition(state, event="preprocessing_changed", source_question=key, contract=contract)
        direct = report["transitions"][0]
        direct.update(source="project.preprocessing", dependency_kind="data", reason=reason)
        if "proposition_refs" in entry:
            entry.pop("proposition_refs")
            direct["status_updates"]["proposition_refs"] = None
        reports.append(report)
        affected.update(report["affected_questions"])
    mark_paper_fragments_stale(state.get("paper_framework") or {}, affected)
    return reports


def merge_transition_reports(reports: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Combine multiple source-event reports without losing per-edge provenance."""
    affected: set[str] = set()
    cycles: set[str] = set()
    transitions: list[dict[str, Any]] = []
    project_updates: dict[str, Any] = {}
    for report in reports:
        affected.update(str(item) for item in report.get("affected_questions", []) or [])
        cycles.update(str(item) for item in report.get("dependency_cycles", []) or [])
        transitions.extend(dict(item) for item in report.get("transitions", []) or [])
        if report.get("project_updates"):
            project_updates = dict(report["project_updates"])
    return {
        "affected_questions": sorted(affected),
        "dependency_cycles": sorted(cycles),
        "transitions": transitions,
        "project_updates": project_updates,
    }
