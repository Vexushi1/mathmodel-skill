"""Check live G1A observations against independently pinned Git sources."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess

import yaml


REFERENCE = "514acfda7edd1b1f27ee749406a4b0d3fd418446"
STATE_SCHEMA = "core/project_state.schema.yaml"
GROUPS = ("read_now", "conditional")
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


class VerifiedCheckout:
    """Keep one immutable snapshot of each observed tracked file for this comparison."""

    def __init__(self, root, commit):
        self.root = Path(root).resolve(strict=True)

        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args])

        if git("rev-parse", "HEAD").decode().strip() != commit:
            raise ValueError("authority checkout differs from measured commit")
        self.blobs = {}
        for item in git("ls-tree", "-rz", commit).decode("utf-8").split("\0"):
            if item:
                header, path = item.split("\t", 1)
                mode, kind, oid = header.split()
                if mode in {"100644", "100755"} and kind == "blob":
                    self.blobs[path] = oid
        self.observed = {}
        contract = yaml.load(self.source("core/runtime_assurance_contract.yaml"), Loader=LOADER)
        self.authorities = contract["authority_fingerprint"]["ordered_sources"]
        self.skill_version = yaml.load(self.source("core/bootstrap.yaml"), Loader=LOADER)["skill_version"]

    def source(self, path):
        if path not in self.observed:
            if path not in self.blobs:
                raise ValueError(f"untracked or non-file reading source: {path}")
            local = self.root / path
            if local.resolve(strict=True) != local:
                raise ValueError(f"redirected reading source: {path}")
            raw = local.read_bytes()
            # This repository is SHA-1 Git. The observation itself always uses SHA-256.
            blob = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
            if blob != self.blobs[path]:
                raise ValueError(f"working source differs from measured Git tree: {path}")
            self.observed[path] = raw
        return self.observed[path]

    def verify_fingerprint(self, rows, aggregate_sha256):
        paths = [row["path"] for row in rows]
        if not paths or len(paths) != len(set(paths)) or paths != self.authorities:
            raise ValueError("authority fingerprint membership or order differs")
        aggregate = hashlib.sha256()
        for row in rows:
            path = row["path"]
            actual = sha256(self.source(path))
            if row != {"path": path, "sha256": actual}:
                raise ValueError(f"authority fingerprint differs from Git source: {path}")
            aggregate.update(f"{path}\0{actual}\n".encode("utf-8"))
        if aggregate.hexdigest() != aggregate_sha256:
            raise ValueError("aggregate authority fingerprint differs")
        return paths


def yaml_identity(raw):
    # The YAML node tree retains scalar tags, duplicate keys, mapping order and block
    # scalar values. In particular, a '#' inside a literal scalar belongs to its value.
    tree = yaml.compose(raw, Loader=LOADER)
    return sha256(yaml.serialize(tree, canonical=True).encode("utf-8"))


def read_coverage(row, raw):
    """Describe the declared slice using the actual lines of this commit."""
    lines = raw.splitlines(keepends=True)
    ranges = row["ranges"]
    last = 0
    selected = []
    for pair in ranges:
        if (not isinstance(pair, list) or len(pair) != 2 or any(type(i) is not int for i in pair)
                or not last < pair[0] <= pair[1] <= len(lines)):
            raise ValueError(f"invalid reading range: {row['path']}")
        selected.extend(range(pair[0] - 1, pair[1]))
        last = pair[1]
    if not selected:
        raise ValueError(f"empty reading range: {row['path']}")
    selected_set = set(selected)
    selectors = row["selectors"].get("yaml_paths", [])
    if row["resolution"] == "exact" and selectors:
        root = yaml.compose(raw, Loader=LOADER)
        for selector in selectors:
            node = root
            for name in selector.split("."):
                if not isinstance(node, yaml.MappingNode):
                    raise ValueError(f"YAML selector does not traverse a mapping: {selector}")
                matches = [(key, value) for key, value in node.value if key.value == name]
                if len(matches) != 1 or matches[0][0].start_mark.line not in selected_set:
                    raise ValueError(f"missing or ambiguous YAML selector or parent key: {selector}")
                key, node = matches[0]
            last_line, column = node.end_mark.line, node.end_mark.column
            if last_line < len(lines) and lines[last_line].decode("utf-8")[:column].strip():
                last_line += 1
            if not selected_set.issuperset(range(key.start_mark.line, last_line)):
                raise ValueError(f"incomplete YAML selector subtree: {selector}")
    if ranges == [[1, len(lines)]]:
        return "whole_file"
    if not row["selectors"] or row["resolution"] == "whole_file_fallback":
        raise ValueError(f"incomplete full-source read: {row['path']}")
    selected_bytes = b"".join(lines[number] for number in selected)
    # A nested YAML extract retains its ancestor keys. Comparing its parsed source
    # detects missing children and '#' data in a literal scalar, even if offsets move.
    if selectors:
        return yaml_identity(selected_bytes)
    return sha256(selected_bytes)


def current_case(case, checkout, coverage_cache):
    identity = case["source_identity"]
    if identity["skill_version"] != checkout.skill_version:
        raise ValueError("reported skill version differs from measured Git source")
    authority_paths = checkout.verify_fingerprint(identity["sources"], identity["authority_sha256"])
    behavior = deepcopy(case["behavior"])
    for group in GROUPS:
        rows = behavior[group]
        hashes = case["read_source_sha256"][group]
        if len(hashes) != len(rows):
            raise ValueError(f"reading source identity count differs: {case['id']} {group}")
        for row, observed in zip(rows, hashes):
            if row["origin"] != "skill":
                raise ValueError(f"unexpected project read in stateless G1A case: {row['path']}")
            raw = checkout.source(row["path"])
            if sha256(raw) != observed:
                raise ValueError(f"read fingerprint differs from Git source: {row['path']}")
            key = (observed, json.dumps(row, sort_keys=True))
            if key not in coverage_cache:
                coverage_cache[key] = read_coverage(row, raw)
            row["ranges"] = coverage_cache[key]
    return behavior, authority_paths
