#!/usr/bin/env python3
"""Return actual stage-reading source text without making any workflow decision.

The resolver and writing runtime remain the only selectors of stages, resources,
project eligibility and gates. This read-only adapter does not execute those gates.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from itertools import groupby
from pathlib import Path
from typing import Any

import yaml

from reading_plan import (
    SourceReader, canonical_rolepaths, describe_resources, reading_profile,
    validate_chunk_coverage, validate_review_rows,
)
from runtime_assurance import ProjectStateSnapshot, authority_fingerprint

ROOT = Path(__file__).resolve().parents[1]
STAGE_SOURCE_DIRS = ("core/", "modules/", "templates/", "packs/", "config/")


def verify_plan_context(root: Path, plan: dict[str, Any], selected_commit: str) -> dict[str, Any] | None:
    """Validate existing plan bindings; never silently re-route an obsolete plan.

    Tiny isolated legacy roots without the registered runtime keep the raw
    source-reader API. A current Skill root cannot opt out by removing plan keys.
    """
    bootstrap_path = root / "core/bootstrap.yaml"
    if not bootstrap_path.is_file():
        if (root / "core/runtime_assurance_contract.yaml").is_file() or (root / ".codex-plugin/plugin.json").is_file():
            raise ValueError("registered Skill bootstrap is missing; reading incomplete")
        return
    bootstrap = yaml.safe_load(bootstrap_path.read_bytes()) or {}
    if (not (bootstrap.get("entrypoints") or {}).get("read_stage")
            and not (root / "core/runtime_assurance_contract.yaml").is_file()):
        return
    reading = plan.get("reading_plan") or {}
    contract = yaml.safe_load((root / "core/runtime_assurance_contract.yaml").read_bytes())
    router = yaml.safe_load((root / "core/workflow_router.yaml").read_bytes())
    sources = contract["authority_fingerprint"]["ordered_sources"]
    current = authority_fingerprint(root, sources)
    if (plan.get("version") != bootstrap.get("skill_version")
            or reading.get("schema_version") != router["reading_policy"]["schema_version"]
            or reading.get("authority_fingerprint") != current
            or (plan.get("assurance") or {}).get("authority_fingerprint") != current):
        raise ValueError("reading plan Authority/version changed; rerun resolve_runtime")
    result = subprocess.run(
        ["git", "-C", str(root), "diff", "--quiet", selected_commit, "--", *sources],
        capture_output=True, check=False,
    )
    if result.returncode:
        raise ValueError("reading plan Authority differs from selected commit; rerun resolve_runtime")
    writing = reading.get("delegated_writing_sequence") or plan.get("writing_runtime")
    if isinstance(writing, dict):
        canonical = yaml.safe_load((root / "core/writing_runtime_contract.yaml").read_bytes())
        if writing.get("authoring_sequence") != canonical["template_first_progressive_authoring"]["stages"]:
            raise ValueError("writing stage selection changed; rerun resolve_runtime")
    return router["reading_policy"].get("profiles", {})


def checkout_commit(root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=False,
    )
    current = result.stdout.strip()
    if result.returncode or not re.fullmatch(r"[0-9a-fA-F]{40}", current):
        raise ValueError("source checkout identity could not be verified")
    return current


def verify_checkout(root: Path, selected_commit: str) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{40}", selected_commit):
        raise ValueError("a full 40-character selected source commit is required")
    current = checkout_commit(root)
    if current.lower() != selected_commit.lower():
        raise ValueError(f"source checkout changed: selected {selected_commit}, current {current}")
    return current


def _stage(plan: dict[str, Any], stage_id: str) -> dict[str, Any]:
    writing = (plan.get("reading_plan") or {}).get("delegated_writing_sequence")
    if not isinstance(writing, dict):
        writing = plan.get("writing_runtime")
    stages = (writing or {}).get("authoring_sequence") or []
    matches = [row for row in stages if row.get("id") == stage_id]
    if len(matches) != 1:
        raise ValueError(f"stage is unavailable or ambiguous: {stage_id}")
    return matches[0]


def _selector_spec(root: Path, resource: str) -> dict[str, Any] | None:
    """Resolve an existing writing-stage source anchor, not a project-fact alias."""
    path, sep, anchor = resource.partition("#")
    path = path.strip()
    if not (path.startswith(STAGE_SOURCE_DIRS)
            and Path(path).suffix.lower() in {".md", ".yaml", ".yml", ".tex"}):
        return None
    spec: dict[str, Any] = {"path": path}
    if not sep:
        return spec
    if Path(path).suffix.lower() in {".yaml", ".yml"}:
        spec["yaml_paths"] = [anchor.replace("/", ".")]
        return spec
    if Path(path).suffix.lower() != ".md":
        return None
    # Writing-stage references include Chinese-numbered, English, v7.x and
    # decimal-numbered headings. Match the *complete* declared anchor to a
    # unique real heading, rather than assuming an ASCII numeric prefix.
    # Punctuation and whitespace are presentation-only (e.g. 三、 versus 三-;
    # v7.20/v8.0.1 versus v7.20-v8.0.1). A collision is never guessed.
    def anchor_key(value: str) -> str:
        return "".join(char.casefold() for char in value if char.isalnum())

    key = anchor_key(anchor)
    if not key:
        raise ValueError(f"empty Markdown heading anchor: {resource}")
    candidate = (root / path).resolve()
    if not candidate.is_relative_to(root.resolve()):
        raise ValueError(f"reading source escapes root: {path}")
    if not candidate.is_file():
        raise FileNotFoundError(candidate)
    lines = candidate.read_text(encoding="utf-8").splitlines()
    headings = []
    for line in lines:
        match = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if match and anchor_key(match.group(2)) == key:
            headings.append(line)
    if len(headings) != 1:
        # Fail safely into existing SourceReader whole-file fallback,
        # not into an unverified substring selection.
        spec["headings"] = [f"missing-unique-anchor-{anchor}"]
    else:
        spec["headings"] = headings
    return spec


def _yaml_anchor_path(entry: Any) -> str | None:
    if isinstance(entry, str):
        path, marker, _ = entry.partition("#")
        path = path.strip()
        if marker and path.startswith(STAGE_SOURCE_DIRS) and Path(path).suffix.lower() in {".yaml", ".yml"}:
            return path
    return None


def select_sources(
    plan: dict[str, Any], root: Path, surface: str, *,
    stage_id: str | None = None, condition: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    reading = plan.get("reading_plan") or {}
    symbolic: list[dict[str, str]] = []
    if surface in {"read_now", "conditional"}:
        if stage_id:
            raise ValueError("stage_id is only valid with the writing_stage surface")
        if surface == "conditional" and not condition:
            # A conditional resource cannot be activated by its mere presence.
            return [], [{"source": "reading_plan.conditional", "status": "unresolved_condition"}]
        rows = reading.get(surface) or []
        selected = [row for row in rows if surface != "conditional" or row.get("when") == condition]
        validate_review_rows(root, selected)
        return selected, symbolic

    if surface != "writing_stage" or not stage_id:
        raise ValueError("writing_stage requires the current stage_id")
    stage = _stage(plan, stage_id)
    entries = list(stage.get("read_now", []))
    if stage_id == "question_model_solution_result_validation":
        preflight = stage.get("before_write_preflight") or {}
        contract = [preflight["contract"]] if preflight.get("contract") else []
        entries = contract + list(preflight.get("read_now", [])) + entries
    branches = stage.get("conditional_reads_before_relevant_passage") or {}
    if condition:
        if condition not in branches:
            raise ValueError(f"unknown writing-stage conditional branch: {condition}")
        entries += list(branches[condition].get("read", []))
        symbolic.append({
            "source": f"writing_runtime.{stage_id}.{condition}",
            "status": "requires_current_project_fact_adjudication",
            "when": str(branches[condition].get("when") or ""),
        })
    elif branches:
        for name, branch in branches.items():
            symbolic.append({
                "source": f"writing_runtime.{stage_id}.{name}",
                "status": "unresolved_condition",
                "when": str(branch.get("when") or ""),
            })
    reader = SourceReader(root)
    candidates = []
    for path, group in groupby(entries, key=_yaml_anchor_path):
        if path is None:
            for entry in group:
                if not isinstance(entry, str):
                    symbolic.append({"source": str(entry), "status": "unresolved_stage_entry"})
                    continue
                spec = _selector_spec(root, entry)
                if spec is None:
                    symbolic.append({"source": entry, "status": "project_fact_or_conditional_input"})
                else:
                    candidates.extend(describe_resources(reader, spec, stage_id=stage_id))
            continue
        specs = [_selector_spec(root, entry) for entry in group]
        anchors = list(dict.fromkeys(key for spec in specs for key in spec["yaml_paths"]))
        rows = describe_resources(reader, {"path": path, "yaml_paths": anchors}, stage_id=stage_id)
        if len(specs) == 1 or all(row["resolution"] == "exact" for row in rows):
            candidates.extend(rows)
        else:
            # Individual lookups preserve the established reason when several anchors fail.
            for spec in specs:
                candidates.extend(describe_resources(reader, spec, stage_id=stage_id))
    selected = reader.consolidate(candidates)
    validate_review_rows(root, selected)
    return selected, symbolic


def verify_writing_source_commit(
    root: Path, row: dict[str, Any], selected_commit: str,
) -> bytes:
    """Bind selected Skill source bytes to the pinned Git commit.

    Keep the compatibility name for existing callers. Every reading surface
    needs this check: a digest captured from the current working tree would
    otherwise compare that tree to itself, allowing dirty files to impersonate
    HEAD even when the plan was built after the source became dirty.
    """
    actual = SourceReader(root).describe({"path": row["path"]})
    if actual["sha256"] != row["sha256"]:
        raise ValueError(f"source SHA-256 differs from reading plan: {row['path']}")
    result = subprocess.run(
        ["git", "-C", str(root), "show", f"{selected_commit}:{row['path']}"],
        capture_output=True, check=False,
    )
    if result.returncode != 0:
        raise ValueError(f"selected commit source could not be verified: {row['path']}")
    if hashlib.sha256(result.stdout).hexdigest() != row["sha256"]:
        raise ValueError(f"source SHA-256 differs from selected commit: {row['path']}")
    return result.stdout


def source_chunks(
    root: Path, row: dict[str, Any], selected_commit: str | None, chunk_lines: int,
    *, project_snapshot: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if chunk_lines < 1:
        raise ValueError("chunk_lines must be positive")
    source = SourceReader(root, str(row.get("origin") or "skill"))
    fresh = source.describe({"path": row["path"]})
    if row.get("sha256") != fresh["sha256"]:
        raise ValueError(f"source SHA-256 differs from reading plan: {row['path']}")
    lines = source.cache[row["path"]][1]
    chunks: list[dict[str, Any]] = []
    for left, right in row["ranges"]:
        if (not isinstance(left, int) or not isinstance(right, int) or left < 1
                or right < left or right > len(lines)):
            raise ValueError("invalid source range in reading plan")
        for start in range(left, right + 1, chunk_lines):
            end = min(start + chunk_lines - 1, right)
            chunks.append({
                "path": row["path"],
                "source_commit": selected_commit,
                "source_sha256": fresh["sha256"],
                "source_blob_sha": None,
                "start_line": start,
                "end_line": end,
                "text": "".join(lines[start - 1:end]),
            })
            if row.get("origin") == "project":
                chunks[-1].update(origin="project", project_root=str(root.resolve()),
                                  project_snapshot=project_snapshot)
    if not chunks:
        raise ValueError("empty source is not a completed reading")
    return chunks


def extract(
    plan: dict[str, Any], root: Path, selected_commit: str, surface: str, path: str,
    *, stage_id: str | None = None, condition: str | None = None,
    chunk_lines: int = 120, chunk_index: int = 0,
    project_root: Path | None = None, origin: str | None = None, heading: str | None = None,
) -> dict[str, Any]:
    verify_checkout(root, selected_commit)
    profiles = verify_plan_context(root, plan, selected_commit)
    rows, symbolic = select_sources(
        plan, root, surface, stage_id=stage_id, condition=condition
    )
    requested_path = Path(path).as_posix()
    candidates = [row for row in rows if Path(row["path"]).as_posix() == requested_path
                  and (origin is None or row.get("origin", "skill") == origin)]
    if len(candidates) != 1:
        raise ValueError(f"required source was not uniquely selected: {path}")
    row = candidates[0]
    if heading is not None and not (
        surface == "conditional" and row.get("origin") == "skill"
        and row.get("selectors") == {"section_index": True}
        and re.fullmatch(r"#{2,6} [^\r\n]+", heading)
    ):
        raise ValueError("--heading requires one exact section from a selected conditional handbook")
    if heading is not None:
        declaration = reading_profile(profiles or {}, plan["reading_plan"].get("profile", ""))
        if not any(spec.get("section_index") is True and spec["path"] == requested_path
                   and spec.get("when") == condition for spec in declaration.get("conditional", [])):
            raise ValueError("handbook path and condition are not registered in the selected profile")
    snapshot = None
    source_root = root
    source_commit = selected_commit
    if row.get("origin") == "project":
        if project_root is None:
            raise ValueError("project source requires --project-root")
        snapshot = ProjectStateSnapshot.capture(project_root)
        context = (plan.get("assurance") or {}).get("context") or {}
        if (not context.get("project_root")
                or snapshot.root != Path(context["project_root"]).resolve()
                or snapshot.describe() != (plan.get("reading_plan") or {}).get("project_snapshot")
                or snapshot.raw is None):
            raise ValueError("project snapshot changed or belongs to another root; rerun resolve_runtime")
        source_root, source_commit = snapshot.root, None
    else:
        expected_source = verify_writing_source_commit(root, row, selected_commit)
        if heading is not None:
            source = SourceReader(root)
            source.seed(row["path"], expected_source)
            row = source.describe({"path": row["path"], "headings": [heading], "when": condition})
            if row["resolution"] != "exact":
                raise ValueError(f"handbook section could not be selected: {row['fallback_reason']}")
    review_binding = validate_review_rows(root, rows)
    if review_binding is not None:
        # Legacy-plan rows cannot invent leaf hashes at extraction time. New
        # plans carry them, and every declared review source plus its sole map
        # must still match the fixed commit, including dirty working trees.
        verify_writing_source_commit(root, review_binding, selected_commit)
        rolepaths = set((canonical_rolepaths(root) or {}).values())
        for current in rows:
            if current["path"] in rolepaths and current is not row:
                verify_writing_source_commit(root, current, selected_commit)
    chunks = source_chunks(source_root, row, source_commit, chunk_lines,
                           project_snapshot=snapshot.describe() if snapshot else None)
    if snapshot is not None:
        snapshot.assert_current()
        project_source = SourceReader(source_root, "project")
        fresh = project_source.describe({"path": row["path"]})
        expected_source = project_source.cache[row["path"]][0]
        if fresh["sha256"] != row["sha256"]:
            raise ValueError("project source changed during reading; rerun resolve_runtime")
    if chunk_index < 0 or chunk_index >= len(chunks):
        raise ValueError("chunk_index out of range")
    emitted = chunks[chunk_index]
    coverage = validate_chunk_coverage(row["ranges"], [emitted], expected_source=expected_source)
    return {
        "status": "source_text_returned_not_stage_or_gate_passed",
        "surface": surface,
        "stage_id": stage_id,
        "condition": condition,
        "source_identity": {
            "path": row["path"], "selected_commit": source_commit,
            "sha256": row["sha256"], "blob_id": None,
            **({"origin": "project", "project_root": str(source_root),
                "project_snapshot": snapshot.describe(), "skill_source_commit": selected_commit}
               if snapshot else {}),
        },
        "resolution": row.get("resolution"),
        "fallback_reason": row.get("fallback_reason"),
        "required_ranges": row["ranges"],
        **({"selected_heading": heading, "planned_bytes": row["planned_bytes"]} if heading else {}),
        "chunk_index": chunk_index,
        "chunk_count": len(chunks),
        "returned_chunk": emitted,
        "remaining_ranges": coverage["missing_ranges"],
        "all_required_ranges_returned_in_this_response": coverage["complete"],
        "coverage_issues": coverage["issues"],
        "unresolved_inputs_or_conditions": symbolic,
        "gate_status": "not_executed_by_reader",
    }


def main() -> int:
    if sys.argv[1:2] == ["formal"]:
        from formal_reading import main as formal_main
        return formal_main(sys.argv[2:], ROOT, verify_checkout)
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="For formal startup without a resolver plan, see: read_stage.py formal --help",
    )
    parser.add_argument("--plan", required=True, type=Path, help="existing resolve_runtime YAML output")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--surface", choices=["read_now", "conditional", "writing_stage"], required=True)
    parser.add_argument("--stage-id")
    parser.add_argument("--condition", help="explicitly adjudicated conditional trigger")
    parser.add_argument("--path", required=True, help="one selected source per tool call")
    parser.add_argument("--heading", help="exact Markdown heading from a selected conditional handbook")
    parser.add_argument("--project-root", type=Path, help="separate root for a planned project source")
    parser.add_argument("--origin", choices=["skill", "project"], help="disambiguate a source path")
    parser.add_argument("--chunk-lines", type=int, default=120)
    parser.add_argument("--chunk-index", type=int, default=0)
    args = parser.parse_args()
    try:
        plan = yaml.safe_load(args.plan.read_text(encoding="utf-8"))
        if not isinstance(plan, dict) or not isinstance(plan.get("reading_plan"), dict):
            raise ValueError("a complete resolver reading_plan is required")
        result = extract(
            plan, args.root.resolve(), args.source_commit, args.surface, args.path,
            stage_id=args.stage_id, condition=args.condition, heading=args.heading,
            chunk_lines=args.chunk_lines, chunk_index=args.chunk_index,
            project_root=args.project_root, origin=args.origin,
        )
    except (ValueError, FileNotFoundError, UnicodeError, yaml.YAMLError) as exc:
        parser.exit(2, f"reading incomplete: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
