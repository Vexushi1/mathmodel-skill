"""Measure the same CUMCM presentation with each commit's legal execution format."""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

import yaml

HERE = Path(__file__).resolve()
DIRECT_BASE = "110c26be9a513b651bc17496c67b383c21fc1d3a"
STAGE = "question_model_solution_result_validation"
REASONING = "core/writing_reasoning_contract.yaml"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], encoding="utf-8").strip()


def check_reasoning_text(raw, chunks, selectors, metadata, condition):
    original = yaml.safe_load(raw)
    received = yaml.safe_load("".join(chunk["text"] for chunk in chunks))
    if condition == metadata["full_condition"]:
        if selectors or received != original:
            raise ValueError("the full branch did not return the complete reasoning contract")
        return
    from shared_template_expectations import PRESENTATION_NODES
    nodes = PRESENTATION_NODES["proof" if metadata["variant"] == "proof" else "algorithm"]
    if selectors != {"yaml_paths": list(nodes)} or received != {node: original[node] for node in nodes}:
        raise ValueError("the presentation branch did not return every expected complete rule")


def observe(repo, project, metadata, condition):
    # In isolated mode the driver and target checkout can reside in different trees.
    sys.path[:0] = [str(repo / "scripts"), str(HERE.parent)]
    from reading_plan_cases import observe_presentation_materials
    from read_stage import extract, select_sources
    from reading_plan import validate_chunk_coverage
    from resolve_runtime import resolve_runtime

    modules = {}
    for module_name in ("resolve_runtime", "read_stage", "reading_plan"):
        file = Path(sys.modules[module_name].__file__).resolve()
        if file.parent != (repo / "scripts").resolve():
            raise ValueError(f"wrong implementation loaded for {module_name}: {file}")
        modules[module_name] = {"path": file.relative_to(repo).as_posix(),
                                "sha256": hashlib.sha256(file.read_bytes()).hexdigest()}
    commit = git(repo, "rev-parse", "HEAD")
    start = perf_counter()
    materials = observe_presentation_materials(project, metadata)
    route_start = perf_counter()
    plan = resolve_runtime("latex", competition="CUMCM", project_root=project,
                           question="Q1", request=metadata["request"])
    tool_seconds = {"resolve_runtime": perf_counter() - route_start, "select_sources": 0.0, "extract": 0.0}
    if plan["writing_runtime"]["mode"] != "compact" or plan["task_code_execution_allowed"] or plan["pause_state"]:
        raise ValueError(f"expected a current compact CUMCM writing route, got pause={plan['pause_state']}")
    evidence = plan["assurance"]["artifact_assurance"]["evidence"]
    current = {}
    for name in ("locked_model_spec", "accepted_solution_workbook"):
        matching = [row for row in evidence if row["artifact"] == name and row["scope"] == "Q1"]
        if len(matching) != 1 or matching[0]["status"] != "verified":
            raise ValueError(f"the resolver did not verify Q1 {name}: {matching}")
        current[name] = matching[0]["status"]
    workbook = next(row for row in evidence if row["artifact"] == "accepted_solution_workbook" and row["scope"] == "Q1")
    file = next(f for f in materials["files"] if f["role"] == "workbook")
    if (workbook["path"], workbook["actual_sha256"]) != (file["path"], file["sha256"]):
        raise ValueError("the resolver and the presentation use different workbooks")
    original = deepcopy(plan)
    sources = []
    coverage = defaultdict(dict)
    surfaces = [("read_now", {}), ("writing_stage", {"stage_id": STAGE, "condition": condition})]
    for surface, options in surfaces:
        select_start = perf_counter()
        rows, pending = select_sources(plan, repo, surface, **options)
        tool_seconds["select_sources"] += perf_counter() - select_start
        if surface == "writing_stage" and not any(
            row["status"] == "requires_current_project_fact_adjudication"
            and row["source"] == f"writing_runtime.{STAGE}.{condition}" for row in pending
        ):
            raise ValueError("selected writing condition lost its project-fact requirement")
        for row in rows:
            path, origin = row["path"], row["origin"]
            raw = ((repo if origin == "skill" else project) / path).read_bytes()
            chunks = []
            options_for_file = dict(options, project_root=project, origin=origin)
            while True:
                read_start = perf_counter()
                data = extract(plan, repo, commit, surface, path, chunk_index=len(chunks), **options_for_file)
                tool_seconds["extract"] += perf_counter() - read_start
                chunk = data["returned_chunk"]
                if (data["gate_status"] != "not_executed_by_reader" or data["coverage_issues"]
                        or chunk["source_commit"] != (commit if origin == "skill" else None)
                        or chunk["source_sha256"] != row["sha256"] or data["required_ranges"] != row["ranges"]):
                    raise ValueError(f"invalid returned chunk for {surface}/{path}")
                chunks.append(chunk)
                if len(chunks) == data["chunk_count"]:
                    break
            verified = validate_chunk_coverage(row["ranges"], chunks, expected_source=raw)
            if not verified["complete"] or verified["byte_verification"] != "verified":
                raise ValueError(f"incomplete or mismatched source {path}: {verified}")
            if surface == "writing_stage" and path == REASONING:
                if row["resolution"] != "exact":
                    raise ValueError("unexpected full-file fallback for the reasoning contract")
                check_reasoning_text(raw, chunks, row["selectors"], metadata, condition)
            for chunk in chunks:
                for number, line in enumerate(chunk["text"].splitlines(keepends=True), chunk["start_line"]):
                    coverage[origin, path][number] = len(line.encode("utf-8"))
            sources.append({
                "surface": surface, "path": path, "origin": origin, "sha256": row["sha256"],
                "selectors": row["selectors"], "ranges": row["ranges"], "resolution": row["resolution"],
                "fallback_reason": row["fallback_reason"], "chunks": len(chunks),
                "chunk_details": [{"start_line": c["start_line"], "end_line": c["end_line"],
                                   "utf8_bytes": len(c["text"].encode("utf-8")),
                                   "sha256": hashlib.sha256(c["text"].encode("utf-8")).hexdigest()} for c in chunks],
                "returned_bytes": sum(len(chunk["text"].encode("utf-8")) for chunk in chunks),
            })
    if plan != original or materials != observe_presentation_materials(project, metadata):
        raise ValueError("the reader changed the plan or its project evidence")
    if not any(row["surface"] == "writing_stage" and row["path"] == REASONING for row in sources):
        raise ValueError("missing reasoning contract in the writing stage")
    return {"commit": commit, "tree": git(repo, "rev-parse", "HEAD^{tree}"), "condition": condition,
            "modules": modules, "materials": materials, "sources": sources, "tool_seconds": tool_seconds,
            "assurance": {"status": plan["assurance"]["status"], "conflicts": plan["assurance"]["context"]["conflicts"]},
            "reading_profile": {key: plan["reading_plan"][key] for key in ("profile", "status", "reasons")},
            "observation_seconds": perf_counter() - start,
            "returned_bytes": {origin: sum(r["returned_bytes"] for r in sources if r["origin"] == origin)
                               for origin in ("skill", "project")},
            "unique_rule_bytes": sum(sum(lines.values()) for (origin, _), lines in coverage.items() if origin == "skill"),
            "verified_project_evidence": current, "pause_state": plan["pause_state"], "gates": plan["pre_delivery_gates"],
            "task_code_execution_allowed": plan["task_code_execution_allowed"]}


def fallback_rows(observation):
    return {(r["surface"], r["path"], r["fallback_reason"]) for r in observation["sources"]
            if r["resolution"] == "whole_file_fallback"}


def business_materials(materials):
    shared = {row["role"]: row["sha256"] for row in materials["files"]
              if row["role"] in {"input", "framework", "body", "entrypoint"}}
    return {"files": shared, **{key: materials[key] for key in (
        "facts", "workbook_cells", "task_code_executed", "synthetic_fixture")}}


def compare_presentations(candidate, output):
    report = {"direct_base": DIRECT_BASE, "candidate": git(candidate, "rev-parse", "HEAD"),
              "drivers_sha256": {name: hashlib.sha256(HERE.with_name(name).read_bytes()).hexdigest()
                                 for name in (HERE.name, "reading_plan_cases.py", "reading_presentation_cases.py",
                                              "reading_numeric_fixture.py", "shared_template_expectations.py")}, "cases": []}
    path = output / "presentation-reading-comparison.json"
    with tempfile.TemporaryDirectory(prefix="presentation-") as tmp:
        work = Path(tmp).resolve()
        baseline = work / "base"
        git(candidate, "worktree", "add", "--detach", str(baseline), DIRECT_BASE)
        try:
            for variant in ("proof", "stepwise", "pseudocode"):
                observations = []
                for repo, key, name in ((baseline, "full_condition", "baseline"), (candidate, "condition", "candidate")):
                    project = work / variant / name
                    project.mkdir(parents=True)
                    prepared = subprocess.run(
                        [sys.executable, "-I", "-B", "-X", "utf8", str(HERE), "--prepare",
                         str(repo), str(project), variant], capture_output=True, text=True, encoding="utf-8")
                    if prepared.returncode:
                        raise RuntimeError(f"{variant}/{name} preparation: {prepared.stderr}")
                    metadata = json.loads(prepared.stdout)
                    run = subprocess.run(
                        [sys.executable, "-I", "-B", "-X", "utf8", str(HERE), str(repo), str(project),
                         json.dumps(metadata, ensure_ascii=True), metadata[key]],
                        capture_output=True, text=True, encoding="utf-8", check=False,
                    )
                    if run.returncode:
                        raise RuntimeError(f"{variant}/{metadata[key]}: {run.stderr}")
                    observations.append(json.loads(run.stdout))
                old, new = observations
                if old["commit"] != DIRECT_BASE or new["commit"] != report["candidate"]:
                    raise ValueError("presentation evidence uses the wrong revisions")
                if business_materials(old["materials"]) != business_materials(new["materials"]):
                    raise ValueError(f"{variant}: mathematical inputs, presentation or numerical results changed")
                for field in ("pause_state", "gates", "task_code_execution_allowed"):
                    if old[field] != new[field]:
                        raise ValueError(f"{variant}: {field} changed")
                saved = old["returned_bytes"]["skill"] - new["returned_bytes"]["skill"]
                passed = saved > 0 and fallback_rows(new) <= fallback_rows(old)
                report["cases"].append({"id": variant, "baseline": old, "candidate": new,
                                        "rule_bytes_saved": saved,
                                        "project_format_bytes_delta": new["returned_bytes"]["project"] - old["returned_bytes"]["project"],
                                        "business_materials_equal": True, "pass": passed})
                path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        finally:
            git(candidate, "worktree", "remove", str(baseline))
    return all(case["pass"] for case in report["cases"])


if __name__ == "__main__":
    if sys.argv[1] == "--prepare":
        repo, project, variant = sys.argv[2:]
        sys.path[:0] = [str(Path(repo) / "scripts"), str(HERE.parent)]
        from reading_plan_cases import build_presentation_project
        print(json.dumps(build_presentation_project(Path(repo), Path(project), variant), ensure_ascii=True))
        raise SystemExit(0)
    repo, project, metadata, condition = sys.argv[1:]
    print(json.dumps(observe(Path(repo), Path(project), json.loads(metadata), condition), ensure_ascii=True))
