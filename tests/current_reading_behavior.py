"""Compare live P2 resolver and reading behavior across two independently verified checkouts."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess

import yaml

from g1a_current_behavior import LOADER, REFERENCE, STATE_SCHEMA, VerifiedCheckout, read_coverage, sha256
from shared_template_expectations import (
    CURRENT_FALLBACK_TRIGGERS, PRIOR_FALLBACK_TRIGGERS, RUNTIME,
    expected_cumcm_draft, expected_ranges, expected_review_sequence,
    remap_figure_rows, question_conditions, writing_declarations,
)
from reading_plan_cases import CASES
from reading_plan_observer import collect


MODEL_SYNC_HEADINGS = ["## 把模型和结果写入框架", "## 修订模型并更新依赖"]
REFERENCE_MODEL_SYNC_HEADINGS = ["## 8. 模型语义修订、审批失效与跨问传播", "## 10. `模型论文框架.md`"]


def checkout_identity(root, expected=None):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    head = git("rev-parse", "HEAD")
    if expected and head != expected:
        raise ValueError(f"checkout commit differs: expected {expected}, found {head}")
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError(f"uncommitted files in observed checkout: {root}")
    return {"commit": head, "tree": git("rev-parse", "HEAD^{tree}")}


def differences(left, right, path=""):
    """List differing fields, retaining list order, missing keys, and JSON scalar types."""
    if type(left) is not type(right):
        return [path]
    if isinstance(left, dict):
        result = []
        for key in sorted(left.keys() | right.keys()):
            child = f"{path}.{key}" if path else key
            result.extend(differences(left[key], right[key], child)
                          if key in left and key in right else [child])
        return result
    if isinstance(left, list):
        result = [f"{path}.length"] if len(left) != len(right) else []
        for i, (a, b) in enumerate(zip(left, right)):
            result.extend(differences(a, b, f"{path}[{i}]"))
        return result
    return [] if left == right else [path]


def release_differences(left, right, key, old_version, new_version):
    deltas = differences(left, right)
    if (left.get(key), right.get(key)) == (old_version, new_version):
        return [path for path in deltas if path != key]
    if key not in deltas:
        deltas.append(key)
    return deltas


def authority_differences(before, after, baseline, candidate):
    deltas = release_differences(before, after, "skill", baseline.skill_version, candidate.skill_version)
    actual = (before.get("project_state"), after.get("project_state"))
    expected = tuple(yaml.load(checkout.source(STATE_SCHEMA), Loader=LOADER)["version"]
                     for checkout in (baseline, candidate))
    if actual != expected:
        if "project_state" not in deltas:
            deltas.append("project_state")
    elif actual == ("8.16.0", "8.17.0"):
        deltas.remove("project_state")
    return deltas


def remove_verified_hash(record, key, path, checkout):
    if record.pop(key) != sha256(checkout.source(path)):
        raise ValueError(f"{path}: {key} differs from observed Git bytes")


def check_skill_row(row, checkout, other):
    path = row["path"]
    raw = checkout.source(path)
    remove_verified_hash(row, "sha256", path, checkout)
    coverage = read_coverage(row, raw)
    lines = raw.decode("utf-8").splitlines(keepends=True)
    count = sum(len("".join(lines[start - 1:end]).encode("utf-8")) for start, end in row["ranges"])
    if row.pop("source_bytes") != len(raw) or row.pop("planned_bytes") != count:
        raise ValueError(f"{path}: source or planned byte count differs from actual ranges")
    if checkout.blobs[path] != other.blobs.get(path):
        row["ranges"] = coverage
    manifest = row.get("reading_source_manifest")
    if manifest is not None:
        remove_verified_hash(manifest, "sha256", manifest["path"], checkout)


def checked_metrics(record, checkout, reading):
    plan = record["plan"]
    declared = set(plan["load_order"])
    canonical = set(declared)
    manifest = yaml.load(checkout.source("core/module_manifest.yaml"), Loader=LOADER)
    roles = manifest["modules"]["review_delivery"]["reading_sources"]
    entry, content, final = (roles[role] for role in ("entry", "content", "final"))
    if entry in declared or final in declared:
        canonical.update((entry, content, final))
    elif content in declared:
        canonical.add(entry)
    expected = {
        "legacy_declared_resource_bytes": sum(len(checkout.source(path)) for path in declared),
        "canonical_resource_bytes": sum(len(checkout.source(path)) for path in canonical),
        "planned_skill_read_bytes": sum(row["planned_bytes"] for row in reading["read_now"] if row["origin"] == "skill"),
        "planned_project_read_bytes": sum(row["planned_bytes"] for row in reading["read_now"] if row["origin"] == "project"),
    }
    if record["legacy_declared_bytes"] != expected["legacy_declared_resource_bytes"]:
        raise ValueError("observer legacy byte count differs from Git inventory")
    for key, value in expected.items():
        observed = reading["metrics"].pop(key)
        if type(observed) is not int or observed != value:
            raise ValueError(f"{key}: reported {observed}, independently counted {value}")
    return expected


STYLE_ONLY_CASES = {"style_current", "style_unscoped", "style_figure_drift", "style_no_approval"}


def check_startup(case_id, plan, checkout):
    if case_id in STYLE_ONLY_CASES and checkout.commit != REFERENCE:
        expected = {"event": "visual_only_edit", "profile": "scoped", "reading": "current_action_text",
                    "source_commit": checkout.commit, "status": "selection_only"}
        startup = yaml.load(checkout.source("core/bootstrap.yaml"), Loader=LOADER)["startup_contract"]
        if (startup["events"]["visual_only_edit"] != expected["profile"]
                or startup["profiles"]["scoped"]["reading"] != expected["reading"]):
            raise ValueError(f"{case_id}: visual-only startup differs from its Git authority")
        if plan.pop("startup_reading", None) != expected:
            raise ValueError(f"{case_id}: expected the scoped startup at the observed commit")
    elif "startup_reading" in plan:
        raise ValueError(f"{case_id}: unexpected startup selection")


def checked_behavior(record, checkout, other):
    plan = deepcopy(record["plan"])
    check_startup(record["id"], plan, checkout)
    reading = plan.pop("reading_plan")
    fingerprint = plan["assurance"]["authority_fingerprint"]
    if fingerprint != reading["authority_fingerprint"]:
        raise ValueError("reading and assurance authority fingerprints differ")
    paths = checkout.verify_fingerprint(fingerprint["sources"], fingerprint["sha256"])
    for fp in (fingerprint, reading["authority_fingerprint"]):
        del fp["sha256"]
        fp["sources"] = paths
    metrics = checked_metrics(record, checkout, reading)
    for group in ("read_now", "conditional"):
        for row in reading[group]:
            if row["origin"] == "skill":
                check_skill_row(row, checkout, other)
            elif row["origin"] != "project":
                raise ValueError(f"unexpected reading origin: {row['origin']}")
    for tool in reading["tool_interfaces"]:
        remove_verified_hash(tool, "implementation_sha256", tool["path"], checkout)
    navigation = reading["project_backend_navigation"]
    if navigation is not None:
        remove_verified_hash(navigation, "source_sha256", navigation["path"], checkout)
        check_skill_row(navigation["authority"], checkout, other)
    return plan, reading, metrics


def project_sync_expected_reading(reference, candidate):
    """Require the current sync sources, including complete state-transition rules."""
    sources = (
        ("core/bootstrap.yaml", {}),
        ("core/hsk_core_policy.md", {}),
        ("core/workflow_router.yaml", {"yaml_paths": ["reading_policy.boundaries"]}),
        ("scripts/README.md", {"headings": ["## 运行时入口与治理"]}),
        ("core/output_contract.yaml", {"yaml_paths": ["scope_boundary", "project_sync"]}),
        ("core/state_transition_contract.yaml", {}),
        ("core/user_execution_contract.yaml", {"yaml_paths": ["solver_backends"]}),
    )
    return [{"path": path, "selectors": selectors, "origin": "skill", "resolution": "exact",
             "fallback_reason": None, "when": None,
             "ranges": expected_ranges(reference, candidate, path, selectors)}
            for path, selectors in sources]


def expect_figure_rows(identifier, before, after, old_observation, new_observation, reference, candidate):
    profiles = {"new_field": "figure_design", "style_current": "figure_style", "mechanism": "mechanism"}
    for group in ("read_now", "conditional"):
        remap_figure_rows(reference, candidate, profiles[identifier], group, before[group], after[group],
                          old_observation[group], new_observation[group],
                          plotting_backend="matlab" if identifier == "style_current" else None, fallback_field=True)


def expect_review_stages(before, after, reference, candidate):
    original, prior_triggers = writing_declarations(reference)
    current, triggers = writing_declarations(candidate)
    prior_order = list(question_conditions(original))
    prior_expected = CURRENT_FALLBACK_TRIGGERS if "current_proof_presentation" in prior_order else PRIOR_FALLBACK_TRIGGERS
    if prior_triggers != prior_expected or triggers != CURRENT_FALLBACK_TRIGGERS:
        raise ValueError("Git writing fallback triggers differ from the registered ordered list")
    expected = expected_review_sequence(original)
    expected_order = list(question_conditions(expected))
    if differences(expected, current) or list(question_conditions(current)) != expected_order:
        raise ValueError("Git writing stages differ from the registered writing and Figure selections")
    for mirror, observed in zip(before, after):
        prior_sequence = mirror["authoring_sequence"]
        if (differences(original, prior_sequence) or list(question_conditions(prior_sequence)) != prior_order
                or mirror["fallback_triggers"] != prior_triggers):
            raise ValueError("reference writing projection differs from its Git authority")
        mirror["authoring_sequence"] = deepcopy(expected)
        mirror["fallback_triggers"] = list(CURRENT_FALLBACK_TRIGGERS)
        order = list(question_conditions(observed["authoring_sequence"]))
        if set(order) == set(expected_order) and order != expected_order:
            raise ValueError("projected question conditions are reordered")


def expect_writing_entry(projections, reference, candidate):
    contracts = [yaml.load(checkout.source(RUNTIME), Loader=LOADER)["template_first_progressive_authoring"]
                 for checkout in (reference, candidate)]
    prior, current = contracts
    for mirror in projections:
        if mirror.get("resource_order_semantics") != prior["resource_order_semantics"]:
            raise ValueError("reference writing entry differs from its Git contract")
        mirror["resource_order_semantics"] = current["resource_order_semantics"]


def compare_case(first, second, baseline, candidate):
    result = {"id": first["id"]}
    try:
        a, ar, am = checked_behavior(first, baseline, candidate)
        b, br, bm = checked_behavior(second, candidate, baseline)
        if first["id"] == "cumcm_writing":
            a["paper_template"] = expected_cumcm_draft(candidate)
            projections = [(plan["writing_runtime"], plan["runtime_plan"]["writing_runtime"],
                            reading["delegated_writing_sequence"]) for plan, reading in ((a, ar), (b, br))]
            expect_review_stages(*projections, baseline, candidate)
            expect_writing_entry(projections[0], baseline, candidate)
            result["current_expectations"] = [
                "shared CUMCM draft with no supplied edition",
                "all three writing projections preserve current section selections, model branches, proof and algorithm evidence",
            ]
        if first["id"] in {"new_field", "style_current", "mechanism"}:
            expect_figure_rows(first["id"], ar, br, first["plan"]["reading_plan"],
                               second["plan"]["reading_plan"], baseline, candidate)
            result["current_expectations"] = [
                "the registered Figure action reads its complete sections and exposes the applicable handbook indices",
            ]
        if first["id"] == "facts_current":
            paths = ("core/writing_reasoning_contract.yaml", "modules/02_model_design.md")
            for expected, actual, observed in zip(ar["read_now"], br["read_now"], second["plan"]["reading_plan"]["read_now"]):
                path = expected["path"]
                if path in paths and actual["path"] == path:
                    if path == "modules/02_model_design.md":
                        if expected["selectors"] not in ({"headings": REFERENCE_MODEL_SYNC_HEADINGS},
                                                         {"headings": MODEL_SYNC_HEADINGS}):
                            raise ValueError("reference framework/revision selector differs from the registered pair")
                        expected["selectors"] = {"headings": MODEL_SYNC_HEADINGS}
                    expected["ranges"] = expected_ranges(baseline, candidate, path, expected["selectors"])
                    actual["ranges"] = observed["ranges"]
            result["current_expectations"] = [
                "framework sync reads the current framework and revision sections plus the selected reasoning rules",
            ]
        if first["id"] == "receipt":
            path = "core/user_execution_contract.yaml"
            for expected, actual, observed in zip(ar["read_now"], br["read_now"], second["plan"]["reading_plan"]["read_now"]):
                if expected["path"] == actual["path"] == path:
                    expected["ranges"] = expected_ranges(baseline, candidate, path, expected["selectors"])
                    actual["ranges"] = observed["ranges"]
            result["current_expectations"] = [
                "receipt reads the complete current solver, assistant and workbook sections with unchanged selectors",
            ]
        if first["id"] == "project_sync":
            ar["read_now"] = project_sync_expected_reading(baseline, candidate)
            for actual, observed in zip(br["read_now"], second["plan"]["reading_plan"]["read_now"]):
                actual["ranges"] = observed["ranges"]
            manifest = yaml.load(candidate.source("core/module_manifest.yaml"), Loader=LOADER)
            for tool in ar["tool_interfaces"]:
                if tool["name"] == "project_sync":
                    tool["rules"] = manifest["utility_gates"]["project_sync"]["rules"]
            result["current_expectations"] = [
                "standalone sync reads current Output and complete State Transition rules",
                "sync tool prose matches its verified manifest; execution fields remain unchanged",
            ]
        versions = (baseline.skill_version, candidate.skill_version)
        result["skill_versions"] = dict(zip(("baseline", "candidate"), versions))
        result["resolver_differences"] = release_differences(a, b, "version", *versions)
        result["reading_differences"] = differences(ar, br)
        result["authority_version_differences"] = authority_differences(
            first["authority_versions"], second["authority_versions"], baseline, candidate)
        result["metrics"] = {key: {"baseline": am[key], "candidate": bm[key], "delta": bm[key] - am[key]}
                             for key in am}
        result["pass"] = not any(result[k] for k in ("resolver_differences", "reading_differences",
                                                      "authority_version_differences"))
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        result.update({"pass": False, "invalid_observation": str(exc)})
    return result


def compare(before, after, baseline, candidate):
    case_ids = [case[0] for case in CASES]
    if any([row["id"] for row in data] != case_ids for data in (before, after)):
        raise ValueError("missing, duplicated or reordered P2 case IDs")
    return [compare_case(first, second, baseline, candidate) for first, second in zip(before, after)]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("baseline", "candidate", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    args = parser.parse_args()
    baseline, candidate = args.baseline.resolve(), args.candidate.resolve()
    first = checkout_identity(baseline, REFERENCE)
    second = checkout_identity(candidate)
    old, new = VerifiedCheckout(baseline, first["commit"]), VerifiedCheckout(candidate, second["commit"])
    before, after = collect(baseline), collect(candidate)
    cases = compare(before, after, old, new)
    checkout_identity(baseline, first["commit"])
    checkout_identity(candidate, second["commit"])
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "p2-baseline-plans.json", before)
    write_json(output / "p2-candidate-plans.json", after)
    drivers = ("current_reading_behavior.py", "reading_plan_observer.py", "reading_plan_cases.py", "reading_numeric_fixture.py",
               "g1a_current_behavior.py", "shared_template_expectations.py")
    report = {"schema_version": 1, "baseline": first, "candidate": second,
              "drivers_sha256": {name: sha256(Path(__file__).with_name(name).read_bytes()) for name in drivers},
              "changed_authority_sources": [p for p in old.authorities if old.blobs[p] != new.blobs.get(p)],
              "pass": all(row["pass"] for row in cases), "cases": cases}
    write_json(output / "p2-comparison.json", report)
    print(json.dumps({"pass": report["pass"], "cases": len(cases), "failed": [c["id"] for c in cases if not c["pass"]],
                      "baseline": first["commit"], "candidate": second["commit"]}))
    if not report["pass"]:
        return 1
    from presentation_reading_observation import compare_presentations
    return 0 if compare_presentations(candidate, output) else 1


if __name__ == "__main__":
    raise SystemExit(main())
