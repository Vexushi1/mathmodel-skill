"""Measure the original v11.6.4 reader from a separate checkout. Run from the candidate."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


BASELINE = "287b4ed0f8a2185750872cd181a2b5674070b9ed"


def measure_startup(root):
    manifest_bytes = (root / "core/full_reading/manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    volumes = {}
    for volume in manifest["volumes"]:
        data = (root / volume["path"]).read_bytes()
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


def measure_scenarios(root, project):
    # Import the fixture, selector and resolver from the verified reference checkout.
    from read_stage import select_sources
    from reading_plan_cases import CASES, build_project
    from resolve_runtime import resolve_runtime

    build_project(root, project, "current")
    common = dict(competition="CUMCM", project_root=project, question="Q1")
    writing = resolve_runtime("latex", **common, request="按国赛 LaTeX 模板撰写问题一的模型建立、求解和结果。")
    initial, _ = select_sources(writing, root, "read_now")
    results = {}
    for label, condition in (("writing", None), ("writing_dispute", "complex_semantic_dispute")):
        rows, _ = select_sources(writing, root, "writing_stage", condition=condition,
                                 stage_id="question_model_solution_result_validation")
        results[label] = measure_stage(root, [("read_now", initial), ("writing_stage", rows)])
    code = resolve_runtime("code_and_solution", **common, request="交付问题一的 Python 主求解代码。",
                           solver_backend="python", preprocessing_decision="not_needed")
    rows, _ = select_sources(code, root, "read_now")
    results["primary_code"] = measure_stage(root, [("read_now", rows)])
    for label, intent, request, fixture in CASES:
        if label in {"new_field", "style_current", "mechanism"}:
            arguments = common if fixture == "current" else {"competition": "CUMCM"}
            plan = resolve_runtime(intent, request=request, **arguments)
            rows, _ = select_sources(plan, root, "read_now")
            results[label] = measure_stage(root, [("read_now", rows)])
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    root = parser.parse_args().checkout.resolve()
    head = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    if head != BASELINE:
        parser.error(f"Reference must be {BASELINE}, found {head}")
    subprocess.run(["git", "-C", root, "diff", "--quiet", "HEAD", "--"], check=True)
    sys.path[:0] = [str(root / "scripts"), str(root / "tests"), str(root)]
    startup = measure_startup(root)
    with TemporaryDirectory() as directory:
        measurements = measure_scenarios(root, Path(directory))
    print(json.dumps({"reference": head, "startup": startup, "scenarios": measurements},
                     ensure_ascii=False, indent=2))
    expected = {"writing": 128261, "writing_dispute": 217542, "primary_code": 404388,
                "new_field": 64090, "style_current": 48179, "mechanism": 38390}
    if startup != {"sources": 145, "body_bytes": 1196366, "volumes": 110,
                   "volume_bytes": 1222102, "manifest_bytes": 133694}:
        raise SystemExit("Startup measurement differs from the v11.6.4 baseline")
    if {k: v["stage_bytes"] for k, v in measurements.items()} != expected:
        raise SystemExit("Stage measurement differs from the v11.6.4 baseline")


if __name__ == "__main__":
    main()
