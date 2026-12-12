"""Replay the fixed v11.6.4 requests on the reference checkout or a pinned Batch C candidate."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


BASELINE = "287b4ed0f8a2185750872cd181a2b5674070b9ed"


def measure_startup(root, candidate_commit=None):
    manifest_bytes = (root / "core/full_reading/manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    if candidate_commit:
        from formal_reading import PinnedCorpus
        reader = PinnedCorpus(root, candidate_commit)
    volumes = {}
    for volume in manifest["volumes"]:
        data = (root / volume["path"]).read_bytes()
        if candidate_commit and reader.read(volume["path"])["text"].encode("utf-8") != data:
            raise ValueError(f"Public reader returned different bytes: {volume['path']}")
        if len(data) != volume["bytes"] or sha256(data).hexdigest() != volume["sha256"]:
            raise ValueError(f"Volume differs from manifest: {volume['path']}")
        volumes[volume["path"]] = data
    net = 0
    for source in manifest["sources"]:
        original = (root / source["path"]).read_bytes()
        if sha256(original).hexdigest() != source["sha256"]:
            raise ValueError(f"Changed source: {source['path']}")
        for part in source["parts"]:
            excerpt = original[part["start"]:part["end"]]
            volume = volumes[part["volume"]]
            if (excerpt != volume[part["volume_start"]:part["volume_end"]]
                    or sha256(excerpt).hexdigest() != part["sha256"]):
                raise ValueError(f"Changed excerpt: {source['path']} in {part['volume']}")
            net += len(excerpt)
    return {"sources": len(manifest["sources"]), "body_bytes": net, "volumes": len(volumes),
            "volume_bytes": sum(map(len, volumes.values())), "manifest_bytes": len(manifest_bytes)}


def measure_stage(root, groups):
    seen = defaultdict(set)
    lines_by_path = {}
    sizes = {}
    for stage, rows in groups:
        sizes[stage] = 0
        for row in rows:
            if row["origin"] != "skill":
                continue
            path = row["path"]
            if path not in lines_by_path:
                lines_by_path[path] = (root / path).read_bytes().splitlines(keepends=True)
            lines = lines_by_path[path]
            selected = {i for start, end in row["ranges"] for i in range(start - 1, end)}
            actual = sum(len(lines[i]) for i in selected)
            if actual != row["planned_bytes"]:
                raise ValueError(f"{stage} selected {actual} bytes for {path}, expected {row['planned_bytes']}")
            sizes[stage] += actual
            seen[path].update(selected)
    unique = sum(len(lines_by_path[path][i]) for path, positions in seen.items() for i in positions)
    return {"stages": sizes, "stage_bytes": sum(sizes.values()), "unique_bytes": unique,
            "files": len(seen)}


FIGURE_READS = {
    "new_field": [
        ("candidate_visual_structure_is_being_selected", "templates/figure/chart_selection.md", "## 空间与网络"),
    ],
    "style_current": [
        ("candidate_visual_structure_is_being_selected", "templates/figure/chart_selection.md", "## 配色与线型"),
        ("matlab_plot_api_in_scope", "templates/matlab/README.md", "## MATLAB 配色与排版参数"),
    ],
    "mechanism": [
        ("drawio_backend_selected", "templates/figure/mechanism_drawio_spec.yaml", None),
        ("drawio_source_is_being_generated_or_repaired", "templates/figure/mechanism_drawio_patterns.md", None),
    ],
}


def measure_scenarios(root, project, candidate_commit=None):
    from read_stage import extract, select_sources
    from reading_plan_cases import CASES, build_project
    from resolve_runtime import resolve_runtime

    def read(plan, surface, *, target=None, heading=None, capture=None, **selection):
        rows, _ = select_sources(plan, root, surface, **selection)
        if target is not None:
            rows = [row for row in rows if row["path"] == target]
            if len(rows) != 1:
                raise ValueError(f"Expected one selected source for {target}")
        source_commit = candidate_commit or BASELINE
        actual = []
        for row in rows:
            origin, path = row["origin"], row["path"]
            options = dict(selection, origin=origin, project_root=project, chunk_lines=4096)
            if heading:
                options["heading"] = heading
            first = extract(plan, root, source_commit, surface, path, **options)
            if first["resolution"] != "exact":
                raise ValueError(f"{path}: {first['resolution']}")
            chunks = [first]
            pieces = [first["returned_chunk"]["text"]]
            for index in range(1, first["chunk_count"]):
                part = extract(plan, root, source_commit, surface, path, chunk_index=index, **options)
                chunks.append(part)
                pieces.append(part["returned_chunk"]["text"])
            source = ((project if origin == "project" else root) / path).read_bytes()
            lines = source.splitlines(keepends=True)
            ranges = first["required_ranges"]
            expected = b"".join(b"".join(lines[start-1:end]) for start, end in ranges)
            if (sha256(source).hexdigest() != first["source_identity"]["sha256"]
                    or "".join(pieces).encode("utf-8") != expected
                    or len(expected) != first.get("planned_bytes", row["planned_bytes"])):
                raise ValueError(f"Source read differs from its original bytes: {path}")
            actual.append(dict(row, ranges=ranges, planned_bytes=len(expected)))
            if capture is not None:
                capture.append({"source": row, "actual_bytes": len(expected),
                                "returned_sha256": sha256(expected).hexdigest(), "chunks": chunks})
        return actual

    def count(plan, groups):
        report = measure_stage(root, groups)
        if candidate_commit:
            report["profile"] = plan["reading_plan"]["profile"]
            report["project_bytes"] = sum(row["planned_bytes"] for _, rows in groups
                                          for row in rows if row["origin"] == "project")
        return report

    build_project(root, project, "current")
    common = dict(competition="CUMCM", project_root=project, question="Q1")
    writing = resolve_runtime("latex", **common, request="按国赛 LaTeX 模板撰写问题一的模型建立、求解和结果。")
    initial = read(writing, "read_now")
    results = {}
    for label, condition in (("writing", None), ("writing_dispute", "complex_semantic_dispute")):
        rows = read(writing, "writing_stage", condition=condition,
                    stage_id="question_model_solution_result_validation")
        if candidate_commit and condition:
            path = "core/writing_reasoning_contract.yaml"
            if not any(row["path"] == path and row["planned_bytes"] == (root / path).stat().st_size for row in rows):
                raise ValueError("Mathematical dispute did not load the complete reasoning authority")
        results[label] = count(writing, [("read_now", initial), ("writing_stage", rows)])
    if candidate_commit:
        captured = []
        abstract = read(writing, "writing_stage", stage_id="abstract_title_and_keywords", capture=captured)
        results["abstract_title_and_keywords"] = {
            **count(writing, [("writing_stage", abstract)]), "actual_reads": captured,
        }
    code = resolve_runtime("code_and_solution", **common, request="交付问题一的 Python 主求解代码。",
                           solver_backend="python", preprocessing_decision="not_needed")
    primary_rows = read(code, "read_now")
    if candidate_commit:
        quality = "core/numerical_verification_contract.yaml"
        if code["reading_plan"]["profile"] != "approved_python_primary" or not any(
            row["path"] == quality and row["planned_bytes"] == (root / quality).stat().st_size
            for row in primary_rows
        ):
            raise ValueError("Primary code must load the complete numerical quality contract on the approved route")
    results["primary_code"] = count(code, [("read_now", primary_rows)])
    for label, intent, request, fixture in CASES:
        if label not in FIGURE_READS:
            continue
        arguments = common if fixture == "current" else {"competition": "CUMCM"}
        plan = resolve_runtime(intent, request=request, **arguments)
        groups = [("read_now", read(plan, "read_now"))]
        initial = count(plan, groups)
        for condition, path, heading in FIGURE_READS[label]:
            if not candidate_commit and label == "style_current" and path == "templates/figure/chart_selection.md":
                continue  # The original style action gets its palette guidance from the MATLAB handbook.
            groups.append((path, read(plan, "conditional", target=path, condition=condition)))
            if candidate_commit and heading:
                groups.append((heading, read(plan, "conditional", target=path, heading=heading, condition=condition)))
        complete = count(plan, groups)
        results[label] = complete if candidate_commit else dict(initial, complete_action=complete)
    return results


def check_candidate(root, startup, measurements):
    startup["directory_bytes"] = (root / "core/full_reading/README.md").stat().st_size
    manifest = json.loads((root / "core/full_reading/manifest.json").read_bytes())
    largest = max(volume["bytes"] for volume in manifest["volumes"])
    startup["largest_volume_bytes"] = largest
    if startup["body_bytes"] > 120_000 or startup["volumes"] > 10 or largest > 12_288:
        raise ValueError(f"Public corpus exceeds its budget: {startup}")
    whole_limits = {
        "modules/05_writing/paper_writing_protocol.md": 25_000,
        "modules/02_model_design.md": 20_000,
        "modules/04_figure_evidence.md": 8_000,
    }
    startup["whole_files"] = {}
    for path, ceiling in whole_limits.items():
        actual = (root / path).stat().st_size
        startup["whole_files"][path] = {"bytes": actual, "limit": ceiling}
        if actual > ceiling:
            raise ValueError(f"{path} exceeds its {ceiling}-byte whole-file budget: {actual}")
    for label, baseline in (("new_field", 64_090), ("style_current", 48_179)):
        if measurements[label]["stages"]["read_now"] >= baseline:
            raise ValueError(f"{label} initial read did not fall below its {baseline}-byte baseline")
    limits = {"writing": 60_000, "primary_code": 80_000}
    # Compare new figures and style edits with the complete v11.6.4 actions.
    limits.update(new_field=75_849, style_current=64_826)
    for label, ceiling in limits.items():
        if measurements[label]["stage_bytes"] > ceiling:
            raise ValueError(f"{label} exceeds {ceiling} bytes: {measurements[label]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--candidate-commit", metavar="SHA", help="verify Batch C at this exact commit")
    args = parser.parse_args()
    root = args.checkout.resolve()
    head = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    expected_commit = args.candidate_commit or BASELINE
    if head != expected_commit:
        parser.error(f"Expected {expected_commit}, found {head}")
    subprocess.run(["git", "-C", root, "diff", "--quiet", "HEAD", "--"], check=True)
    sys.path[:0] = [str(root / "scripts"), str(root / "tests"), str(root)]
    startup = measure_startup(root, args.candidate_commit)
    with TemporaryDirectory() as directory:
        measurements = measure_scenarios(root, Path(directory), args.candidate_commit)
    if args.candidate_commit:
        check_candidate(root, startup, measurements)
        print(json.dumps({"candidate": head, "startup": startup, "scenarios": measurements},
                         ensure_ascii=False, indent=2))
        return
    print(json.dumps({"reference": head, "startup": startup, "scenarios": measurements},
                     ensure_ascii=False, indent=2))
    expected = {"writing": 128261, "writing_dispute": 217542, "primary_code": 404388,
                "new_field": 64090, "style_current": 48179, "mechanism": 38390}
    if startup != {"sources": 145, "body_bytes": 1196366, "volumes": 110,
                   "volume_bytes": 1222102, "manifest_bytes": 133694}:
        raise SystemExit("Startup measurement differs from the v11.6.4 baseline")
    full_figures = {key: measurements[key]["complete_action"]["stage_bytes"] for key in FIGURE_READS}
    if full_figures != {"new_field": 75_850, "style_current": 64_827, "mechanism": 48_116}:
        raise SystemExit("Complete Figure actions differ from the v11.6.4 baseline")
    if {k: v["stage_bytes"] for k, v in measurements.items()} != expected:
        raise SystemExit("Stage measurement differs from the v11.6.4 baseline")


if __name__ == "__main__":
    main()
