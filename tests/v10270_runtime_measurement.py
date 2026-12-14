#!/usr/bin/env python3
"""G1A: current resolver capture and comparison; never a project gate."""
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
        GROUPS, REFERENCE, STATE_SCHEMA, VerifiedCheckout, current_case, current_figure_terminal_outputs,
        current_stage_output_identity,
        planner_authority_paths, state_schema_equivalent, yaml_identity,
    )

    from shared_template_expectations import (
        FIGURE, PROTOCOL, WORD_REVIEW_LOAD, expected_cumcm_draft,
        figure_expected, remap_figure_rows,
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
    schema_changed = not state_schema_equivalent(reference_schema, current_schema)
    # Pin the full current State schema, including typed dependencies and current SIB fields.
    approved_schema_change = schema_changed and (yaml_identity(reference_schema), yaml_identity(current_schema)) == (
        "99d37e308a45000eed9850cc600529d5ee39308383f239217e36d36e0af61c33",  # v11.4 reference, State 8.16.0
        "002ae08b2c170fb8de018faa52a92a333afc7924df030aa77dfdbb0b8451f70e",  # State 9.0.0 with comparison commitments and paired claim impact fields
    )
    results = []
    coverage_cache = {}
    for old, new in zip(before["cases"], after["cases"]):
        left, old_paths = current_case(old, reference, coverage_cache)
        right, new_paths = current_case(new, candidate, coverage_cache)
        if "terminal_outputs" in left:
            left["terminal_outputs"] = current_figure_terminal_outputs(left["terminal_outputs"])
        old_paths = planner_authority_paths(old_paths, new_paths, reference, candidate)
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
        figure_design = new["id"] in {"pure_python_figures", "explicit_figure_scope"}
        for group in GROUPS:
            if word_review and group == "conditional":
                continue
            handled = set()
            if figure_design:
                handled = remap_figure_rows(
                    reference, candidate, "figure_design", group, left[group], right[group],
                    old["behavior"][group], new["behavior"][group],
                )
            old_rows = old["behavior"][group]
            old_indices = {(row["path"], row["when"], json.dumps(row["selectors"], sort_keys=True)): index
                           for index, row in enumerate(old_rows)}
            for i, (a, b) in enumerate(zip(left[group], right[group])):
                if i in handled or a["path"] != b["path"]:
                    continue
                if (a["path"] == "core/output_contract.yaml"
                        and a["selectors"] == {"yaml_paths": ["per_question"]}):
                    source_index = old_indices.get((a["path"], a["when"], json.dumps(a["selectors"], sort_keys=True)))
                    if source_index is not None:
                        a["ranges"] = current_stage_output_identity(old_rows[source_index], reference.source(a["path"]))
                        continue
                if word_review and group == "read_now" and a["path"] == PROTOCOL:
                    left[group][i] = word_review_protocol_expected(reference, candidate)
                    b["ranges"] = new["behavior"][group][i]["ranges"]
                    continue
                if word_review and group == "read_now" and a["path"] == FIGURE:
                    left[group][i] = figure_expected(reference, candidate, "review")
                    b["ranges"] = new["behavior"][group][i]["ranges"]
                    continue
                # Explicit chart selections can move an unrelated resource down the list.
                # Compare physical ranges at that resource's original position in the pin.
                old_index = old_indices.get((a["path"], a["when"], json.dumps(a["selectors"], sort_keys=True))) if figure_design else i
                if old_index is not None and old["read_source_sha256"][group][old_index] == new["read_source_sha256"][group][i]:
                    a["ranges"] = old_rows[old_index]["ranges"]
                    b["ranges"] = new["behavior"][group][i]["ranges"]
        deltas = differences(left, right, strict=True)
        deltas.extend(differences(old_paths, new_paths, "authority_paths"))
        results.append({
            "id": old["id"], "behavior_deltas": deltas,
            "source_identity_before": old["source_identity"],
            "source_identity_after": new["source_identity"],
        })
    failures = sum(len(row["behavior_deltas"]) for row in results) + int(schema_changed and not approved_schema_change)
    return {
        "schema_version": SCHEMA, "method": "current_behavior_against_pinned_reference",
        "status": "blocked" if failures else "pass", "unapproved_delta_count": failures,
        "baseline_commit": before["source_commit"], "candidate_commit": after["source_commit"],
        "driver_sha256": expected_driver, "cases_sha256": expected_corpus,
        "state_schema_semantics_changed": schema_changed,
        "approved_state_schema_change": "9.0.0 current receipts, typed dependencies, SIB, paper/artifact fields and per-question comparison commitments with claim impacts" if approved_schema_change else None,
        "cases": results,
    }


def _json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _consumer_payload(base_state):
    """One independent input set, sent unchanged to both source checkouts."""
    def node(operation, **extra):
        item = {"id": "gain", "op": operation}
        if operation in {"identity", "convert_unit", "percent_to_ratio", "ratio_to_percent"}:
            item["inputs"] = {"value": "source:baseline"}
            if operation == "convert_unit":
                item["to_unit"] = "g"
        elif operation == "aggregate":
            item.update(inputs={"items": ["source:baseline", "source:candidate"]},
                        axis="scenario", reducer="sum")
        else:
            item.update(inputs={"baseline": "source:baseline", "candidate": "source:candidate"},
                        comparison_axis="scenario")
            if operation == "improvement":
                item["direction"] = "lower"
        item.update(extra)
        return item

    specifications = [
        ("identity", "identity", [("baseline", "7", "kg")], "7", "kg", {}),
        ("convert_unit", "convert_unit", [("baseline", "1.25", "kg")], "1250", "g", {}),
        ("percent_to_ratio", "percent_to_ratio", [("baseline", "12.5", "%")], "0.125", "ratio", {}),
        ("ratio_to_percent", "ratio_to_percent", [("baseline", "0.375", "ratio")], "37.5", "%", {}),
        ("difference", "difference", [("baseline", "100", "kg"), ("candidate", "80", "kg")], "-20", "kg", {}),
        ("ratio", "ratio", [("baseline", "8", "kg"), ("candidate", "12", "kg")], "1.5", "ratio", {}),
        ("relative_change", "relative_change", [("baseline", "20", "kg"), ("candidate", "25", "kg")], "0.25", "ratio", {}),
        ("improvement_lower", "improvement", [("baseline", "40", "kg"), ("candidate", "30", "kg")], "0.25", "ratio", {}),
        ("improvement_higher", "improvement", [("baseline", "40", "kg"), ("candidate", "30", "kg")], "-0.25", "ratio", {"direction": "higher"}),
        ("percentage_points", "percentage_points", [("baseline", "20", "%"), ("candidate", "35", "%")], "15", "百分点", {}),
    ]
    specifications.extend(
        ("aggregate_" + reducer, "aggregate",
         [("baseline", "2", "kg"), ("candidate", "4", "kg")], value, "kg", {"reducer": reducer})
        for reducer, value in (("sum", "6"), ("mean", "3"), ("min", "2"), ("max", "4"))
    )
    arithmetic = [
        {"id": name, "node": node(op, **extra), "values": values,
         "expected_value": value, "expected_unit": unit, "claim_status": "checked",
         "schema_valid": True, "graph_valid": True}
        for name, op, values, value, unit, extra in specifications
    ]
    shapes = [{"id": "op_" + row["id"], "node": deepcopy(row["node"]), "valid": True}
              for row in arithmetic]

    def shape(name, value, valid):
        shapes.append({"id": name, "node": value, "valid": valid})

    for op, field in (("identity", "id"), ("identity", "op"), ("identity", "inputs"),
                      ("convert_unit", "to_unit"), ("difference", "comparison_axis"),
                      ("improvement", "direction"), ("aggregate", "axis"), ("aggregate", "reducer")):
        value = node(op)
        del value[field]
        shape("missing_" + op + "_" + field, value, False)
    for op, field in (("identity", "direction"), ("convert_unit", "comparison_axis"),
                      ("difference", "direction"), ("improvement", "to_unit"),
                      ("aggregate", "comparison_axis")):
        shape("extra_" + op, node(op, **{field: "extra"}), False)
    for label, value, valid in (("one", "A", True), ("64", "A" * 64, True),
                                ("65", "A" * 65, False), ("digit", "1A", False),
                                ("newline", "A\n", True)):
        shape("id_" + label, node("identity", id=value), valid)
        shape("ref_" + label, node("identity", inputs={"value": "source:" + value}), valid)
    for label, value, valid in (("case", "Source:A", False), ("unknown", "other:A", False),
                                ("derived", "derivation:A", True)):
        shape("ref_" + label, node("identity", inputs={"value": value}), valid)
    for size in (0, 1, 128, 129):
        shape("unit_" + str(size), node("convert_unit", to_unit="u" * size), 1 <= size <= 128)
    shape("unit_whitespace", node("convert_unit", to_unit=" "), True)
    for op, field in (("difference", "comparison_axis"), ("aggregate", "axis")):
        for label, value, valid in (("empty", "", False), ("space", " ", False),
                                    ("padded", " a ", True), ("one", "a", True),
                                    ("4096", "a" * 4096, True), ("4097", "a" * 4097, False)):
            shape(field + "_" + label, node(op, **{field: value}), valid)
    for size in (1, 2, 512, 513):
        shape("items_" + str(size),
              node("aggregate", inputs={"items": [f"source:S{i}" for i in range(size)]}),
              2 <= size <= 512)
    shape("items_duplicate", node("aggregate", inputs={"items": ["source:A", "source:A"]}), False)
    shape("items_namespaces", node("aggregate", inputs={"items": ["source:A", "derivation:A"]}), True)
    shape("wrong_direction", node("improvement", direction="up"), False)
    shape("wrong_reducer", node("aggregate", reducer="median"), False)
    shape("unknown_op", node("identity", op="expression"), False)
    shape("nonobject", [], False)
    for label, inputs in (("missing_value", {}), ("extra_input", {"value": "source:baseline", "x": "source:A"}),
                          ("wrong_type", {"value": 1})):
        shape(label, node("identity", inputs=inputs), False)

    wrong_assertion = deepcopy(arithmetic[7])
    wrong_assertion.update(id="wrong_assertion", assertion="0.2", claim_status="blocked")
    arithmetic.append(wrong_assertion)
    graph = [
        {"id": name, "change": name, "schema_valid": schema_valid,
         "graph_valid": accepted, "reason_prefix": reason}
        for name, schema_valid, accepted, reason in (
            ("duplicate_id", True, False, "duplicate stable ID"),
            ("unknown_reference", True, False, "unknown derivation reference"),
            ("duplicate_edge", True, False, "duplicate derivation input reference"),
            ("cycle", True, False, "cyclic derivation graph"),
            ("bool_index", False, False, "record schema:"),
            ("float_index", True, False, "record schema:"),
            ("graph_nodes_512", True, True, ""),
            ("graph_nodes_513", True, False, "total graph node budget exceeded"),
        )
    ]
    return {"state_base": base_state, "shapes": shapes, "b1": arithmetic + graph,
            "c2": ["off", "valid_pair", "invalid_policy"]}


def _consumer_record(template, case):
    record = deepcopy(template)
    if "node" in case:
        record["derivations"] = [deepcopy(case["node"])]
    if "values" in case:
        record["claims"][0]["assertion"].update(
            value=case.get("assertion", case["expected_value"]), unit=case["expected_unit"])
    change = case.get("change")
    if change == "duplicate_id":
        record["sources"].append(deepcopy(record["sources"][0]))
    elif change in {"bool_index", "float_index"}:
        record["sources"][0]["selector"]["header_row"] = True if change == "bool_index" else 1.0
    elif change in {"unknown_reference", "duplicate_edge", "cycle"}:
        field, ref = {"unknown_reference": ("baseline", "source:missing"),
                      "duplicate_edge": ("candidate", "source:baseline"),
                      "cycle": ("baseline", "derivation:gain")}[change]
        record["derivations"][0]["inputs"][field] = ref
    elif change in {"graph_nodes_512", "graph_nodes_513"}:
        record["derivations"].extend(
            {"id": f"extra{i}", "op": "identity", "inputs": {"value": "source:baseline"}}
            for i in range(int(change.rsplit("_", 1)[1]) - 4))
    return record


def _consume_c2(fixture_module, names):
    rows = []
    setup_seconds = consumption_seconds = 0.0
    for name in names:
        fixture = fixture_module.ReviewReceiptConsumptionTests()
        try:
            started = perf_counter()
            fixture.setUp()
            if name == "valid_pair":
                fixture.install_pair("model_challenge")
            elif name == "invalid_policy":
                fixture.activate("model_challenge")
                fixture.state["review_receipt_policy"]["mode"] = "observe"
                fixture.save()
            setup_seconds += perf_counter() - started

            def files():
                return {path.relative_to(fixture.root).as_posix(): digest(path.read_bytes())
                        for path in sorted(fixture.root.rglob("*")) if path.is_file()}

            before = files()
            state_text = (fixture.root / "state/project_state.yaml").read_bytes().decode("utf-8")
            started = perf_counter()
            report = fixture_module.CONSUMPTION.evaluate_gate(
                fixture.root, "model_challenge", questions=["Q1"])
            consumption_seconds += perf_counter() - started
            rows.append({"id": name, "report": report, "input_state": state_text,
                         "files_before": before, "files_after": files()})
        finally:
            fixture.doCleanups()
    return rows, setup_seconds, consumption_seconds


def _endpoint_state_base(base, schema):
    """Project only frozen pending defaults removed by this endpoint's schema."""
    value = deepcopy(base)
    project = schema["properties"]["project"]
    if "evidence_format" in project["required"]:
        if project["properties"]["evidence_format"] != {"const": "2.0.0"}:
            raise ValueError("Unexpected current project format")
        value["project"]["evidence_format"] = "2.0.0"
    if schema.get("version") == "9.0.0":
        framework_schema = schema["properties"]["paper_framework"]
        question_schema = schema["properties"]["subproblems"]["additionalProperties"]
        retired = {"proposition_budget_status": "within_default_budget", "proposition_budget_reason": ""}
        if (framework_schema.get("additionalProperties") is not False
                or set(retired) & framework_schema["properties"].keys()
                or question_schema.get("additionalProperties") is not False
                or "validation_status" in question_schema["properties"]):
            raise ValueError("current State schema does not retire the registered pending fields")
        framework = value["paper_framework"]
        if set(retired) & framework.keys():
            expected = {**retired, "proposition_default_budget": 4, "proposition_count": 0,
                        "proposition_status": "not_assessed", "propositions": []}
            if any(key not in framework or framework[key] != item for key, item in expected.items()):
                raise ValueError("frozen proposition defaults differ from the registered empty budget")
            for key in retired:
                del framework[key]
        for question in value["subproblems"].values():
            if "validation_status" in question:
                if any(question.get(key) != "pending" for key in
                       ("validation_status", "result_quality_status", "result_analysis_status")):
                    raise ValueError("frozen question validation is not an unqualified pending default")
                del question["validation_status"]
    return value


def _state_consumer_worker(root):
    """Run only in the isolated subprocess, importing this endpoint's consumers."""
    from decimal import Decimal
    import importlib
    from jsonschema import Draft202012Validator

    root = Path(root).resolve(strict=True)
    sys.path[:0] = [str(root), str(root / "scripts")]
    started = perf_counter()
    graph = importlib.import_module("tests.test_claim_graph")
    c2 = importlib.import_module("tests.test_review_receipt_consumption")
    timings = {"import_seconds": perf_counter() - started}
    raw_input = sys.stdin.buffer.read()
    payload = json.loads(raw_input)
    started = perf_counter()
    schema_raw = (root / "core/project_state.schema.yaml").read_bytes()
    timings["schema_read_seconds"] = perf_counter() - started
    started = perf_counter()
    schema = yaml.safe_load(schema_raw)
    timings["schema_parse_seconds"] = perf_counter() - started
    started = perf_counter()
    contract_raw = (root / "core/claim_evidence_contract.yaml").read_bytes()
    contract = yaml.safe_load(contract_raw)
    template = graph.record()
    timings["b1_setup_seconds"] = perf_counter() - started
    validators = {name: Draft202012Validator({"$ref": "#/$defs/" + name, "$defs": schema["$defs"]})
                  for name in ("claim_derivation", "claim_evidence")}
    full = Draft202012Validator(schema)
    endpoint_base = _endpoint_state_base(payload["state_base"], schema)

    def state(record):
        value = deepcopy(endpoint_base)
        value["paper_framework"]["claim_evidence"] = record
        return value

    started = perf_counter()
    Draft202012Validator.check_schema(schema)
    base_valid = full.is_valid(endpoint_base)
    shapes = []
    for case in payload["shapes"]:
        record = _consumer_record(template, case)
        value = state(record)
        before = digest(_json_bytes({"node": case["node"], "state": value}))
        business_state = deepcopy(payload["state_base"])
        business_state["paper_framework"]["claim_evidence"] = record
        shapes.append({"id": case["id"], "local_valid": validators["claim_derivation"].is_valid(case["node"]),
                       "state_valid": full.is_valid(value),
                       "input_sha256": digest(_json_bytes({"node": case["node"], "state": business_state})),
                       "endpoint_state_sha256": digest(_json_bytes(value)),
                       "input_unchanged": before == digest(_json_bytes({"node": case["node"], "state": value}))})
    timings["schema_validation_seconds"] = perf_counter() - started
    timings.update(b1_validation_seconds=0.0, b1_evaluation_seconds=0.0)
    b1 = []
    for case in payload["b1"]:
        record = _consumer_record(template, case)
        before = digest(_json_bytes(record))
        started = perf_counter()
        row = {"id": case["id"], "record_valid": validators["claim_evidence"].is_valid(record),
               "state_valid": full.is_valid(state(record)), "input_sha256": before}
        timings["schema_validation_seconds"] += perf_counter() - started
        started = perf_counter()
        try:
            order = graph.audit.validate_record(record, schema, contract)
            row.update(graph_valid=True, reason="", order_count=len(order),
                       order_sha256=digest(_json_bytes([item["id"] for item in order])))
        except graph.EvidenceError as exc:
            row.update(graph_valid=False, reason=str(exc))
        timings["b1_validation_seconds"] += perf_counter() - started
        if row["graph_valid"] and "values" in case:
            selected = {f"source:{name}": graph.Value(
                "scalar", Decimal(value), unit, {"metric": "cost", "scenario": name, "sample": "S1"},
                frozenset({name})) for name, value, unit in case["values"]}
            started = perf_counter()
            derivations, claims = graph.audit.evaluate(
                record, order, selected, [], [], contract, {key: {"Q1"} for key in selected})
            timings["b1_evaluation_seconds"] += perf_counter() - started
            row.update(derivations=derivations, claims=claims)
        row["input_unchanged"] = before == digest(_json_bytes(record))
        b1.append(row)
    c2_rows, timings["c2_setup_seconds"], timings["c2_consumption_seconds"] = _consume_c2(c2, payload["c2"])
    modules = {}
    for name, module in sorted(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename and Path(filename).resolve().is_relative_to(root):
            path = Path(filename).resolve()
            modules[name] = {"path": str(path), "relative_path": path.relative_to(root).as_posix(),
                             "sha256": digest(path.read_bytes())}
            if name in {"tests.test_claim_graph", "tests.claim_fixture", "claim_evidence",
                        "tests.test_review_receipt_consumption", "review_receipt_consumption", "review_receipts"}:
                modules[name]["root"] = str(module.ROOT.resolve())
    result = {
        "source_commit": git_head(root), "schema_sha256": digest(schema_raw),
        "contract_sha256": digest(contract_raw),
        "schema_bytes": len(schema_raw), "input_sha256": digest(raw_input),
        "input_after_sha256": digest(_json_bytes(payload)), "modules": modules,
        "base_state_valid": base_valid, "base_state_sha256": digest(_json_bytes(payload["state_base"])),
        "endpoint_state_base_sha256": digest(_json_bytes(endpoint_base)),
        "fixture_record_sha256": digest(_json_bytes(template)),
        "shapes": shapes, "b1": b1, "c2": c2_rows, "timings": timings,
    }
    sys.stdout.buffer.write(_json_bytes(result) + b"\n")


def _require(value, message):
    if not value:
        raise ValueError(message)


def _check_c2_sources(checkout, row):
    report, before = row["report"], row["files_before"]
    _require(before == row["files_after"], "C2 changed its project inputs")
    _require(digest(row["input_state"].encode("utf-8")) == before["state/project_state.yaml"],
             "C2 State input hash differs")
    state = yaml.safe_load(row["input_state"])
    _require(state["subproblems"]["Q1"]["human_model_approval_status"] == "pending",
             "C2 fixture model approval is not pending")
    observed = report["observed_sources"]
    _require(observed["project"].get("state/project_state.yaml") == before["state/project_state.yaml"],
             "C2 did not bind the actual State input")
    for path, sha in observed["project"].items():
        _require(sha == before.get(path), f"C2 project source differs: {path}")
    for path, sha in observed["skill"].items():
        _require(sha == digest(checkout.source(path)), f"C2 Skill source differs: {path}")
    if row["id"] == "off":
        _require(observed["skill"] == {}, "C2 off unexpectedly consumed Skill sources")
        return
    expected_sources = {"scripts/safe_yaml.py", "core/project_state.schema.yaml",
                        "core/review_receipt_consumption_contract.yaml",
                        "core/model_approval_contract.yaml", "templates/review/final_review_matrix.yaml"}
    _require(expected_sources <= set(observed["skill"]), "C2 active source read set is incomplete")
    if row["id"] != "valid_pair":
        return
    contract = yaml.safe_load(checkout.source("core/review_receipt_contract.yaml"))
    gate = contract["gate_authorities"]["model_challenge"]
    authorities = set(contract["required_authority_paths"]) | set(gate["required_paths"])
    authorities.update(gate.get("latex_required_paths", []))
    authorities.add("core/review_receipt_consumption_contract.yaml")
    records = state["review_receipts"]["records"]
    _require([item["review_id"] for item in records] == ["R-pass-1", "R-pass-2"],
             "C2 input receipt membership differs")
    _require({item["role"] for item in records} ==
             {"positive_fitness_review", "adversarial_model_challenge"}, "C2 review roles differ")
    snapshots = {item["review_id"]: item for item in report["selected_snapshots"]}
    expected_fields = {"/review_receipt_policy", "/subproblems/Q1/semantic_revision",
                       "/subproblems/Q1/semantic_identity_hash"}
    for record in records:
        criteria = yaml.safe_load(checkout.source("core/model_approval_contract.yaml"))["version"]
        _require(record["criteria_version"] == criteria,
                 "C2 receipt criteria version differs from its Git authority")
        _require(record["gate"] == "model_challenge" and
                 record["scope"] == {"questions": ["Q1"], "object_ids": ["Q1:model"]},
                 "C2 receipt input scope differs")
        snapshot = record["snapshot"]
        selected = {"review_id": record["review_id"], **{
            key: snapshot[key] for key in ("state_fields", "project_files", "authorities")}}
        _require(snapshots.get(record["review_id"]) == selected, "C2 selected snapshot differs from input")
        _require({item["pointer"] for item in snapshot["state_fields"]} == expected_fields,
                 "C2 reviewed State fields differ")
        for item in snapshot["state_fields"]:
            value = state
            for key in item["pointer"][1:].split("/"):
                value = value[key]
            expected = digest(b"hsk.review_receipt.state_field.v1\0" + _json_bytes(value))
            _require(item["sha256"] == expected, "C2 State field binding differs")
        _require({item["path"] for item in snapshot["authorities"]} == authorities,
                 "C2 snapshot authority membership differs")
        _require(snapshot["project_files"] == [{"path": "模型论文框架.md", "sha256": before["模型论文框架.md"]}],
                 "C2 snapshot project binding differs")
        for item in snapshot["authorities"]:
            _require(item["sha256"] == digest(checkout.source(item["path"])),
                     "C2 snapshot authority binding differs")
        binding = {key: record[key] for key in ("gate", "role", "criteria_version")}
        binding["scope"] = {key: sorted(record["scope"][key]) for key in ("questions", "object_ids")}
        binding.update({key: sorted(snapshot[key], key=lambda item: item[field])
                        for key, field in (("state_fields", "pointer"), ("project_files", "path"),
                                           ("authorities", "path"))})
        _require(snapshot["fingerprint_sha256"] ==
                 digest(b"hsk.review_receipt.input_snapshot.v1\0" + _json_bytes(binding)),
                 "C2 snapshot fingerprint differs")


def _check_state_consumers(checkout, payload, raw_input, report):
    from decimal import Decimal

    schema = checkout.source("core/project_state.schema.yaml")
    _require(report["source_commit"] == git_head(checkout.root), "consumer source commit differs")
    _require(report["schema_sha256"] == digest(schema) and report["schema_bytes"] == len(schema),
             "consumer Schema source differs")
    _require(report["contract_sha256"] == digest(checkout.source("core/claim_evidence_contract.yaml")),
             "B1 contract source differs")
    _require(report["input_sha256"] == report["input_after_sha256"] == digest(raw_input),
             "consumer input bytes differ or changed")
    _require(report["base_state_valid"] is True and
             report["base_state_sha256"] == digest(_json_bytes(payload["state_base"])),
             "shared State base is invalid or differs")
    _require(report["endpoint_state_base_sha256"] == digest(_json_bytes(
        _endpoint_state_base(payload["state_base"], yaml.safe_load(schema)))),
        "endpoint project format differs")
    modules = report["modules"]
    required = {"tests.test_claim_graph": "tests/test_claim_graph.py",
                "tests.claim_fixture": "tests/claim_fixture.py", "claim_evidence": "scripts/claim_evidence.py",
                "claim_values": "scripts/claim_values.py",
                "tests.test_review_receipt_consumption": "tests/test_review_receipt_consumption.py",
                "review_receipt_consumption": "scripts/review_receipt_consumption.py",
                "review_receipts": "scripts/review_receipts.py", "safe_yaml": "scripts/safe_yaml.py"}
    _require(required.keys() <= modules.keys(), "actual consumer imports are incomplete")
    for name, item in modules.items():
        path = item["relative_path"]
        _require(Path(item["path"]) == checkout.root / path and
                 item["sha256"] == digest(checkout.source(path)), f"consumer import differs: {name}")
        if name in required:
            _require(path == required[name], f"consumer import path differs: {name}")
        if name in set(required) - {"claim_values", "safe_yaml"}:
            _require(item.get("root") == str(checkout.root), f"consumer ROOT is missing or differs: {name}")
        if "root" in item:
            _require(Path(item["root"]) == checkout.root, f"consumer ROOT differs: {name}")
    for group in ("shapes", "b1"):
        _require([row["id"] for row in report[group]] == [row["id"] for row in payload[group]],
                 f"consumer {group} membership differs")
        for expected, actual in zip(payload[group], report[group]):
            name = expected["id"]
            valid = expected["valid"] if group == "shapes" else expected["schema_valid"]
            key = "local_valid" if group == "shapes" else "record_valid"
            _require(actual[key] is valid and actual["state_valid"] is valid,
                     f"Schema acceptance differs: {name}")
            _require(actual["input_unchanged"] is True, f"consumer changed input: {name}")
            if group == "shapes":
                continue
            _require(actual["graph_valid"] is expected["graph_valid"], f"B1 graph acceptance differs: {name}")
            if not expected["graph_valid"]:
                _require(actual["reason"].startswith(expected["reason_prefix"]), f"B1 graph reason differs: {name}")
                continue
            _require(actual["reason"] == "" and actual["order_count"] == (509 if name == "graph_nodes_512" else 1),
                     f"B1 graph order differs: {name}")
            if "values" not in expected:
                continue
            _require(len(actual["derivations"]) == len(actual["claims"]) == 1, f"B1 result membership differs: {name}")
            derived, claim = actual["derivations"][0], actual["claims"][0]
            _require(derived["id"] == "gain" and derived["arithmetic_status"] == "checked" and
                     Decimal(derived["value"]) == Decimal(expected["expected_value"]) and
                     derived["unit"] == expected["expected_unit"], f"B1 arithmetic differs: {name}")
            _require(claim["id"] == "gain_claim" and claim["arithmetic_status"] == expected["claim_status"] and
                     claim["semantic_support"] == "not_established" and
                     claim["evidence_relations"] == "author_declared_not_proved", f"B1 claim result differs: {name}")
            if expected["claim_status"] == "checked":
                assertion = claim["assertion_check"]
                _require(assertion["status"] == "matched" and assertion["comparison"] == "raw_decimal" and
                         [Decimal(value) for value in assertion["compared_values"]] == [Decimal(expected["expected_value"])] and
                         assertion["unit"] == expected["expected_unit"] and claim["evidence_status"] == "linked",
                         f"B1 assertion differs: {name}")
            else:
                _require(claim["reason"] == "asserted value conflicts with observed/derived evidence under raw_decimal",
                         f"B1 rejected assertion reason differs: {name}")
    _require([row["id"] for row in report["c2"]] == payload["c2"], "C2 case membership differs")
    for row in report["c2"]:
        value, name = row["report"], row["id"]
        status, qualification = {"off": ("not_assessed", "not_granted"),
                                 "valid_pair": ("passed", "scoped_receipt_eligible"),
                                 "invalid_policy": ("failed", "not_granted")}[name]
        _require((value["status"], value["qualification"]) == (status, qualification), f"C2 outcome differs: {name}")
        _require(value["gate"] == "model_challenge" and value["questions"] == ["Q1"] and
                 value["coverage_boundary"] == "declared_scope_only", f"C2 scope differs: {name}")
        _require(all(value[key] == "not_granted" for key in
                     ("human_model_approval", "numerical_reproduction", "accepted_workbook", "final_delivery")),
                 f"C2 qualification boundary differs: {name}")
        ids = ["R-pass-1", "R-pass-2"] if name == "valid_pair" else []
        _require(value["receipt_ids"] == ids and
                 [item["review_id"] for item in value["selected_snapshots"]] == ids, f"C2 receipts differ: {name}")
        if name == "invalid_policy":
            _require(len(value["issues"]) == 1 and value["issues"][0].startswith("invalid review_receipt_policy: mode:"),
                     "C2 invalid-policy reason differs")
        else:
            _require(value["issues"] == [], f"C2 unexpected issues: {name}")
        _check_c2_sources(checkout, row)
    _require(all(type(value) in (int, float) and 0 <= value < float("inf")
                 for value in report["timings"].values()), "invalid consumer timing")
    return {**{key: report[key] for key in ("base_state_valid", "base_state_sha256", "fixture_record_sha256", "b1")},
            "shapes": [{key: value for key, value in row.items() if key != "endpoint_state_sha256"}
                       for row in report["shapes"]],
            "c2": [{key: value for key, value in row["report"].items()
                    if key not in {"observed_sources", "selected_snapshots"}} for row in report["c2"]]}


def measure_state_consumers(before, after, reference_root, source_root):
    """Measure real Schema, B1 and C2 consumption when State source bytes change."""
    from g1a_current_behavior import STATE_SCHEMA, VerifiedCheckout

    started = perf_counter()
    result = {"status": "blocked", "issues": [], "endpoints": {}}
    checkouts = []
    try:
        checkouts = [VerifiedCheckout(reference_root, before["source_commit"]),
                     VerifiedCheckout(source_root, after["source_commit"])]
        reference, candidate = checkouts
        if reference.source(STATE_SCHEMA) == candidate.source(STATE_SCHEMA):
            return {"status": "not_required", "issues": [], "reason": "State source bytes are identical"}
        driver = Path(__file__).resolve(strict=True)
        _require(driver.read_bytes() == candidate.source("tests/v10270_runtime_measurement.py"),
                 "consumer driver differs from candidate Git source")
        _require(reference.source("tests/claim_fixture.py") == candidate.source("tests/claim_fixture.py"),
                 "shared claim fixture source differs")
        base_raw = reference.source("state/project_state.example.yaml")
        raw_input = _json_bytes(_consumer_payload(yaml.safe_load(base_raw)))
        payload = json.loads(raw_input)
        result.update(input_sha256=digest(raw_input), state_base_source_sha256=digest(base_raw),
                      method="isolated_real_schema_b1_c2_consumption")
        command = [sys.executable, "-I", "-B", "-c",
                   "import runpy,sys; runpy.run_path(sys.argv[1], run_name='state_consumer')"
                   "['_state_consumer_worker'](sys.argv[2])", str(driver)]
        behavior = []
        for name, checkout in zip(("baseline", "candidate"), checkouts):
            run_started = perf_counter()
            try:
                process = subprocess.run([*command, str(checkout.root)], cwd=checkout.root,
                                         input=raw_input, capture_output=True, timeout=120)
                _require(process.returncode == 0, f"consumer subprocess failed ({process.returncode}): "
                         + process.stderr.decode("utf-8", errors="replace")[-2000:])
                report = json.loads(process.stdout)
                result["endpoints"][name] = report
                report["timings"]["process_wall_seconds"] = perf_counter() - run_started
                behavior.append(_check_state_consumers(checkout, payload, raw_input, report))
            except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError, RuntimeError,
                    subprocess.SubprocessError, yaml.YAMLError) as exc:
                result["issues"].append(f"{name}: {exc}")
        if len(behavior) == 2:
            result["behavior_deltas"] = differences(*behavior, strict=True)
            if result["behavior_deltas"]:
                result["issues"].append("real consumer behavior differs between source checkouts")
        for checkout, capture in zip(checkouts, (before, after)):
            _require(git_head(checkout.root) == capture["source_commit"], "consumer checkout HEAD changed")
            for path, raw in checkout.observed.items():
                _require((checkout.root / path).resolve(strict=True) == checkout.root / path and
                         (checkout.root / path).read_bytes() == raw, f"consumer source changed: {path}")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError, RuntimeError,
            subprocess.SubprocessError, yaml.YAMLError) as exc:
        result["issues"].append(str(exc))
    result["status"] = "blocked" if result["issues"] else "pass"
    result["wall_seconds"] = perf_counter() - started
    return result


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
        result["state_consumers"] = measure_state_consumers(before, after, args.reference_root, args.source_root)
        if result["state_consumers"]["status"] == "blocked":
            result["status"] = "blocked"
            result["unapproved_delta_count"] += max(1, len(result["state_consumers"]["issues"]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"action": args.action, "output": str(args.output),
                      "status": result.get("status", "captured"), "cases": len(result["cases"])}))
    return 1 if args.action != "capture" and result["status"] != "pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
