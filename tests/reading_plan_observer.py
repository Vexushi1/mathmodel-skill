"""Observe the resolver in each target checkout using the same isolated P2 cases."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml

from reading_plan_cases import CASES, build_project

HERE = Path(__file__).resolve()


def authority_versions(repo):
    """Read exact release carriers without making missing historical files fatal."""
    carriers = {
        "skill": ("core/bootstrap.yaml", "skill_version"),
        "project_state": ("core/project_state.schema.yaml", "version"),
        "claim_consumption": ("core/claim_consumption_contract.yaml", "version"),
        "state_transition": ("core/state_transition_contract.yaml", "version"),
        "writing_reasoning": ("core/writing_reasoning_contract.yaml", "schema_version"),
        "runtime_assurance": ("core/runtime_assurance_contract.yaml", "version"),
        "review_receipt_consumption": ("core/review_receipt_consumption_contract.yaml", "version"),
    }
    versions = {}
    for name, (relative, key) in carriers.items():
        try:
            payload = yaml.safe_load((repo / relative).read_text(encoding="utf-8"))
            versions[name] = str(payload.get(key)) if isinstance(payload, dict) and key in payload else None
        except (OSError, UnicodeError, yaml.YAMLError):
            versions[name] = None
    return versions


def normalize(value, repo, project):
    if isinstance(value, dict):
        return {key: normalize(item, repo, project) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize(item, repo, project) for item in value]
    if isinstance(value, str):
        return value.replace(str(project), "<PROJECT_ROOT>").replace(str(repo), "<SKILL_ROOT>")
    return value


def worker(repo, index):
    sys.path.insert(0, str(repo / "scripts"))
    from resolve_runtime import resolve_runtime
    identifier, intent, request, fixture = CASES[index]
    with tempfile.TemporaryDirectory(prefix="p2-reading-case-") as tmp:
        project = Path(tmp).resolve()
        kwargs = {"competition": "CUMCM", "request": request}
        if fixture:
            build_project(repo, project, fixture)
            kwargs.update(project_root=project, question="Q1")
        plan = resolve_runtime(intent, **kwargs)
        value = normalize(plan, repo, project)
        declared = sum(len((repo / path).read_bytes()) for path in dict.fromkeys(plan["load_order"]))
        return {"id": identifier, "plan": value, "legacy_declared_bytes": declared,
                "authority_versions": authority_versions(repo)}


def collect(repo):
    rows = []
    for index, _ in enumerate(CASES):
        proc = subprocess.run([sys.executable, str(HERE), "--worker", str(repo), str(index)],
                              capture_output=True, text=True, encoding="utf-8", timeout=90)
        if proc.returncode:
            raise RuntimeError(proc.stderr)
        rows.append(json.loads(proc.stdout))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", required=True, nargs=2, metavar=("CHECKOUT", "CASE_INDEX"))
    target, case_index = parser.parse_args().worker
    print(json.dumps(worker(Path(target).resolve(), int(case_index)), ensure_ascii=False))
