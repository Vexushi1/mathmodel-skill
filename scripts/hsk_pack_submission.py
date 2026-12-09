#!/usr/bin/env python3
"""Create attested official or reproducibility packages for a modeling project.

Official packages use only a verified competition-profile allowlist. Reproducibility
packages exclude inactive contract-bound analysis artifacts and keep current source/input
dependencies with a deterministic hash manifest. Projects without a current root backend
retain legacy broad backup collection, not modern delivery qualification.
Legacy invocations that omit ``--mode`` retain the historical output-path semantics.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
from submission_requirements import (bound_compile_files, current_analysis_artifacts, expand_required_allowlist,
                                     package_role_inputs, private_package_path, reproducibility_requirements)
from project_transaction import LOCK_RELATIVE_PATH
import stage_code as STAGE_CODE

COMPETITION_PROFILES = ROOT / "config" / "competition_profiles.yaml"
EXCLUDED_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "venv", "submission"}
EXCLUDED_NAMES = {".DS_Store", "Thumbs.db"}
EXCLUDED_ENDINGS = (
    ".aux",
    ".bcf",
    ".bbl",
    ".blg",
    ".log",
    ".out",
    ".toc",
    ".lof",
    ".lot",
    ".run.xml",
    ".synctex.gz",
    ".fdb_latexmk",
    ".fls",
    ".xdv",
)


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def should_exclude(path: Path, root: Path, output: Path) -> bool:
    if path.resolve() == output:
        return True
    relative = path.relative_to(root)
    # The persistent writer lock is coordination state, not reproducible input.
    # Keep other similarly named files and pending journals visible to validation.
    if relative.as_posix() == LOCK_RELATIVE_PATH or private_package_path(relative.as_posix()):
        return True
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return True
    if path.name in EXCLUDED_NAMES:
        return True
    return path.name.endswith(EXCLUDED_ENDINGS)


def load_competition_profiles() -> dict[str, Any]:
    if not COMPETITION_PROFILES.is_file():
        raise SystemExit(f"competition profiles missing: {COMPETITION_PROFILES}")
    return yaml.safe_load(COMPETITION_PROFILES.read_text(encoding="utf-8")) or {}


def resolve_competition(token: str, payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    normalized = token.strip().lower()
    for name, config in (payload.get("profiles") or {}).items():
        aliases = [name, *config.get("aliases", [])]
        if normalized in {str(item).lower() for item in aliases}:
            return name, config
    raise SystemExit(f"unknown competition profile: {token}")


def _expand_allowlist(root: Path, patterns: Iterable[str]) -> list[Path]:
    try:
        return expand_required_allowlist(root, patterns)
    except ValueError as exc:
        raise SystemExit(f"official package refused: {exc}") from exc


def official_files(root: Path, competition: str) -> tuple[list[Path], dict[str, Any]]:
    payload = load_competition_profiles()
    name, config = resolve_competition(competition, payload)
    rules = config.get("edition_rules") or {}
    if rules.get("verification_status") != "verified":
        raise SystemExit(
            f"official package refused: {name} edition rules are not verified; "
            "verify the current competition rules before packaging"
        )
    if not rules.get("verified_at") or not rules.get("source"):
        raise SystemExit(
            f"official package refused: {name} verified edition rules must record verified_at and source"
        )
    patterns = [str(item) for item in (rules.get("submission_files") or [])]
    if not patterns:
        raise SystemExit(f"official package refused: {name} submission_files allowlist is empty")
    files = _expand_allowlist(root, patterns)
    if not files:
        raise SystemExit(f"official package refused: verified allowlist resolved to no project files: {patterns}")
    metadata = {
        "competition_profile": name,
        "rule_verification_status": "verified",
        "rule_verified_at": rules.get("verified_at"),
        "rule_source": rules.get("source"),
        "submission_files_allowlist": patterns,
    }
    return files, metadata


def reproducibility_files(root: Path, output: Path) -> list[Path]:
    root = root.resolve()
    state_path = root / "state/project_state.yaml"
    try:
        state = yaml.safe_load(state_path.read_bytes()) if state_path.is_file() else {}
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise SystemExit("reproducibility package refused: 无法读取project State: " + str(exc)) from exc
    if state is None:
        state = {}
    if not isinstance(state, dict):
        raise SystemExit("reproducibility package refused: project State必须是映射")
    if (state.get("project") or {}).get("evidence_format") == "2.0.0":
        required, issues = reproducibility_requirements(root, state)
        if issues:
            raise SystemExit("复现包缺少验收依据：" + "，".join(issues))
        return [STAGE_CODE._relative_path(root, item) for item in sorted(required)]
    excluded, issues = current_analysis_artifacts(root, state)
    if issues:
        raise SystemExit("reproducibility package refused: " + "; ".join(issues))
    bound, _ = bound_compile_files(root, state)
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if private_package_path(path.relative_to(root).as_posix()):
            continue
        if not path.is_file() or (should_exclude(path, root, output) and path.resolve() not in bound):
            continue
        relative = path.relative_to(root).as_posix()
        try:
            current = STAGE_CODE._relative_path(root, relative)
        except (ValueError, OSError) as exc:
            raise SystemExit(f"reproducibility package refused: {relative}: {exc}") from exc
        if current != output.resolve() and current.relative_to(root).as_posix() not in excluded:
            files.append(current)
    return files


def build_manifest(root: Path, files: Iterable[Path], *, kind: str, metadata: dict[str, Any]) -> dict[str, Any]:
    root = root.resolve()
    records = [
        {"path": path.resolve().relative_to(root).as_posix(), "sha256": sha256_file(path)}
        for path in files
    ]
    return {
        "package_schema_version": "1.0.0",
        "kind": kind,
        **metadata,
        "files": records,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def resolve_output(
    root: Path,
    requested: str | None,
    *,
    mode: str,
    legacy_compat: bool = False,
) -> Path:
    if legacy_compat:
        return Path(requested or "hsk_submission_backup.zip").resolve()

    default_name = "submission/submission.zip" if mode == "official" else "submission/reproducibility.zip"
    raw = Path(requested or default_name)
    output = raw.resolve() if raw.is_absolute() else (root / raw).resolve()
    try:
        output.relative_to(root)
    except ValueError as exc:
        raise SystemExit("explicit --mode package output must remain inside the project root") from exc
    return output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project", nargs="?", default=".")
    parser.add_argument("--mode", choices=["official", "reproducibility"], default=None)
    parser.add_argument("--competition", help="required for official mode; profile name or alias")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    root = Path(args.project).resolve()
    if not root.is_dir():
        raise SystemExit(f"project directory not found: {root}")
    mode = args.mode or "reproducibility"
    legacy_compat = args.mode is None
    output = resolve_output(root, args.output, mode=mode, legacy_compat=legacy_compat)
    output.parent.mkdir(parents=True, exist_ok=True)

    from runtime_assurance import ProjectStateSnapshot
    snapshot = ProjectStateSnapshot.capture(root)
    state = snapshot.payload()
    current = state.get("project", {}).get("evidence_format") == "2.0.0"
    if mode == "official":
        if not args.competition:
            raise SystemExit("--competition is required for --mode official")
        files, metadata = official_files(root, args.competition)
    else:
        files = reproducibility_files(root, output)
        metadata = {
            "competition_profile": None,
            "rule_verification_status": None,
            "rule_verified_at": None,
            "rule_source": None,
            "submission_files_allowlist": None,
        }

    names = {path.relative_to(root).as_posix() for path in files}
    if any(private_package_path(name) for name in names):
        raise SystemExit("提交清单含候选、备份或本地路径映射")
    if current:
        roles, _, restricted = package_role_inputs(root, state)
        if names & restricted:
            raise SystemExit("提交清单含未获分发许可的输入")
        if mode == "reproducibility":
            metadata["input_roles"] = roles
    manifest = build_manifest(root, files, kind=mode, metadata=metadata)
    manifest_bytes = yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False).encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as staged:
        temporary = Path(staged.name)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            for path, record in zip(files, manifest["files"]):
                raw = path.read_bytes()
                if sha256_bytes(raw) != record["sha256"]:
                    raise ValueError(f"组包时文件发生变化：{record['path']}")
                archive.writestr(record["path"], raw)
            archive.writestr("submission_manifest.yaml", manifest_bytes)
        if current and package_role_inputs(root, state)[0] != roles:
            raise ValueError("组包时输入角色发生变化")
        snapshot.assert_current()
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
