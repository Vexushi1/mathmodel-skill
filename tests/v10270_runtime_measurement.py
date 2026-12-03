#!/usr/bin/env python3
"""G1A: current resolver capture and comparison; never a project gate."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path
from time import perf_counter
from typing import Any

import yaml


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


def compare_current(before, after, reference_root, source_root):
    """Compare live behavior at two measured endpoints without consulting migration history."""
    from g1a_current_behavior import (
        GROUPS, REFERENCE, STATE_SCHEMA, VerifiedCheckout, current_case, yaml_identity,
    )

    from shared_template_expectations import (
        FIGURE, MATLAB_README, PROTOCOL, WORD_REVIEW_LOAD, expected_cumcm_draft,
        figure_expected, matlab_plot_expected, preprocessing_figure_expected,
        word_review_expected, word_review_protocol_expected,
    )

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
        handled = set()
        if new["id"] in {"pure_python_figures", "explicit_figure_scope"}:
            updates = [("read_now", figure_expected(reference, candidate, "figure_design")),
                       ("conditional", preprocessing_figure_expected(reference, candidate))]
            for group, expected in updates:
                positions = [i for i, row in enumerate(left[group])
                             if row["path"] == FIGURE and row["when"] == expected["when"]]
                if len(positions) != 1:
                    raise ValueError("Figure reading source is missing or duplicated")
                index = positions[0]
                left[group][index] = expected
                if index < len(right[group]):
                    right[group][index]["ranges"] = new["behavior"][group][index]["ranges"]
                handled.add((group, index))
            positions = [i for i, row in enumerate(left["conditional"]) if row["path"] == MATLAB_README]
            if positions and positions != [len(left["conditional"]) - 1]:
                raise ValueError("MATLAB API condition is duplicated or reordered")
            expected = matlab_plot_expected(reference, candidate)
            if positions:
                left["conditional"][-1] = expected
            else:
                left["conditional"].append(expected)
            index = len(left["conditional"]) - 1
            if index < len(right["conditional"]):
                right["conditional"][index]["ranges"] = new["behavior"]["conditional"][index]["ranges"]
            handled.add(("conditional", index))
        # For identical blobs the observed physical ranges must remain exactly equal.
        # Changed blobs retain independently checked physical evidence in both captures.
        for group in GROUPS:
            if word_review and group == "conditional":
                continue  # The expected source content was checked in its own checkout above.
            for i, (a, b) in enumerate(zip(left[group], right[group])):
                if (group, i) in handled:
                    continue  # New rows have no reference SHA at this position.
                if a["path"] != b["path"]:
                    continue
                if word_review and group == "read_now" and a["path"] == PROTOCOL:
                    # The complete review selection also applies to router-only changes.
                    left[group][i] = word_review_protocol_expected(reference, candidate)
                    b["ranges"] = new["behavior"][group][i]["ranges"]
                    continue
                if word_review and group == "read_now" and a["path"] == FIGURE:
                    left[group][i] = figure_expected(reference, candidate, "review")
                    b["ranges"] = new["behavior"][group][i]["ranges"]
                    continue
                old_sha = old["read_source_sha256"][group][i]
                new_sha = new["read_source_sha256"][group][i]
                if old_sha == new_sha:
                    a["ranges"] = old["behavior"][group][i]["ranges"]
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
        result = compare_current(before, after, args.reference_root, args.source_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"action": args.action, "output": str(args.output),
                      "status": result.get("status", "captured"), "cases": len(result["cases"])}))
    return 1 if args.action != "capture" and result["status"] != "pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
