#!/usr/bin/env python3
"""G1A: same-driver v10.27.0 vs candidate characterization; never a project gate."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path
from time import perf_counter
from typing import Any

import yaml


BASELINE = "5b7828ec0ae41dc97c095cd62d43f889596bd646"
SCHEMA = 1
CASE_KEYS = {"id", "request", "intents", "competition", "objective", "solver_backend"}
BEHAVIOR_KEYS = (
    "intents", "modules", "load_order", "delivery_scope", "pause_state",
    "formal_delivery", "terminal_outputs", "pre_delivery_gates",
    "missing_inputs", "missing_prerequisites", "task_code_execution_allowed",
    "pause_for_model_approval", "pause_for_user_execution",
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_cases(path: Path) -> list[dict[str, Any]]:
    value = yaml.safe_load(path.read_bytes())
    if not isinstance(value, dict) or value.get("schema_version") != SCHEMA:
        raise ValueError("unsupported G1A case schema")
    if set(value) != {"schema_version", "cases"}:
        raise ValueError("unexpected G1A case corpus fields")
    cases = value["cases"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("G1A case corpus must be nonempty")
    ids = []
    for row in cases:
        if not isinstance(row, dict) or not set(row) <= CASE_KEYS:
            raise ValueError("invalid G1A case fields")
        if not isinstance(row.get("id"), str) or not row["id"]:
            raise ValueError("G1A case ID must be a nonempty string")
        ids.append(row["id"])
        intents = row.get("intents", [])
        if not isinstance(intents, list) or any(not isinstance(x, str) or not x for x in intents):
            raise ValueError("G1A intents must be a list of names")
        if not intents and not row.get("request"):
            raise ValueError("G1A case must provide a request or explicit intent")
        for key in ("request", "competition", "objective", "solver_backend"):
            if key in row and not isinstance(row[key], str):
                raise ValueError("G1A case optional values must be text")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate G1A case IDs")
    return cases


def git_head(root: Path) -> str:
    p = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                       capture_output=True, text=True, check=True)
    return p.stdout.strip()


def source_rows(rows: Any) -> list[dict[str, Any]]:
    if not isinstance(rows, list):
        return []
    return [
        {key: row.get(key) for key in ("path", "ranges", "selectors", "when", "resolution", "origin")}
        for row in rows if isinstance(row, dict)
    ]


def projection(plan: dict[str, Any]) -> dict[str, Any]:
    assurance = plan.get("assurance") or {}
    reading = plan.get("reading_plan") or {}
    intent = assurance.get("intent_resolution") or {}
    runtime = plan.get("runtime_plan") or {}
    writing = runtime.get("writing_runtime") or {}
    return {
        **{key: plan.get(key) for key in BEHAVIOR_KEYS},
        "assurance_status": assurance.get("status"),
        "selected_intents": intent.get("selected_intents"),
        "intent_ambiguity": intent.get("ambiguity"),
        "intent_mode": intent.get("mode"),
        "reading_profile": reading.get("profile"),
        "reading_status": reading.get("status"),
        "reading_reasons": reading.get("reasons"),
        "read_now": source_rows(reading.get("read_now")),
        "conditional": source_rows(reading.get("conditional")),
        "tool_interfaces": [
            {key: item.get(key) for key in ("name", "path", "command", "delivery_scope", "read_only")}
            for item in reading.get("tool_interfaces", []) if isinstance(item, dict)
        ],
        "writing_mode": writing.get("mode"),
        "writing_stage_ids": [
            item.get("id") for item in writing.get("authoring_sequence", []) if isinstance(item, dict)
        ],
        "solver_selection": runtime.get("solver_backend"),
    }


def measure_one(root: Path, case: dict[str, Any]) -> dict[str, Any]:
    command = [sys.executable, str(root / "scripts" / "resolve_runtime.py"), *case.get("intents", [])]
    for key, option in (("request", "--request"), ("competition", "--competition"),
                        ("objective", "--objective"), ("solver_backend", "--solver-backend")):
        if key in case:
            command.extend((option, case[key]))
    started = perf_counter()
    p = subprocess.run(command, cwd=root, capture_output=True, text=True,
                       encoding="utf-8", timeout=120)
    elapsed = perf_counter() - started
    if p.returncode:
        raise RuntimeError(f"G1A case {case['id']} failed ({p.returncode}): {p.stderr[-1500:]}")
    plan = yaml.safe_load(p.stdout)
    if not isinstance(plan, dict):
        raise ValueError("resolver did not return a plan")
    evidence = (plan.get("assurance") or {}).get("authority_fingerprint") or {}
    metrics = (plan.get("reading_plan") or {}).get("metrics") or {}
    return {
        "id": case["id"],
        "behavior": projection(plan),
        **({"paper_template": plan["paper_template"]} if "paper_template" in plan else {}),
        "read_source_sha256": {
            group: [row.get("sha256") for row in (plan.get("reading_plan") or {}).get(group, [])]
            for group in ("read_now", "conditional")
        },
        "source_identity": {
            "authority_sha256": evidence.get("sha256"),
            "sources": evidence.get("sources"),
            "skill_version": plan.get("version"),
        },
        "measurement": {
            "resolver_wall_seconds": elapsed,
            "resolver_stdout_bytes": len(p.stdout.encode("utf-8")),
            "planned_skill_read_bytes": metrics.get("planned_skill_read_bytes"),
            "planned_project_read_bytes": metrics.get("planned_project_read_bytes"),
            "actual_returned_read_bytes": None,
            "actual_read_tokens": None,
            "interpretation": "subprocess plan characterization, not source consumption or task latency",
        },
    }


def collect(root: Path, corpus: Path, driver: Path | None = None) -> dict[str, Any]:
    root = root.resolve(strict=True)
    corpus = corpus.resolve(strict=True)
    driver = (driver or Path(__file__)).resolve(strict=True)
    cases = load_cases(corpus)
    before = git_head(root)
    rows = [measure_one(root, row) for row in cases]
    if git_head(root) != before:
        raise RuntimeError("repository commit changed during G1A measurement")
    return {
        "schema_version": SCHEMA, "method": "same_driver_nonregression_characterization",
        "source_commit": before, "driver_sha256": digest(driver.read_bytes()),
        "cases_sha256": digest(corpus.read_bytes()),
        "python_version": platform.python_version(), "platform": platform.platform(),
        "cases": rows,
    }


def differences(a: Any, b: Any, prefix: str = "", *, strict: bool = False) -> list[dict[str, Any]]:
    if isinstance(a, dict) and isinstance(b, dict):
        result: list[dict[str, Any]] = []
        for key in sorted(set(a) | set(b)):
            location = f"{prefix}.{key}" if prefix else key
            if strict and (key not in a or key not in b):
                result.append({"path": location, "before_present": key in a, "after_present": key in b,
                               "before": a.get(key), "after": b.get(key)})
            else:
                result.extend(differences(a.get(key), b.get(key), location, strict=strict))
        return result
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        result = []
        for index, (left, right) in enumerate(zip(a, b)):
            result.extend(differences(left, right, f"{prefix}[{index}]", strict=strict))
        return result
    equal = a == b and (not strict or type(a) is type(b))
    return [] if equal else [{"path": prefix, "before": a, "after": b}]


def approved_changes(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA:
        raise ValueError("unsupported approval manifest")
    rows = data.get("approved_behavior_deltas")
    if not isinstance(rows, list):
        raise ValueError("approved_behavior_deltas must be an array")
    seen = set()
    for row in rows:
        required = {"case_id", "path", "before", "after", "reason", "authorization", "test_id"}
        if not isinstance(row, dict) or set(row) != required:
            raise ValueError("approval must specify exact delta and provenance")
        key = (row["case_id"], row["path"])
        if key in seen or not all(isinstance(row[x], str) and row[x].strip()
                                  for x in ("case_id", "path", "reason", "authorization", "test_id")):
            raise ValueError("duplicate or incomplete approval")
        if "*" in row["path"] or row["path"].startswith("source_identity"):
            raise ValueError("wildcard/source identity approval is not a behavior delta")
        seen.add(key)
    return rows


def approved_source_span_migrations(path: Path | None, *, source_root: Path | None = None) -> dict[str, Any] | None:
    """Accept only a complete, version-pinned source-span migration declaration."""
    if path is None:
        return None
    root = source_root if source_root is not None else Path(__file__).resolve().parents[1]
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("unsupported source span migration manifest")
    candidate_profile = (data.get("scope"), data.get("version")) in {
        ("v11_candidate_legacy_stage_scoped_spans", "11.0.0"),
        ("v11_1_0_release_legacy_stage_scoped_spans", "11.1.0"),
        ("v11_1_0_writing_draft_legacy_stage_scoped_spans", "11.1.0"),
        ("v11_1_0_w2_numeric_display_source_spans", "11.1.0"),
        ("v11_1_0_w3_proposition_cap_source_spans", "11.1.0"),
        ("v11_2_0_release_writing_source_spans", "11.2.0"),
        ("v11_3_0_r1_contest_continuity_source_spans", "11.3.0"),
        ("v11_4_0_r2_answer_completeness_source_spans", "11.4.0"),
        ("v11_4_0_r3_rule_concision_source_spans", "11.4.0"),
    }
    model_intake_carrier = candidate_profile or (data.get("scope"), data.get("version")) in {
        ("v10.29.0_p2_exact_literature_intake_migration", "10.29.0"),
        ("v10.30.0_p3_metadata_only_adapter_carrier", "10.30.0"),
        ("v10.31.0_p4_optional_research_snapshot_carrier", "10.31.0"),
        ("v10.32.0_p6_maintenance_only_eval_carrier", "10.32.0"),
        ("v10.32.1_preprocessing_redelivery", "10.32.1"),
        ("v10.32.2_question_delivery_scope", "10.32.2"),
        ("v10.33.0_upstream_dependency_diagnostics", "10.33.0"),
        ("v10.34.0_primary_quality_approval_binding", "10.34.0"),
        ("v10.35.0_execution_scale_commitments", "10.35.0"),
        ("v10.35.1_ordinary_analysis_coverage", "10.35.1"),
        ("v10.35.2_affirmative_full_workflow", "10.35.2"),
        ("v10.35.3_literature_query_coverage", "10.35.3"),
    }
    first_span_carrier = (data.get("scope"), data.get("version")) == (
        "v10.28.0_p1_source_only_read_ranges", "10.28.0")
    fields = {"schema_version", "scope", "version", "authorizing_reason",
              "required_case_ids", "migrations"}
    if candidate_profile:
        fields.add("legacy_profile_read_shifts")
    if model_intake_carrier:
        fields.add("model_intake")
    if data.get("version") in {"10.34.0", "10.35.0", "10.35.1", "10.35.2", "10.35.3", "11.0.0", "11.1.0", "11.2.0", "11.3.0", "11.4.0"}:
        fields.add("pqs_full_source_spans")
    if data.get("version") in {"10.31.0", "10.32.0", "10.32.1", "10.32.2", "10.33.0", "10.34.0", "10.35.0", "10.35.1", "10.35.2", "10.35.3", "11.0.0", "11.1.0", "11.2.0", "11.3.0", "11.4.0"}:
        fields.update(("output_read_shift", "output_conditional_shift"))
    if (set(data) != fields or data.get("schema_version") != SCHEMA
            or not (first_span_carrier or model_intake_carrier)
            or not isinstance(data.get("authorizing_reason"), str)
            or not data["authorizing_reason"]
            or not isinstance(data.get("required_case_ids"), list)
            or not isinstance(data.get("migrations"), list)):
        raise ValueError("unsupported source span migration manifest")
    expected_paths = ({"core/workflow_router.yaml", "core/model_approval_contract.yaml",
                       "modules/01_problem_audit.md", "modules/02_model_design.md"}
                      if model_intake_carrier else {"core/workflow_router.yaml"})
    paths = [item.get("path") for item in data["migrations"] if isinstance(item, dict)]
    if set(paths) != expected_paths or len(paths) != len(expected_paths):
        raise ValueError("source span migration must bind exactly the approved sources")
    for item in data["migrations"]:
        if set(item) != {
            "path", "baseline_sha256", "candidate_sha256",
            "old_ranges", "new_ranges",
        } or any(not isinstance(item[key], str) or len(item[key]) != 64
                 for key in ("baseline_sha256", "candidate_sha256")):
            raise ValueError("source span migration identity is incomplete")
        if item["old_ranges"] == item["new_ranges"]:
            raise ValueError("source span migration is not a change")
        actual = digest((root / item["path"]).read_bytes())
        if actual != item["candidate_sha256"]:
            raise ValueError("source span migration candidate bytes changed")
    if model_intake_carrier:
        intake = data["model_intake"]
        expected_cases = ["pure_model_design", "full_workflow_boundary", "analysis_stage_request"]
        expected_resources = ["core/literature_research_contract.yaml",
                              "packs/artifact/literature_research.md"]
        if (not isinstance(intake, dict) or set(intake) != {"case_ids", "resources"}
                or intake["case_ids"] != expected_cases
                or not isinstance(intake["resources"], list)
                or len(intake["resources"]) != 2
                or [r.get("path") for r in intake["resources"]
                    if isinstance(r, dict)] != expected_resources):
            raise ValueError("literature intake migration must bind exact routes and resources")
        if len(set(data["required_case_ids"])) != len(data["required_case_ids"]):
            raise ValueError("source span migration duplicate cases")
        if not set(expected_cases) <= set(data["required_case_ids"]):
            raise ValueError("model intake case not in pinned G1A corpus")
        for source in intake["resources"]:
            if set(source) != {"path", "candidate_sha256", "ranges"}:
                raise ValueError("literature source identity shape differs")
            if (not isinstance(source["candidate_sha256"], str)
                    or len(source["candidate_sha256"]) != 64
                    or not isinstance(source["ranges"], list)
                    or not source["ranges"]):
                raise ValueError("literature source identity incomplete")
            actual = digest((root / source["path"]).read_bytes())
            if actual != source["candidate_sha256"]:
                raise ValueError("literature intake source bytes changed")
    if data.get("version") in {"10.31.0", "10.32.0", "10.32.1", "10.32.2", "10.33.0", "10.34.0", "10.35.0", "10.35.1", "10.35.2", "10.35.3", "11.0.0", "11.1.0", "11.2.0", "11.3.0", "11.4.0"}:
        shift = data["output_read_shift"]
        expected_ids = ["review_word_readonly", "natural_language_two_actions_probe"]
        if (not isinstance(shift, dict)
                or set(shift) != {"path", "candidate_sha256", "cases"}
                or shift["path"] != "core/output_contract.yaml"
                or not isinstance(shift["candidate_sha256"], str)
                or len(shift["candidate_sha256"]) != 64
                or not isinstance(shift["cases"], list)
                or [item.get("case_id") for item in shift["cases"]
                    if isinstance(item, dict)] != expected_ids):
            raise ValueError("output read shift must bind exactly two historical cases")
        if digest((root / shift["path"]).read_bytes()) != shift["candidate_sha256"]:
            raise ValueError("output read shift source bytes changed")
        for item in shift["cases"]:
            if (set(item) != {"case_id", "current_ranges", "historical_ranges", "selectors"}
                    or not isinstance(item["selectors"], dict)
                    or not isinstance(item["current_ranges"], list)
                    or not isinstance(item["historical_ranges"], list)
                    or item["current_ranges"] == item["historical_ranges"]):
                raise ValueError("output read shift scope or range invalid")
    if data.get("version") in {"10.31.0", "10.32.0", "10.32.1", "10.32.2", "10.33.0", "10.34.0", "10.35.0", "10.35.1", "10.35.2", "10.35.3", "11.0.0", "11.1.0", "11.2.0", "11.3.0", "11.4.0"}:
        conditional = data["output_conditional_shift"]
        if (not isinstance(conditional, dict)
                or set(conditional) != {"path", "candidate_sha256", "current_ranges",
                                        "historical_ranges", "when", "case_ids"}
                or conditional["path"] != "core/output_contract.yaml"
                or conditional["candidate_sha256"] != data["output_read_shift"]["candidate_sha256"]
                or conditional["current_ranges"] != [[1, (
                    639 if data.get("scope") in {"v11_3_0_r1_contest_continuity_source_spans",
                                                "v11_4_0_r2_answer_completeness_source_spans",
                                                "v11_4_0_r3_rule_concision_source_spans"}
                    else 637 if data.get("scope") in {"v11_1_0_w3_proposition_cap_source_spans",
                                                   "v11_2_0_release_writing_source_spans"}
                    else (634 if data.get("scope") == "v11_1_0_w2_numeric_display_source_spans"
                          else (635 if candidate_profile else 634))
                )]]
                or conditional["historical_ranges"] != [[1, 612]]
                or conditional["when"] != "current_delivery_scope_or_file_layout_requires_definition"
                or conditional["case_ids"] != [
                    "pure_python_figures", "review_word_readonly",
                    "two_carrier_legacy_protected", "explicit_figure_scope"
                ]):
            raise ValueError("conditional output source migration must match four historical reads")
    if data.get("version") in {"10.34.0", "10.35.0", "10.35.1", "10.35.2", "10.35.3", "11.0.0", "11.1.0", "11.2.0", "11.3.0", "11.4.0"}:
        paths = ["core/user_execution_contract.yaml",
                 "core/numerical_verification_contract.yaml"]
        if data["version"] in {"10.35.0", "10.35.1", "10.35.2", "10.35.3", "11.0.0", "11.1.0", "11.2.0", "11.3.0", "11.4.0"}:
            paths.append("core/workbook_schema.yaml")
        declared = data["pqs_full_source_spans"]
        if (not isinstance(declared, list)
                or [row.get("path") for row in declared if isinstance(row, dict)] != paths
                or len(declared) != len(paths)):
            raise ValueError("Full source spans must bind exactly the approved authorities")
        for row in declared:
            if set(row) != {"path", "baseline_sha256", "candidate_sha256",
                            "old_last_line", "new_last_line"}:
                raise ValueError("PQS source span identity is incomplete")
            if any(not isinstance(row[key], str) or len(row[key]) != 64
                   for key in ("baseline_sha256", "candidate_sha256")):
                raise ValueError("PQS source span hashes are incomplete")
            if (any(type(row[key]) is not int or row[key] <= 0
                    for key in ("old_last_line", "new_last_line"))
                    or row["old_last_line"] == row["new_last_line"]):
                raise ValueError("PQS source span must record exact changed lines")
            raw = (root / row["path"]).read_bytes()
            if digest(raw) != row["candidate_sha256"] or len(raw.splitlines()) != row["new_last_line"]:
                raise ValueError("PQS source span candidate bytes changed")
    if candidate_profile:
        _validate_legacy_profile_shifts(
            data["legacy_profile_read_shifts"], root,
            w3_proposition_cap=data["scope"] in {"v11_1_0_w3_proposition_cap_source_spans",
                                                  "v11_2_0_release_writing_source_spans",
                                                  "v11_3_0_r1_contest_continuity_source_spans",
                                                  "v11_4_0_r2_answer_completeness_source_spans",
                                                  "v11_4_0_r3_rule_concision_source_spans"},
            r1_continuity=data["scope"] in {"v11_3_0_r1_contest_continuity_source_spans",
                                            "v11_4_0_r2_answer_completeness_source_spans",
                                            "v11_4_0_r3_rule_concision_source_spans"},
            r3_concision=data["scope"] == "v11_4_0_r3_rule_concision_source_spans",
            writing_draft=data["scope"] in {
                "v11_1_0_writing_draft_legacy_stage_scoped_spans",
                "v11_1_0_w2_numeric_display_source_spans",
                "v11_1_0_w3_proposition_cap_source_spans",
                "v11_2_0_release_writing_source_spans",
                "v11_3_0_r1_contest_continuity_source_spans",
                "v11_4_0_r2_answer_completeness_source_spans",
                "v11_4_0_r3_rule_concision_source_spans",
            },
        )
    return data


def _validate_legacy_profile_shifts(rules, root, *, writing_draft=False, w3_proposition_cap=False,
                                    r1_continuity=False, r3_concision=False):
    """Only physical ranges of these additional legacy-profile reads can move."""
    from r3_concision_reference import R3_ADDITIONAL_READ_SHIFTS
    paths = ["core/bootstrap.yaml", "core/global_preprocessing_contract.yaml",
             "core/hsk_core_policy.md", "core/state_transition_contract.yaml",
             "core/writing_runtime_contract.yaml", "modules/04_figure_evidence.md",
             "modules/05_writing/paper_writing_protocol.md", "templates/review/final_review_matrix.yaml"]
    if w3_proposition_cap:
        # I01 changes the exact full State Schema extent only on the W3 carrier.
        paths.append("core/project_state.schema.yaml")
    if writing_draft:
        # Exact writing candidate changes only; released source manifests remain frozen.
        paths.extend(("modules/05_writing/ai_cleanup.md",
                      "core/writing_reasoning_contract.yaml"))
    if r1_continuity:
        paths.append("packs/artifact/review.md")
    if r3_concision:
        paths.extend(row["path"] for row in R3_ADDITIONAL_READ_SHIFTS)
    if not isinstance(rules, list) or [
        rule.get("path") for rule in rules if isinstance(rule, dict)
    ] != paths or len(rules) != len(paths):
        raise ValueError("legacy profile source paths differ")
    for rule in rules:
        if set(rule) != {"path", "baseline_sha256", "candidate_sha256", "spans"}:
            raise ValueError("legacy profile rule shape differs")
        raw = (root / rule["path"]).read_bytes()
        if (not isinstance(rule["baseline_sha256"], str) or len(rule["baseline_sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in rule["baseline_sha256"])):
            raise ValueError("legacy profile baseline identity invalid")
        if digest(raw) != rule["candidate_sha256"]:
            raise ValueError("legacy profile candidate bytes changed: " + rule["path"])
        if r3_concision:
            additional = next((row for row in R3_ADDITIONAL_READ_SHIFTS
                               if row["path"] == rule["path"]), None)
            if additional is not None and rule != additional:
                raise ValueError("R3 additional source shift differs from its exact declaration")
        spans = rule["spans"]
        if not isinstance(spans, list) or not spans:
            raise ValueError("legacy profile ranges missing")
        last_line = len(raw.splitlines())
        if rule["path"] == "core/project_state.schema.yaml" and (
            last_line != 2059 or spans != [{"before": [[1, 2055]], "after": [[1, 2059]]}]
        ):
            raise ValueError("W3 State Schema must bind the exact full source extent")
        for span in spans:
            if not isinstance(span, dict) or set(span) != {"before", "after"} or span["before"] == span["after"]:
                raise ValueError("legacy profile range transition invalid")
            for ranges in span.values():
                if not isinstance(ranges, list) or not ranges:
                    raise ValueError("legacy profile range invalid")
                previous_end = 0
                for pair in ranges:
                    if (not isinstance(pair, list) or len(pair) != 2 or any(type(n) is not int for n in pair)
                            or not previous_end < pair[0] <= pair[1]):
                        raise ValueError("legacy profile range invalid")
                    previous_end = pair[1]
            if span["after"][-1][1] > last_line:
                raise ValueError("legacy profile range exceeds source")


def _project_approved_read_spans(old_case, new_case, expected, rules, read_approvals):
    """Project exact physical spans only when the entire historical read identity matches."""
    replacements = []
    for rule in rules:
        path = rule["path"]
        for report, field in ((old_case, "baseline_sha256"), (new_case, "candidate_sha256")):
            found = [row["sha256"] for row in report["source_identity"].get("sources", [])
                     if row.get("path") == path]
            # W3's changed State Schema has a fingerprint in both measured reports.
            # A read of this authority must not lose that identity during projection.
            state_read = path == "core/project_state.schema.yaml" and any(
                row.get("path") == path
                for group in ("read_now", "conditional")
                for row in report["behavior"].get(group, [])
            )
            if (found or state_read) and found != [rule[field]]:
                raise ValueError("source span identity drift: " + path)
        if "spans" in rule:
            spans = rule["spans"]
        else:
            spans = [{"before": [[1, rule["old_last_line"]]], "after": [[1, rule["new_last_line"]]]}]
        for group in ("read_now", "conditional"):
            previous_rows = old_case["behavior"].get(group, [])
            approval = read_approvals.get(group)
            if (approval and approval["before"] == previous_rows
                    and isinstance(approval["after"], list)):
                previous_rows = approval["after"]
            for row in expected.get(group, []):
                if (row.get("path") != path or row.get("origin") != "skill"
                        or row.get("resolution") != "exact"):
                    continue
                matches = [span for span in spans if row.get("ranges") == span["after"]
                           and previous_rows.count({**row, "ranges": span["before"]}) == 1]
                if len(matches) != 1:
                    continue
                before_range, after_range = matches[0]["before"], matches[0]["after"]
                row["ranges"] = deepcopy(before_range)
                replacements.append({"path": path, "case_id": new_case["id"], "group": group,
                                     "source_sha256": rule["candidate_sha256"],
                                     "actual_ranges": deepcopy(after_range),
                                     "historical_ranges": deepcopy(before_range)})
    return replacements


def project_exact_approved_source_spans(
    old_case: dict[str, Any], new_case: dict[str, Any],
    manifest: dict[str, Any] | None, *,
    read_approvals: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Rebase only exact, hash-pinned physical spans; leave all real source evidence intact."""
    if manifest is None:
        return new_case["behavior"], []
    if new_case["source_identity"].get("skill_version") != manifest["version"]:
        raise ValueError("source span migration release identity drift")
    before_rows = old_case["behavior"].get("read_now")
    after_rows = new_case["behavior"].get("read_now")
    if not isinstance(before_rows, list) or not isinstance(after_rows, list):
        raise ValueError("source span migration requires readable actual read_now")
    expected = deepcopy(new_case["behavior"])
    replacements = []
    for item in manifest["migrations"]:
        path = item["path"]
        for source, wanted in (
            (old_case, item["baseline_sha256"]),
            (new_case, item["candidate_sha256"]),
        ):
            rows = source["source_identity"].get("sources", [])
            sha = [row["sha256"] for row in rows if row.get("path") == path]
            if sha and sha != [wanted]:
                raise ValueError("source span migration source identity drift: " + path)
            if path == "core/workflow_router.yaml" and sha != [wanted]:
                raise ValueError("router source span migration missing fingerprint")
        prior = [row for row in before_rows if row.get("path") == path]
        next_rows = [row for row in expected["read_now"] if row.get("path") == path]
        if not prior and not next_rows:
            continue
        if len(prior) != 1 or len(next_rows) != 1:
            raise ValueError("source span migration source occurrence drift: " + path)
        before_row, after_row = prior[0], next_rows[0]
        if (before_row.get("ranges") != item["old_ranges"]
                or after_row.get("ranges") != item["new_ranges"]):
            raise ValueError("source span migration physical span drift: " + path)
        other_before = {key: value for key, value in before_row.items() if key != "ranges"}
        other_after = {key: value for key, value in after_row.items() if key != "ranges"}
        if other_before != other_after:
            raise ValueError("source span migration changed reading semantics: " + path)
        after_row["ranges"] = deepcopy(before_row["ranges"])
        replacements.append({
            "path": path, "actual_ranges": deepcopy(item["new_ranges"]),
            "historical_ranges": deepcopy(item["old_ranges"]),
            "source_sha256": item["candidate_sha256"],
        })
    intake = manifest.get("model_intake")
    if intake:
        resource_paths = [row["path"] for row in intake["resources"]]
        active = new_case["id"] in intake["case_ids"]
        actual_loaded = expected.get("load_order")
        old_loaded = old_case["behavior"].get("load_order")
        if not isinstance(actual_loaded, list) or not isinstance(old_loaded, list):
            raise ValueError("literature intake missing routed load order")
        if active:
            for resource in intake["resources"]:
                path = resource["path"]
                if actual_loaded.count(path) != 1 or path in old_loaded:
                    raise ValueError("literature intake load identity drift")
                current_rows = [row for row in expected["read_now"] if row.get("path") == path]
                old_rows = [row for row in before_rows if row.get("path") == path]
                expected_row = {"origin": "skill", "path": path,
                                "ranges": resource["ranges"], "resolution": "exact",
                                "selectors": {}, "when": None}
                if current_rows != [expected_row] or old_rows:
                    raise ValueError("literature intake actual read identity drift")
                actual_loaded.remove(path)
                expected["read_now"].remove(expected_row)
                replacements.append({"new_model_intake": path,
                                     "source_sha256": resource["candidate_sha256"],
                                     "scope": new_case["id"]})
        else:
            if any(p in actual_loaded or any(row.get("path") == p for row in expected["read_now"])
                   for p in resource_paths):
                raise ValueError("literature intake escaped to non-modeling route")
    output_shift = manifest.get("output_read_shift")
    if output_shift:
        case_id = new_case["id"]
        rule = next((row for row in output_shift["cases"] if row["case_id"] == case_id), None)
        output_rows = [row for row in expected["read_now"]
                       if row.get("path") == output_shift["path"]]
        if rule:
            found = [row["sha256"] for row in new_case["source_identity"].get("sources", [])
                     if row.get("path") == output_shift["path"]]
            if found != [output_shift["candidate_sha256"]]:
                raise ValueError("output read shift source identity drift")
            if (len(output_rows) != 1
                    or output_rows[0].get("selectors") != rule["selectors"]
                    or output_rows[0].get("ranges") != rule["current_ranges"]
                    or output_rows[0].get("origin") != "skill"
                    or output_rows[0].get("resolution") != "exact"):
                raise ValueError("output read shift physical span or selector drift")
            output_rows[0]["ranges"] = deepcopy(rule["historical_ranges"])
            replacements.append({"path": output_shift["path"],
                                 "case_id": case_id,
                                 "source_sha256": output_shift["candidate_sha256"],
                                 "actual_ranges": deepcopy(rule["current_ranges"]),
                                 "historical_ranges": deepcopy(rule["historical_ranges"])})
        elif output_rows:
            raise ValueError("unexpected output read outside approved historical cases")
    cond = manifest.get("output_conditional_shift")
    if cond and new_case["id"] in cond["case_ids"]:
        source_rows = [row["sha256"] for row in new_case["source_identity"].get("sources", [])
                       if row.get("path") == cond["path"]]
        if source_rows != [cond["candidate_sha256"]]:
            raise ValueError("conditional output source identity drift")
        current_rows = [row for row in expected.get("conditional", [])
                        if row.get("path") == cond["path"]]
        if (len(current_rows) != 1 or current_rows[0].get("ranges") != cond["current_ranges"]
                or current_rows[0].get("origin") != "skill"
                or current_rows[0].get("when") != cond["when"]
                or current_rows[0].get("selectors") != {}
                or current_rows[0].get("resolution") != "exact"):
            raise ValueError("conditional output source span or selector drift")
        current_rows[0]["ranges"] = deepcopy(cond["historical_ranges"])
        replacements.append({
            "path": cond["path"], "case_id": new_case["id"],
            "source_sha256": cond["candidate_sha256"],
            "actual_conditional_ranges": deepcopy(cond["current_ranges"]),
            "historical_conditional_ranges": deepcopy(cond["historical_ranges"]),
        })
    replacements.extend(_project_approved_read_spans(
        old_case, new_case, expected,
        manifest.get("pqs_full_source_spans", []) + manifest.get("legacy_profile_read_shifts", []),
        read_approvals or {},
    ))
    return expected, replacements


def compare(before: dict[str, Any], after: dict[str, Any],
            approvals: list[dict[str, Any]] | None = None,
            span_migrations: dict[str, Any] | None = None) -> dict[str, Any]:
    for field in ("schema_version", "driver_sha256", "cases_sha256"):
        if before.get(field) != after.get(field):
            raise ValueError(f"non-comparable G1A reports: {field}")
    if before.get("source_commit") != BASELINE:
        raise ValueError("G1A baseline is not the frozen v10.27.0 source commit")
    left, right = before.get("cases"), after.get("cases")
    if not isinstance(left, list) or not isinstance(right, list) or (
        [row["id"] for row in left] != [row["id"] for row in right]
    ):
        raise ValueError("G1A case order/identity differs")
    if span_migrations is not None and [row["id"] for row in left] != span_migrations["required_case_ids"]:
        raise ValueError("source span migration case identities differ from pinned corpus")
    allowed = {(row["case_id"], row["path"]): row for row in (approvals or [])}
    matched: set[tuple[str, str]] = set()
    results = []
    for a, b in zip(left, right):
        read_approvals = {field: allowed[(a["id"], field)] for field in ("read_now", "conditional")
                          if (a["id"], field) in allowed}
        compared_behavior, approved_spans = project_exact_approved_source_spans(
            a, b, span_migrations, read_approvals=read_approvals,
        )
        diffs = differences(a["behavior"], compared_behavior)
        unapproved = []
        for diff in diffs:
            token = (a["id"], diff["path"])
            approval = allowed.get(token)
            if approval and approval["before"] == diff["before"] and approval["after"] == diff["after"]:
                matched.add(token)
            else:
                unapproved.append(diff)
        results.append({
            "id": a["id"], "behavior_deltas": diffs, "unapproved_behavior_deltas": unapproved,
            "exact_source_span_migrations": approved_spans,
            "source_identity_changed": a["source_identity"] != b["source_identity"],
            "source_identity_before": a["source_identity"],
            "source_identity_after": b["source_identity"],
            "baseline_measurement": a["measurement"], "candidate_measurement": b["measurement"],
        })
    unused = sorted(set(allowed) - matched)
    if unused:
        raise ValueError(f"unused or mismatched approved deltas: {unused}")
    failures = sum(len(row["unapproved_behavior_deltas"]) for row in results)
    return {
        "schema_version": SCHEMA, "status": "pass" if failures == 0 else "blocked",
        "baseline_commit": before["source_commit"], "candidate_commit": after["source_commit"],
        "driver_sha256": before["driver_sha256"], "cases_sha256": before["cases_sha256"],
        "approved_delta_count": len(matched), "unapproved_delta_count": failures,
        "cases": results,
        "boundary": "source SHA changes are observed, never auto-approved or treated as gate success",
    }


def compare_current(before, after, reference_root, source_root):
    """Compare live behavior at two measured endpoints without consulting migration history."""
    from g1a_current_behavior import (
        GROUPS, REFERENCE, STATE_SCHEMA, VerifiedCheckout, current_case, yaml_identity,
    )

    from shared_template_expectations import PROTOCOL, WORD_REVIEW_LOAD, expected_cumcm_draft, expected_ranges, word_review_expected

    if before["source_commit"] != REFERENCE:
        raise ValueError("current comparison requires the frozen v11.4.0 reference")
    reference = VerifiedCheckout(reference_root, before["source_commit"])
    candidate = VerifiedCheckout(source_root, after["source_commit"])
    corpus = "tests/fixtures/v10270_runtime_cases.yaml"
    expected_driver = digest(Path(__file__).read_bytes())
    expected_corpus = digest(reference.source(corpus))
    ids = [row["id"] for row in load_cases(reference.root / corpus)]
    for report in (before, after):
        if (report["schema_version"] != SCHEMA or report["driver_sha256"] != expected_driver
                or report["cases_sha256"] != expected_corpus):
            raise ValueError("current comparison driver, corpus or schema identity differs")
        if [row["id"] for row in report["cases"]] != ids:
            raise ValueError("current comparison case membership or order differs")

    reference_schema = reference.source(STATE_SCHEMA)
    current_schema = candidate.source(STATE_SCHEMA)
    schema_changed = (reference_schema != current_schema and
                      yaml_identity(reference_schema) != yaml_identity(current_schema))
    results = []
    coverage_cache = {}
    for old, new in zip(before["cases"], after["cases"]):
        left, old_paths = current_case(old, reference, coverage_cache)
        right, new_paths = current_case(new, candidate, coverage_cache)
        if new["id"] in {"two_carrier_legacy_protected", "natural_language_two_actions_probe"}:
            left["paper_template"] = expected_cumcm_draft(candidate)
        if "paper_template" in new:
            right["paper_template"] = new["paper_template"]
        # A Word-only review has its own complete ordering and conditional sources.
        # Compare these directly to the current contract. Retain every unrelated field.
        word_review = new["id"] == "review_word_readonly"
        if word_review:
            left.update(load_order=WORD_REVIEW_LOAD, writing_mode=None, writing_stage_ids=[],
                        conditional=word_review_expected(reference, candidate))
            for projected, observed in zip(right["conditional"], new["behavior"]["conditional"]):
                projected["ranges"] = observed["ranges"]
        # For identical blobs the observed physical ranges must remain exactly equal.
        # Changed blobs retain independently checked physical evidence in both captures.
        for group in GROUPS:
            if word_review and group == "conditional":
                continue  # The expected source content was checked in its own checkout above.
            for i, (a, b) in enumerate(zip(left[group], right[group])):
                if a["path"] != b["path"]:
                    continue
                old_sha = old["read_source_sha256"][group][i]
                new_sha = new["read_source_sha256"][group][i]
                if old_sha == new_sha:
                    a["ranges"] = old["behavior"][group][i]["ranges"]
                    b["ranges"] = new["behavior"][group][i]["ranges"]
                elif word_review and a["path"] == PROTOCOL:
                    a["ranges"] = expected_ranges(reference, candidate, PROTOCOL, a["selectors"])
                    b["ranges"] = new["behavior"][group][i]["ranges"]
        deltas = differences(left, right, strict=True)
        deltas.extend(differences(old_paths, new_paths, "authority_paths"))
        results.append({
            "id": old["id"], "behavior_deltas": deltas,
            "source_identity_before": old["source_identity"],
            "source_identity_after": new["source_identity"],
        })
    failures = sum(len(row["behavior_deltas"]) for row in results) + int(schema_changed)
    return {
        "schema_version": SCHEMA, "method": "current_behavior_against_pinned_reference",
        "status": "blocked" if failures else "pass", "unapproved_delta_count": failures,
        "baseline_commit": before["source_commit"], "candidate_commit": after["source_commit"],
        "driver_sha256": expected_driver, "cases_sha256": expected_corpus,
        "state_schema_semantics_changed": schema_changed, "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    capture = sub.add_parser("capture")
    capture.add_argument("--root", type=Path, required=True)
    capture.add_argument("--cases", type=Path, required=True)
    capture.add_argument("--output", type=Path, required=True)
    comp = sub.add_parser("compare")
    comp.add_argument("--baseline-report", type=Path, required=True)
    comp.add_argument("--candidate-report", type=Path, required=True)
    comp.add_argument("--approvals", type=Path)
    comp.add_argument("--source-span-migrations", type=Path)
    comp.add_argument("--source-root", type=Path,
                      help="Checkout containing the candidate report's actual authority bytes")
    comp.add_argument("--output", type=Path, required=True)
    live = sub.add_parser("compare-current")
    live.add_argument("--baseline-report", type=Path, required=True)
    live.add_argument("--candidate-report", type=Path, required=True)
    live.add_argument("--reference-root", type=Path, required=True)
    live.add_argument("--source-root", type=Path, required=True)
    live.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "capture":
        result = collect(args.root, args.cases)
    else:
        before = json.loads(args.baseline_report.read_text(encoding="utf-8"))
        after = json.loads(args.candidate_report.read_text(encoding="utf-8"))
        if args.action == "compare-current":
            result = compare_current(before, after, args.reference_root, args.source_root)
        elif args.source_root is not None and git_head(args.source_root) != after.get("source_commit"):
            raise ValueError("authority checkout differs from measured candidate commit")
        else:
            result = compare(
                before, after, approved_changes(args.approvals),
                approved_source_span_migrations(args.source_span_migrations, source_root=args.source_root),
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"action": args.action, "output": str(args.output),
                      "status": result.get("status", "captured"), "cases": len(result["cases"])}))
    return 1 if args.action != "capture" and result["status"] != "pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
