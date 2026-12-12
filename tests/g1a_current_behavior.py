"""Check live G1A observations against independently pinned Git sources."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml


REFERENCE = "514acfda7edd1b1f27ee749406a4b0d3fd418446"
STATE_SCHEMA = "core/project_state.schema.yaml"
RUNTIME_ASSURANCE = "core/runtime_assurance_contract.yaml"
LEGACY_PLANNER = "scripts/resolve_workflow.py"
CURRENT_PLANNER = "scripts/workflow_plan.py"
RUNTIME_TRANSITION = ("2.5.0", "3.0.0")
GROUPS = ("read_now", "conditional")
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
RETIRED_STAGE_OUTPUT_PATHS = (
    ("python_scripts", "primary"),
    ("python_scripts", "result_analysis"),
    ("matlab_script",),
    ("base_default_files",),
    ("analysis_required_additional_files",),
    ("two_python_stage_policy", "primary"),
    ("two_python_stage_policy", "result_analysis"),
    ("two_python_stage_policy", "not_required"),
    ("two_python_stage_policy", "no_backwrite"),
    ("two_python_stage_policy", "raw_shared_data_read"),
    ("legacy_compatibility", "result_directory"),
    ("legacy_compatibility", "single_evolving_python"),
    ("legacy_compatibility", "sensitivity_robustness_filename"),
    ("legacy_compatibility", "v7_13_primary_without_verification_id"),
    ("legacy_compatibility", "mode"),
)
RETIRED_FIGURE_TERMINAL_ROLES = {
    "preprocessing_matlab_script": "preprocessing_plot_script",
    "matlab_scripts": "figure_scripts",
}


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
        self.commit = commit
        self.blobs = {}
        for item in git("ls-tree", "-rz", commit).decode("utf-8").split("\0"):
            if item:
                header, path = item.split("\t", 1)
                mode, kind, oid = header.split()
                if mode in {"100644", "100755"} and kind == "blob":
                    self.blobs[path] = oid
        self.observed = {}
        contract = yaml.load(self.source(RUNTIME_ASSURANCE), Loader=LOADER)
        self.authorities = contract["authority_fingerprint"]["ordered_sources"]
        self.runtime_version = contract.get("version")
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


def planner_authority_paths(before, after, reference, candidate):
    """Replace one verified planner path without changing its ordered position."""
    if before != reference.authorities or after != candidate.authorities:
        raise ValueError("authority paths differ from their verified Git contracts")
    versions = (reference.runtime_version, candidate.runtime_version)
    if versions[0] != versions[1] and versions != RUNTIME_TRANSITION:
        raise ValueError("planner authority migration has an unregistered runtime version")
    if (candidate.runtime_version == RUNTIME_TRANSITION[1]
            and (CURRENT_PLANNER not in candidate.blobs or LEGACY_PLANNER in candidate.blobs)):
        raise ValueError("current planner Git tree must contain workflow_plan.py and omit resolve_workflow.py")
    if before == after:
        if versions[0] != versions[1]:
            raise ValueError("planner authority version change requires the registered path replacement")
        if candidate.runtime_version == RUNTIME_TRANSITION[1] and LEGACY_PLANNER in after:
            raise ValueError("current authority fingerprint retains the retired planner")
        return list(before)
    expected = [CURRENT_PLANNER if path == LEGACY_PLANNER else path for path in before]
    if (versions != RUNTIME_TRANSITION
            or before.count(LEGACY_PLANNER) != 1 or CURRENT_PLANNER in before
            or after.count(CURRENT_PLANNER) != 1 or LEGACY_PLANNER in after
            or after != expected):
        raise ValueError("planner authority migration changes version, membership or order")
    return expected


def yaml_identity(raw):
    # The YAML node tree retains scalar tags, duplicate keys, mapping order and block
    # scalar values. In particular, a '#' inside a literal scalar belongs to its value.
    tree = yaml.compose(raw, Loader=LOADER)
    return sha256(yaml.serialize(tree, canonical=True).encode("utf-8"))


def current_figure_terminal_outputs(roles):
    """Replace two retired stateless role values without changing list structure."""
    if not isinstance(roles, list):
        return roles
    return [RETIRED_FIGURE_TERMINAL_ROLES.get(role, role) if isinstance(role, str) else role
            for role in roles]


def current_stage_output_identity(row, raw):
    """Remove registered retired leaves; retain every undeclared child and current field."""
    read_coverage(row, raw)
    lines = raw.splitlines(keepends=True)
    selected = b"".join(line for start, end in row["ranges"] for line in lines[start - 1:end])
    tree = yaml.compose(selected, Loader=LOADER)

    def child(node, name):
        if not isinstance(node, yaml.MappingNode):
            raise ValueError("stage output projection requires a mapping")
        matches = [value for key, value in node.value if key.value == name]
        if len(matches) != 1:
            raise ValueError(f"stage output projection requires one {name}")
        return matches[0]

    per_question = child(tree, "per_question")
    for path in RETIRED_STAGE_OUTPUT_PATHS:
        parent = per_question
        for name in path[:-1]:
            parent = child(parent, name)
        child(parent, path[-1])
        parent.value = [(key, value) for key, value in parent.value if key.value != path[-1]]
    for name in ("python_scripts", "two_python_stage_policy", "legacy_compatibility"):
        node = child(per_question, name)
        if not node.value:
            per_question.value = [(key, value) for key, value in per_question.value if key.value != name]
    return sha256(yaml.serialize(tree, canonical=True).encode("utf-8"))


def state_schema_equivalent(reference_raw: bytes, candidate_raw: bytes) -> bool:
    """Compare every Node after expanding only claim_derivation's disjoint op groups."""
    if reference_raw == candidate_raw:
        return True
    try:
        trees = [yaml.compose(raw, Loader=LOADER) for raw in (reference_raw, candidate_raw)]
        if any(tree is None for tree in trees):
            return trees[0] is None and trees[1] is None
        if yaml.serialize(trees[0], canonical=True) == yaml.serialize(trees[1], canonical=True):
            return True
        tag = "tag:yaml.org,2002:"

        def mapping(node):
            if not isinstance(node, yaml.MappingNode) or node.tag != tag + "map":
                raise ValueError("expected a standard mapping")
            fields = {}
            for key, value in node.value:
                if (not isinstance(key, yaml.ScalarNode) or key.tag != tag + "str"
                        or key.value in fields):
                    raise ValueError("mapping keys must be unique strings")
                fields[key.value] = value
            return fields

        def children(node):
            if isinstance(node, yaml.MappingNode):
                return [child for pair in node.value for child in pair]
            return node.value if isinstance(node, yaml.SequenceNode) else ()

        def strings(node):
            if not isinstance(node, yaml.SequenceNode) or node.tag != tag + "seq" or not node.value:
                raise ValueError("expected a nonempty string sequence")
            values = []
            for item in node.value:
                if not isinstance(item, yaml.ScalarNode) or item.tag != tag + "str" or not item.value:
                    raise ValueError("expected a nonempty string")
                values.append(item.value)
            if len(values) != len(set(values)):
                raise ValueError("string sequence contains duplicates")
            return values

        for tree in trees:
            # Count each incoming edge before pruning revisits, including the root entry.
            incoming, nodes, pending = {}, {}, [tree]
            while pending:
                node = pending.pop()
                identity = id(node)
                incoming[identity] = incoming.get(identity, 0) + 1
                if identity in nodes:
                    continue
                nodes[identity] = node
                pending.extend(children(node))

            # Reordering oneOf cannot preserve pointers into its positions or nested resources.
            for node in nodes.values():
                if not isinstance(node, yaml.MappingNode):
                    continue
                for key, value in node.value:
                    if not isinstance(key, yaml.ScalarNode):
                        continue
                    if key.value in {"$anchor", "$dynamicAnchor", "$dynamicRef",
                                     "$recursiveAnchor", "$recursiveRef"}:
                        raise ValueError("unsupported Schema reference scope")
                    if key.value in {"$ref", "$id"}:
                        if (key.tag != tag + "str" or not isinstance(value, yaml.ScalarNode)
                                or value.tag != tag + "str"):
                            raise ValueError("Schema references must be standard strings")
                        if key.value == "$id" and node is not tree:
                            raise ValueError("nested Schema resource")
                        if key.value == "$ref" and not re.fullmatch(r"#/\$defs/[A-Za-z_][A-Za-z0-9_]*", value.value):
                            raise ValueError("reference does not name a root definition")

            definitions = mapping(tree)["$defs"]
            derivation = mapping(definitions)["claim_derivation"]
            variants = mapping(derivation)["oneOf"]
            if (not isinstance(variants, yaml.SequenceNode) or variants.tag != tag + "seq"
                    or not variants.value):
                raise ValueError("claim_derivation needs a nonempty oneOf")
            target, pending = {}, [variants]
            while pending:
                node = pending.pop()
                if id(node) in target:
                    continue
                target[id(node)] = node
                pending.extend(children(node))
            protected = set(target) | {id(tree), id(definitions), id(derivation)}
            if any(incoming[identity] != 1 for identity in protected):
                raise ValueError("claim_derivation or its ancestors share Nodes")
            for node in target.values():
                if isinstance(node, yaml.MappingNode):
                    mapping(node)
                elif isinstance(node, yaml.SequenceNode):
                    if node.tag != tag + "seq":
                        raise ValueError("nonstandard target sequence")
                elif node.tag not in {tag + name for name in ("str", "int", "float", "bool", "null")}:
                    raise ValueError("nonstandard target scalar")

            expanded, seen = [], set()
            for branch in variants.value:
                fields = mapping(branch)
                kind = fields["type"]
                if (not isinstance(kind, yaml.ScalarNode) or kind.tag != tag + "str"
                        or kind.value != "object" or "op" not in strings(fields["required"])):
                    raise ValueError("each branch must require an object's op")
                operation = mapping(mapping(fields["properties"])["op"])
                if set(operation) == {"const"}:
                    value = operation["const"]
                    if not isinstance(value, yaml.ScalarNode) or value.tag != tag + "str" or not value.value:
                        raise ValueError("op const must be a nonempty string")
                    operations = [value.value]
                elif set(operation) == {"enum"}:
                    operations = strings(operation["enum"])
                else:
                    raise ValueError("op must have only const or enum")
                if seen.intersection(operations):
                    raise ValueError("op groups overlap")
                seen.update(operations)
                for op in operations:
                    copied = deepcopy(branch)
                    # Each complete branch owns its descendants; external aliases stay untouched.
                    op_node = mapping(mapping(copied)["properties"])["op"]
                    op_node.value = [(yaml.ScalarNode(tag + "str", "const"),
                                      yaml.ScalarNode(tag + "str", op))]
                    expanded.append((op, copied))
            variants.value = [branch for _, branch in sorted(expanded)]
        return yaml.serialize(trees[0], canonical=True) == yaml.serialize(trees[1], canonical=True)
    except (KeyError, ValueError, yaml.YAMLError):
        return False


def section_index_ranges(raw, path):
    """Get the full introduction and the real H2–H6 heading lines from committed Markdown."""
    titles = []
    fence = None
    for line_no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        match = re.match(r"^(`{3,}|~{3,})(.*)$", line.strip())
        if match:
            token, tail = match.groups()
            if fence is None:
                fence = token
            elif token.startswith(fence) and not tail.strip():
                fence = None
        elif fence is None and re.match(r"^#{2,6}\s+\S", line):
            titles.append(line_no)
    if not titles:
        raise ValueError(f"no section index headings: {path}")
    ranges = [[1, titles[0]]]
    for line_no in titles[1:]:
        if line_no == ranges[-1][1] + 1:
            ranges[-1][1] = line_no
        else:
            ranges.append([line_no, line_no])
    return ranges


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
    if "section_index" in row["selectors"]:
        if (set(row["selectors"]) != {"section_index"} or row["selectors"]["section_index"] is not True
                or row.get("origin") != "skill" or not row["path"].endswith(".md")
                or not isinstance(row.get("when"), str) or not row["when"].strip()
                or row["resolution"] != "exact"):
            raise ValueError(f"invalid conditional section index: {row['path']}")
        if ranges != section_index_ranges(raw, row["path"]):
            raise ValueError(f"incomplete or expanded section index: {row['path']}")
        return sha256(b"".join(lines[number] for number in selected))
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
            if group != "conditional" and "section_index" in row["selectors"]:
                raise ValueError(f"section index must be conditional: {row['path']}")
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
