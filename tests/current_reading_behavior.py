"""Compare live P2 resolver and reading behavior across two independently verified checkouts."""
from __future__ import annotations

import argparse
import ast
import base64
import csv
from copy import deepcopy
from decimal import Decimal
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import subprocess
import sys

import yaml
import openpyxl

from g1a_current_behavior import (
    LOADER, REFERENCE, RETIRED_FIGURE_TERMINAL_ROLES, RUNTIME_ASSURANCE, RUNTIME_TRANSITION, STATE_SCHEMA,
    VerifiedCheckout, current_figure_terminal_outputs, planner_authority_paths, read_coverage, sha256,
)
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
    for field, path, key, approved in (
        ("project_state", STATE_SCHEMA, "version", ("8.16.0", "9.0.0")),
        ("state_transition", "core/state_transition_contract.yaml", "version", ("1.7.0", "2.0.0")),
        ("claim_consumption", "core/claim_consumption_contract.yaml", "version", ("1.8.0", "2.0.0")),
        ("runtime_assurance", RUNTIME_ASSURANCE, "version", RUNTIME_TRANSITION),
        ("writing_reasoning", "core/writing_reasoning_contract.yaml", "schema_version", ("1.11.0", "2.0.0")),
    ):
        actual = (before.get(field), after.get(field))
        expected = tuple(yaml.load(checkout.source(path), Loader=LOADER)[key]
                         for checkout in (baseline, candidate))
        if actual != expected:
            if field not in deltas:
                deltas.append(field)
        elif actual == approved:
            deltas.remove(field)
    return deltas


def current_artifact_outputs(before, after, reference, candidate, *, project_scoped=False):
    """Project registered output retirements after checking both Git sources."""
    retired = "problem_types_by_subproblem"
    manifests = [yaml.load(checkout.source("core/module_manifest.yaml"), Loader=LOADER)
                 for checkout in (reference, candidate)]
    prior, current = manifests
    # Project observations already contain their selected concrete Figure roles.
    # Only stateless planning exposes the former fixed MATLAB defaults.
    if not project_scoped and "modules/04_figure_evidence.md" in before["modules"]:
        modules = [manifest["modules"]["figure_evidence"] for manifest in manifests]
        routers = [yaml.load(checkout.source("core/workflow_router.yaml"), Loader=LOADER)
                   for checkout in (reference, candidate)]
        if modules[0]["path"] != modules[1]["path"] or modules[0]["path"] != "modules/04_figure_evidence.md":
            raise ValueError("Figure output retirement changes its Git module path")
        pairs = [(modules[0]["outputs"], modules[1]["outputs"]),
                 (routers[0]["routing"]["figures"]["terminal_outputs"],
                  routers[1]["routing"]["figures"]["terminal_outputs"])]
        for old, new in pairs:
            if (not isinstance(old, list) or not isinstance(new, list)
                    or any(not isinstance(role, str) for role in [*old, *new])
                    or new != current_figure_terminal_outputs(old)
                    or any(new.count(role) != 1 for role in RETIRED_FIGURE_TERMINAL_ROLES.values())
                    or any(role in new for role in RETIRED_FIGURE_TERMINAL_ROLES)):
                raise ValueError("Figure output retirement differs from its Git module/router declarations")
        migrated = [any(role in old for role in RETIRED_FIGURE_TERMINAL_ROLES) for old, _ in pairs]
        if (migrated[0] != migrated[1]
                or migrated[0] and any(old.count(role) != 1 for old, _ in pairs
                                       for role in RETIRED_FIGURE_TERMINAL_ROLES)):
            raise ValueError("Figure output retirement is inconsistent across Git module/router declarations")
        output = yaml.load(candidate.source("core/output_contract.yaml"), Loader=LOADER)
        if output["project_sync"]["plotting_backend_contract"]["stage_roles"] != {
            "figure_scripts": {"python": "plot_scripts", "matlab": "matlab_scripts"},
            "preprocessing_plot_script": {
                "python": "preprocessing_python_plot_script", "matlab": "preprocessing_matlab_script"},
        }:
            raise ValueError("Figure output retirement differs from current Git backend roles")
        if migrated[0]:
            observed = [before[field] for field in ("available_after_modules", "available_after_plan",
                                                   "module_terminal_outputs", "terminal_outputs")]
            observed.append(before["runtime_plan"]["terminal_outputs"])
            if any(role in roles for roles in observed for role in RETIRED_FIGURE_TERMINAL_ROLES.values()):
                raise ValueError("reference stateless plan already contains neutral Figure roles")
            for field in ("available_after_modules", "available_after_plan"):
                roles = before[field]
                if (not isinstance(roles, list) or any(not isinstance(role, str) for role in roles)
                        or len(roles) != len(set(roles)) or roles != sorted(roles)):
                    raise ValueError(f"reference {field} must be sorted without duplicates before Figure projection")
                mapped = current_figure_terminal_outputs(roles)
                if len(mapped) != len(set(mapped)):
                    raise ValueError(f"reference {field} mixes retired and neutral Figure roles")
                before[field] = sorted(mapped)
            for field in ("module_terminal_outputs", "terminal_outputs"):
                before[field] = current_figure_terminal_outputs(before[field])
            before["runtime_plan"]["terminal_outputs"] = current_figure_terminal_outputs(
                before["runtime_plan"]["terminal_outputs"])
    old_module, new_module = (manifest["modules"]["problem_audit"] for manifest in manifests)
    if retired in current["artifact_catalog"] or retired in new_module["outputs"]:
        raise ValueError("current Git manifest retains the retired problem audit output")
    for field in ("available_after_modules", "available_after_plan"):
        if retired in after[field]:
            raise ValueError("current plan retains the retired problem audit output")
    if retired not in prior["artifact_catalog"]:
        return
    if (prior["artifact_catalog"][retired] != "旧版题型标签兼容派生输出"
            or retired in current["artifact_catalog"]
            or old_module["path"] != new_module["path"]
            or old_module["outputs"].count(retired) != 1
            or new_module["outputs"] != [name for name in old_module["outputs"] if name != retired]):
        raise ValueError("problem audit output retirement differs from its Git manifests")
    expected_count = int(old_module["path"] in before["modules"])
    for field in ("available_after_modules", "available_after_plan"):
        if before[field].count(retired) != expected_count:
            raise ValueError("reference problem audit output differs from its selected modules")
        if expected_count:
            before[field].remove(retired)


def current_runtime_assurance(before, after, reference, candidate):
    """Check both reported versions before applying the registered envelope change."""
    actual = (before.get("schema_version"), after.get("schema_version"))
    versions = (reference.runtime_version, candidate.runtime_version)
    if actual != versions:
        raise ValueError("runtime assurance schema version differs from its Git authority")
    if versions[0] != versions[1]:
        if versions != RUNTIME_TRANSITION:
            raise ValueError("unregistered runtime assurance version transition")
        before["schema_version"] = versions[1]


def current_classification(before, after, reference, candidate):
    """Verify the reference's derived packs from its taxonomy, then retire that key."""
    key = "legacy_task_packs"
    if key in after:
        raise ValueError("current classification must omit legacy_task_packs")
    if (reference.runtime_version, candidate.runtime_version) != RUNTIME_TRANSITION:
        if key in before:
            raise ValueError("legacy_task_packs has no registered retirement transition")
        return
    taxonomy = yaml.load(reference.source("core/task_taxonomy.yaml"), Loader=LOADER)
    objective, structures = before["objective"], before["structures"]
    if (objective is not None and (not isinstance(objective, str) or objective not in taxonomy["objectives"])):
        raise ValueError("reference objective differs from its Git taxonomy")
    if (not isinstance(structures, list) or any(not isinstance(name, str) or name not in taxonomy["structures"]
                                              for name in structures)
            or len(structures) != len(set(structures))):
        raise ValueError("reference structures differ from its Git taxonomy")
    packs = [] if objective is None else [taxonomy["objectives"][objective]["legacy_pack"]]
    packs.extend(taxonomy["structures"][name]["supplemental_pack"] for name in structures)
    if any(not isinstance(name, str) or not name for name in packs):
        raise ValueError("reference taxonomy pack names must be nonempty strings")
    expected = list(dict.fromkeys(packs))
    if before.get(key) != expected:
        raise ValueError("reference legacy_task_packs differs from its Git taxonomy projection")
    del before[key]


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


def workbook_tables(raw):
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=False)
    try:
        result = {}
        for sheet in book:
            rows = []
            for cells in sheet.iter_rows():
                if any(cell.data_type in {"f", "e"} for cell in cells):
                    raise ValueError("reading fixture contains a formula or Excel error")
                rows.append([cell.value for cell in cells])
            result[sheet.title] = rows
        return result
    finally:
        book.close()


def source_config(raw):
    configs = [ast.literal_eval(node.value) for node in ast.parse(raw.decode("utf-8")).body
               if isinstance(node, ast.Assign) and any(isinstance(name, ast.Name) and name.id == "RUN_CONFIG"
                                                        for name in node.targets)]
    if len(configs) != 1 or not isinstance(configs[0], dict):
        raise ValueError("reading fixture requires one literal RUN_CONFIG")
    return configs[0]


def binary_result_check(tables, stage, costs):
    """Use separability of the binary objective, independently of the enumerator."""
    decision = [int(value < 0) for value in costs]
    optimum = sum((min(value, 0) for value in costs), Decimal(0))

    def number(value):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("fixture result must retain a finite numeric cell")
        return Decimal(str(value))

    if stage == "primary":
        metrics = tables["核心指标"]
        choices = tables["决策变量明细"]
        if (metrics[0] != ["指标", "数值", "单位"] or len(metrics) != 2
                or metrics[1][0] != "目标函数值" or metrics[1][2] != "CNY"
                or number(metrics[1][1]) != optimum
                or choices != [["变量", "取值", "单位"], *[[f"x_{i}", value, "1"] for i, value in enumerate(decision)]]):
            raise ValueError("binary optimum, decision, unit or precision differs from actual inputs")
    else:
        header, *rows = tables["参数敏感性"]
        if len(rows) != 3:
            raise ValueError("binary fixture requires all three cost scales")
        for row, factor in zip(rows, (Decimal("0.8"), Decimal("1"), Decimal("1.2"))):
            if (number(row[header.index("变化值")]) != factor
                    or number(row[header.index("结果指标")]) != optimum * factor
                    or row[header.index("检验ID")] != "SENS-Q1-COST"):
                raise ValueError("sensitivity value, scale, precision or experiment ID differs")
        stability_header, *stability = tables["结论稳定性汇总"]
        if len(stability) != 1 or stability[0][stability_header.index("是否保持")] is not True:
            raise ValueError("positive cost scaling must preserve the binary decision")


def checked_project_materials(record, checkout):
    fixture = next(case[3] for case in CASES if case[0] == record["id"])
    material = record.get("project_evidence")
    if not fixture:
        if material is not None:
            raise ValueError("stateless case contains undeclared project evidence")
        return None
    if material["validation"] != {"primary": [], "analysis": []}:
        raise ValueError("original checkout did not qualify both actual seed workbooks")
    files = {name: base64.b64decode(value, validate=True) for name, value in material["files"].items()}
    accepted = {name: base64.b64decode(value, validate=True) for name, value in material["accepted_workbooks"].items()}
    state = yaml.load(files["state/project_state.yaml"], Loader=LOADER)
    seed = yaml.load(base64.b64decode(material["accepted_state"], validate=True), Loader=LOADER)
    entry, original = state["subproblems"]["Q1"], seed["subproblems"]["Q1"]
    if set(material["accepted_inputs"]) != {row["path"] for row in seed["data"]["sources"]}:
        raise ValueError("accepted input inventory differs from qualified State")
    for name, value in material["accepted_inputs"].items():
        if files[name] != base64.b64decode(value, validate=True):
            raise ValueError("captured input differs from qualified original input")
    inputs = list(csv.DictReader(StringIO(files["data.csv"].decode("utf-8"))))
    if not inputs or any(set(row) != {"x", "y"} for row in inputs):
        raise ValueError("binary fixture input fields differ")
    costs = [Decimal(row["y"]) for row in inputs]
    if any(not value.is_finite() for value in costs):
        raise ValueError("binary fixture has a nonfinite cost")
    current = "templates/code/current/stage_run.py" in checkout.blobs
    version = "2.0.0" if current else "1.1.0"
    if state["project"].get("evidence_format") != ("2.0.0" if current else None):
        raise ValueError("project format differs from the observed checkout")
    business = {"inputs": inputs, "stages": {}}
    identities = {"project_format": state["project"].get("evidence_format"),
                  "state_sha256": sha256(files["state/project_state.yaml"]), "stages": {}}
    digests = {}
    for stage, layer, source_field, code_field in (
        ("primary", "solution_workbook", "code", "primary_code_sha256"),
        ("analysis", "result_analysis_workbook", "result_analysis_code", "analysis_code_sha256"),
    ):
        path, code = entry[layer], entry[source_field]
        tables = workbook_tables(accepted[path])
        receipt = dict(tables.pop("运行配置")[1:])
        config = source_config(files[code])
        digest = sha256(accepted[path])
        if (original[layer] != path or original[source_field] != code
                or receipt["run_receipt_version"] != version or config["run_receipt_protocol_version"] != version
                or receipt["code_sha256"] != sha256(files[code]) or entry[code_field] != receipt["code_sha256"]
                or original["validated_artifact_hashes"][layer] != digest
                or entry["validated_artifact_hashes"][layer] != digest
                or original["solver_execution"][stage]["validated_bundle_sha256"] != receipt["code_bundle_sha256"]):
            raise ValueError(f"{stage}: captured source/receipt differs from qualified State")
        for dependency in config["code_dependencies"]:
            if sha256(files[dependency["path"]]) != dependency["sha256"]:
                raise ValueError("source dependency differs from captured bytes")
        binary_result_check(tables, stage, costs)
        semantic = sha256(json.dumps(tables, ensure_ascii=False, sort_keys=True, allow_nan=False).encode())
        digests[path] = {"accepted": digest, "actual": sha256(files[path]), "semantic": semantic}
        identity_keys = {"run_receipt_version", "run_id", "elapsed_seconds", "code_sha256", "code_bundle_sha256",
                         "data_sha256", "primary_workbook_sha256", "input_members"}
        identities["stages"][stage] = {"workbook_sha256": digest, "workbook_bytes": len(accepted[path]),
                                      "receipt": {key: receipt[key] for key in identity_keys if key in receipt}}
        for key in ("primary_quality_protocol_version", "ordinary_experiment_protocol_version"):
            if key in config and (current or config[key] != "1.0.0"):
                raise ValueError("unexpected overlay format in reading fixture")
            config.pop(key, None)
            receipt.pop(key, None)
        for key in identity_keys:
            receipt.pop(key, None)
        for key in ("run_receipt_protocol_version", "data_paths", "data_sha256", "input_roles",
                    "code_dependencies", "primary_workbook_sha256"):
            config.pop(key, None)
        business["stages"][stage] = {"config": config, "receipt": receipt, "tables": tables}
    return files, state, digests, business, identities


def model_approval_errors(checkout, question, entry):
    """Validate captured State with the same Git endpoint that qualified its plan."""
    checkout.source("scripts/validate_model_approval.py")
    try:
        result = subprocess.run([
            sys.executable, "-X", "utf8", str(Path(__file__).with_name("reading_plan_observer.py")),
            "--model-approval", str(checkout.root), question,
        ], input=json.dumps(entry, ensure_ascii=False), capture_output=True, text=True, encoding="utf-8", timeout=90)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("observed model approval validator did not complete") from exc
    if result.returncode:
        raise ValueError(f"observed model approval validator failed: {result.stderr.strip()}")
    errors = json.loads(result.stdout)
    if not isinstance(errors, list) or any(not isinstance(error, str) for error in errors):
        raise ValueError("observed model approval validator returned no issue list")
    return errors


def check_project_qualification(row, state, checkout):
    if row.get("status") != "verified":
        return
    artifact = row.get("artifact")
    statuses = {
        "accepted_solution_workbook": ("primary_execution_status", "result_quality_status"),
        "accepted_result_analysis_workbook": ("analysis_execution_status", "result_analysis_status"),
    }
    if artifact == "locked_model_spec" or artifact in statuses:
        entry = state["subproblems"][row["scope"]]
        if artifact == "locked_model_spec":
            if (model_approval_errors(checkout, row["scope"], entry)
                    or row["expected_sha256"] != entry["semantic_identity_hash"]
                    or row["actual_sha256"] != entry["semantic_identity_hash"]):
                raise ValueError("verified model qualification conflicts with captured State approval")
        elif tuple(entry.get(field) for field in statuses[artifact]) != ("accepted", "passed"):
            raise ValueError("verified workbook qualification conflicts with captured State status")


def check_project_rows(record, checkout, plan, reading):
    material = checked_project_materials(record, checkout)
    if material is None:
        return None, None
    files, state, workbooks, business, identity = material
    snapshot = reading["project_snapshot"]
    if (snapshot["path"] != "state/project_state.yaml" or snapshot["present"] is not True
            or snapshot["sha256"] != identity["state_sha256"]
            or snapshot["state_generation"] != state["project"]["state_generation"]):
        raise ValueError("project snapshot differs from captured State bytes")
    snapshot["sha256"] = "<verified-project-state>"
    identity["planned_representation_bytes"] = 0
    for group in ("read_now", "conditional"):
        for row in reading[group]:
            if row["origin"] != "project":
                continue
            raw = files[row["path"]]
            if row["sha256"] != sha256(raw):
                raise ValueError("project reading hash differs from captured source bytes")
            row["ranges"] = read_coverage(row, raw)
            original = next(item for item in record["plan"]["reading_plan"][group]
                            if item["origin"] == "project" and item["path"] == row["path"])
            lines = raw.splitlines(keepends=True)
            planned = sum(len(line) for start, end in original["ranges"] for line in lines[start - 1:end])
            if row.pop("source_bytes") != len(raw) or row.pop("planned_bytes") != planned:
                raise ValueError("project read byte count differs from actual ranges")
            if row["path"] == "state/project_state.yaml":
                row["sha256"] = "<verified-project-state>"
                if group == "read_now":
                    identity["planned_representation_bytes"] += planned
    for rows in (plan["assurance"]["artifact_assurance"]["evidence"], reading["project_sources"]):
        for row in rows:
            check_project_qualification(row, state, checkout)
            if row.get("artifact") not in {"accepted_solution_workbook", "accepted_result_analysis_workbook"}:
                continue
            field = row["artifact"].removeprefix("accepted_")
            if row["scope"] != "Q1" or row["path"] != state["subproblems"]["Q1"][field]:
                raise ValueError("artifact evidence names a different question or source")
            observed = workbooks[row["path"]]
            if row["expected_sha256"] != observed["accepted"] or row["actual_sha256"] != observed["actual"]:
                raise ValueError("artifact evidence hash differs from captured State/workbook")
            row["expected_sha256"] = observed["semantic"]
            if observed["actual"] == observed["accepted"]:
                row["actual_sha256"] = observed["semantic"]
    return business, identity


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
    project, project_identity = check_project_rows(record, checkout, plan, reading)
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
    return plan, reading, metrics, project, project_identity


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
        a, ar, am, ap, ai = checked_behavior(first, baseline, candidate)
        b, br, bm, bp, bi = checked_behavior(second, candidate, baseline)
        # Both complete raw fingerprints have passed their own Git checks above.
        paths = planner_authority_paths(a["assurance"]["authority_fingerprint"]["sources"],
                                        b["assurance"]["authority_fingerprint"]["sources"],
                                        baseline, candidate)
        for fingerprint in (a["assurance"]["authority_fingerprint"], ar["authority_fingerprint"]):
            fingerprint["sources"] = list(paths)
        current_runtime_assurance(a["assurance"], b["assurance"], baseline, candidate)
        current_classification(a["classification"], b["classification"], baseline, candidate)
        current_artifact_outputs(
            a, b, baseline, candidate,
            project_scoped=first["project_evidence"] is not None or second["project_evidence"] is not None,
        )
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
        result["project_evidence_differences"] = differences(ap, bp)
        result["execution_identity"] = {"baseline": ai, "candidate": bi, "differences": differences(ai, bi),
                                        "representation_bytes_are_reading_savings": False}
        result["authority_version_differences"] = authority_differences(
            first["authority_versions"], second["authority_versions"], baseline, candidate)
        result["metrics"] = {key: {"baseline": am[key], "candidate": bm[key], "delta": bm[key] - am[key]}
                             for key in am}
        result["pass"] = not any(result[k] for k in ("resolver_differences", "reading_differences",
                                                      "authority_version_differences", "project_evidence_differences"))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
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
