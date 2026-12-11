"""Current G1A capture and comparison checks."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v10270_runtime_measurement as MEASURE
import g1a_current_behavior as CURRENT
import shared_template_expectations as EXPECTED

ROOT = Path(__file__).resolve().parents[1]


def _state_schema_pair():
    """Independent small schemas for the Node comparison, without production fixtures."""
    prefix = ("$id: https://example.test/state\nschema_version: 1\ndescription: Stable schema.\n"
              "$defs:\n  claim_derivation:\n    oneOf:\n")
    separate = """    - type: object
      additionalProperties: false
      required: [op, inputs]
      properties:
        op: {const: identity}
        inputs:
          type: array
          minItems: 2
          maxItems: 512
          uniqueItems: true
          items: {type: string, minLength: 1, maxLength: 64, pattern: '^[A-Z]+$'}
    - type: object
      additionalProperties: false
      required: [op, inputs]
      properties:
        op: {const: percent_to_ratio}
        inputs:
          type: array
          minItems: 2
          maxItems: 512
          uniqueItems: true
          items: {type: string, minLength: 1, maxLength: 64, pattern: '^[A-Z]+$'}
"""
    grouped = """    - type: object
      additionalProperties: false
      required: [op, inputs]
      properties:
        op: {enum: [identity, percent_to_ratio]}
        inputs:
          type: array
          minItems: 2
          maxItems: 512
          uniqueItems: true
          items: {type: string, minLength: 1, maxLength: 64, pattern: '^[A-Z]+$'}
"""
    suffix = ("  other:\n    oneOf: [{type: string}, {type: integer}]\n"
              "outside: &external\n  marker: !!int 1\n  required: [a, b]\n"
              "outside_copy: *external\nallOf:\n- $ref: '#/$defs/claim_derivation'\n")
    return prefix + separate + suffix, prefix + grouped + suffix


class EndpointStateProjectionTests(unittest.TestCase):
    def setUp(self):
        self.schema = {
            "version": "9.0.0", "properties": {
                "project": {"required": ["evidence_format"], "properties": {"evidence_format": {"const": "2.0.0"}}},
                "paper_framework": {"additionalProperties": False, "properties": {"proposition_count": {"type": "integer"}}},
                "subproblems": {"additionalProperties": {"additionalProperties": False, "properties": {}}},
            },
        }
        self.base = {
            "project": {"state_generation": 0},
            "paper_framework": {
                "proposition_budget_status": "within_default_budget", "proposition_budget_reason": "",
                "proposition_default_budget": 4, "proposition_count": 0,
                "proposition_status": "not_assessed", "propositions": [],
            },
            "subproblems": {"Q1": {"validation_status": "pending", "result_quality_status": "pending",
                                    "result_analysis_status": "pending", "human_model_approval_status": "pending"}},
        }

    def test_only_registered_pending_defaults_change_and_original_input_is_kept(self):
        original = deepcopy(self.base)
        expected = deepcopy(self.base)
        expected["project"]["evidence_format"] = "2.0.0"
        for key in ("proposition_budget_status", "proposition_budget_reason"):
            del expected["paper_framework"][key]
        del expected["subproblems"]["Q1"]["validation_status"]
        self.assertEqual(MEASURE._endpoint_state_base(self.base, self.schema), expected)
        self.assertEqual(self.base, original)
        self.assertEqual(MEASURE._endpoint_state_base(expected, self.schema), expected)
        prior = deepcopy(self.schema)
        prior["version"] = "8.16.0"
        prior["properties"]["project"]["required"] = []
        self.assertEqual(MEASURE._endpoint_state_base(self.base, prior), original)

    def test_nondefault_or_still_accepted_fields_cannot_be_erased(self):
        changes = (("proposition_budget_status", "justified"), ("proposition_budget_reason", "accepted extension"),
                   ("proposition_count", 1), ("propositions", [{"id": "P5"}]), ("proposition_status", "passed"))
        for key, value in changes:
            base = deepcopy(self.base)
            base["paper_framework"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "proposition defaults"):
                MEASURE._endpoint_state_base(base, self.schema)
        for key in ("validation_status", "result_quality_status", "result_analysis_status"):
            base = deepcopy(self.base)
            base["subproblems"]["Q1"][key] = "passed"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "pending default"):
                MEASURE._endpoint_state_base(base, self.schema)
        for shape, key in (("paper_framework", "proposition_budget_reason"), ("question", "validation_status")):
            schema = deepcopy(self.schema)
            target = (schema["properties"]["paper_framework"] if shape == "paper_framework"
                      else schema["properties"]["subproblems"]["additionalProperties"])
            target["properties"][key] = {"type": "string"}
            with self.subTest(shape=shape), self.assertRaisesRegex(ValueError, "does not retire"):
                MEASURE._endpoint_state_base(self.base, schema)


class StateSchemaEquivalenceTests(unittest.TestCase):
    def test_only_disjoint_target_groups_are_normalized(self):
        before, after = _state_schema_pair()
        swapped = before.replace("const: identity", "const: temporary").replace(
            "const: percent_to_ratio", "const: identity").replace("const: temporary", "const: percent_to_ratio")
        unsupported = before.replace("#/$defs/claim_derivation", "#/$defs/claim_derivation/oneOf/0")
        cases = [
            ("grouping with external aliases", before, after, True),
            ("oneOf and enum ordering", swapped,
             after.replace("[identity, percent_to_ratio]", "[percent_to_ratio, identity]"), True),
            ("same-tree fast path", unsupported, "# comment\n" + unsupported, True),
            ("small legacy fixture", "type: object\n", "# comment\ntype: object\n", True),
            ("empty document", "", after, False),
            ("missing target", "type: object\n", after, False),
            ("wrong root Node", "[]\n", after, False),
            ("wrong definitions Node", "$defs: []\n", after, False),
            ("wrong branch Node", "$defs: {claim_derivation: {oneOf: [false]}}\n", after, False),
        ]
        for name, old, new in (
            ("required order", "[op, inputs]", "[inputs, op]"),
            ("missing op", "[op, inputs]", "[inputs]"),
            ("array minimum", "minItems: 2", "minItems: 1"),
            ("array maximum", "maxItems: 512", "maxItems: 513"),
            ("unique inputs", "uniqueItems: true", "uniqueItems: false"),
            ("string length", "maxLength: 64", "maxLength: 65"),
            ("pattern", "^[A-Z]+$", "^[a-z]+$"),
            ("closed fields", "additionalProperties: false", "additionalProperties: true"),
            ("empty enum", "[identity, percent_to_ratio]", "[]"),
            ("empty op", "[identity, percent_to_ratio]", "['', percent_to_ratio]"),
            ("nonstring op", "[identity, percent_to_ratio]", "[1, percent_to_ratio]"),
            ("duplicate op", "[identity, percent_to_ratio]", "[identity, identity]"),
            ("description", "Stable schema.", "Changed schema."),
            ("version", "schema_version: 1", "schema_version: 2"),
            ("root id", "https://example.test/state", "https://example.test/changed"),
            ("other oneOf", "[{type: string}, {type: integer}]", "[{type: integer}, {type: string}]"),
            ("outside tag", "marker: !!int 1", "marker: !!str 1"),
            ("outside duplicate key", "  marker: !!int 1\n", "  marker: !!int 1\n  marker: !!int 1\n"),
            ("outside list order", "required: [a, b]", "required: [b, a]"),
            ("outside mapping order", "  marker: !!int 1\n  required: [a, b]\n",
             "  required: [a, b]\n  marker: !!int 1\n"),
        ):
            cases.append((name, before, after.replace(old, new, 1), False))
        for name, old, new in (
            ("object type required", "- type: object", "- title: branch"),
            ("op required in both", "required: [op, inputs]", "required: [inputs]"),
            ("extra op constraint", "op: {", "op: {type: string, "),
            ("target duplicate key", "      additionalProperties: false\n",
             "      additionalProperties: false\n      additionalProperties: false\n"),
            ("target sequence tag", "    oneOf:\n", "    oneOf: !variants\n"),
            ("target mapping tag", "op: {", "op: !operation {"),
            ("target key tag", "        op:", "        !key op:"),
        ):
            cases.append((name, before.replace(old, new), after.replace(old, new), False))
        cases.append(("overlapping branches", before.replace("const: percent_to_ratio", "const: identity"),
                      after.replace("[identity, percent_to_ratio]", "[identity]"), False))
        for name, old, new in (
            ("shared definitions", "$defs:\n", "$defs: &target\n"),
            ("shared derivation", "  claim_derivation:\n", "  claim_derivation: &target\n"),
            ("shared oneOf", "    oneOf:\n", "    oneOf: &target\n"),
            ("shared branch", "    - type: object\n", "    - &target\n      type: object\n"),
            ("shared required", "required: [op, inputs]", "required: &target [op, inputs]"),
            ("shared op", "op: {", "op: &target {"),
            ("shared inputs", "        inputs:\n", "        inputs: &target\n"),
        ):
            cases.append((name, before.replace(old, new, 1) + "shared_target: *target\n",
                          after.replace(old, new, 1) + "shared_target: *target\n", False))
        cases.append(("shared scalar", before.replace("const: identity", "const: &target identity", 1)
                      + "shared_target: *target\n",
                      after.replace("[identity, percent_to_ratio]", "[&target identity, percent_to_ratio]")
                      + "shared_target: *target\n", False))
        cases.append(("shared root", "&target\n" + before + "shared_target: *target\n",
                      "&target\n" + after + "shared_target: *target\n", False))
        for reference in ("#/$defs/claim_derivation/oneOf/0", "#/%24defs/claim_derivation",
                          "#/$defs/claim%5Fderivation", "#anchor", "other.yaml#/$defs/claim_derivation"):
            cases.append((reference, before.replace("#/$defs/claim_derivation", reference),
                          after.replace("#/$defs/claim_derivation", reference), False))
        for keyword in ("$anchor", "$dynamicAnchor", "$dynamicRef", "$recursiveAnchor", "$recursiveRef"):
            extra = f"{keyword}: target\n"
            cases.append((keyword, before + extra, after + extra, False))
        for name, old, new in (
            ("nested id", "  other:\n", "  other:\n    $id: nested\n"),
            ("reference key tag", "- $ref:", "- !key $ref:"),
            ("reference value tag", "- $ref: '", "- $ref: !uri '"),
        ):
            cases.append((name, before.replace(old, new), after.replace(old, new), False))
        for name, left, right, expected in cases:
            with self.subTest(case=name):
                self.assertEqual(CURRENT.state_schema_equivalent(left.encode("utf-8"), right.encode("utf-8")), expected)
                self.assertEqual(CURRENT.state_schema_equivalent(right.encode("utf-8"), left.encode("utf-8")), expected)


class CurrentG1ACorpusTests(unittest.TestCase):
    def test_conditional_index_covers_the_introduction_and_only_real_titles(self):
        lines = ["# Handbook", "Read first.", "## Alpha", "Prose.", "````python", "### Fake",
                 "```", "## Also fake", "````", "### Child", "## Beta", "Other prose."]
        raw = ("\n".join(lines) + "\n").encode()
        ranges = [[1, 3], [10, 11]]
        row = {"path": "manual.md", "origin": "skill", "when": "at_plotting",
               "resolution": "exact", "selectors": {"section_index": True}, "ranges": ranges}
        self.assertEqual(CURRENT.read_coverage(row, raw),
                         hashlib.sha256(b"# Handbook\nRead first.\n## Alpha\n### Child\n## Beta\n").hexdigest())
        for override in ({"ranges": [[2, 3], [10, 11]]}, {"ranges": [[1, 3], [11, 11]]},
                         {"ranges": [[1, 3], [6, 6], [10, 11]]}, {"ranges": [[1, 11]]},
                         {"when": None}, {"origin": "project"}, {"path": "manual.yaml"},
                         {"resolution": "whole_file_fallback"}, {"selectors": {"section_index": 1}},
                         {"selectors": {"section_index": True, "headings": ["## Alpha"]}}):
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, "section index"):
                CURRENT.read_coverage({**row, **override}, raw)

    def test_corpus_is_distinct_and_typed(self):
        cases = MEASURE.load_cases(ROOT / "tests/fixtures/v10270_runtime_cases.yaml")
        self.assertGreaterEqual(len(cases), 6)
        self.assertEqual(len({row["id"] for row in cases}), len(cases))
        self.assertFalse(any("expected_actions" in row for row in cases))

    def test_capture_does_not_infer_consumption_from_plan_metrics(self):
        row = MEASURE.measure_one(ROOT, {"id": "example", "request": "请使用 Python 绘图",
                                         "competition": "CUMCM"})
        metrics = row["measurement"]
        self.assertGreater(metrics["resolver_stdout_bytes"], 0)
        self.assertGreater(metrics["planned_skill_read_bytes"], 0)
        self.assertIsNone(metrics["actual_returned_read_bytes"])
        self.assertIsNone(metrics["actual_read_tokens"])
        self.assertNotIn(EXPECTED.MATLAB_README, {source["path"] for source in row["behavior"]["read_now"]})
        matlab = [source for source in row["behavior"]["conditional"] if source["path"] == EXPECTED.MATLAB_README]
        self.assertEqual(len(matlab), 1)
        self.assertEqual((matlab[0]["selectors"], matlab[0]["when"]), ({"section_index": True}, EXPECTED.MATLAB_PLOT_API))


class CurrentG1ATests(unittest.TestCase):
    """Two tiny, independently committed sources keep normal discovery shallow-clone safe."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.reference = Path(directory.name) / "reference"
        self.current = Path(directory.name) / "current"
        self.reference.mkdir()
        self.paths = [CURRENT.STATE_SCHEMA, "core/router.yaml"]
        self.corpus = "tests/fixtures/v10270_runtime_cases.yaml"
        sources = {
            "core/runtime_assurance_contract.yaml": yaml.safe_dump({
                "authority_fingerprint": {"ordered_sources": self.paths}}),
            "core/bootstrap.yaml": "skill_version: 11.4.0\n",
            CURRENT.STATE_SCHEMA: "type: object\nadditionalProperties: false\n",
            "core/router.yaml": "reading:\n  sibling: 3\n  target:\n    flag: true\nnext: end\n",
            self.corpus: "schema_version: 1\ncases: [{id: example, request: figures}]\n",
        }
        for path, content in sources.items():
            target = self.reference / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content.encode())
        self.git(self.reference, "init", "-q")
        self.commit(self.reference)
        self.git(self.reference, "clone", "-q", "--local", ".", str(self.current))
        self.before = self.capture_fixture(self.reference, [[1, 2]], [[1, 1], [3, 4]])
        reference_pin = patch.object(CURRENT, "REFERENCE", self.before["source_commit"])
        reference_pin.start()
        self.addCleanup(reference_pin.stop)

    @staticmethod
    def git(root, *args):
        return subprocess.check_output(
            ["git", "-C", str(root), "-c", "user.name=Test", "-c", "user.email=test@example.org",
             "-c", "core.autocrlf=false", *args]).decode().strip()

    def commit(self, root):
        self.git(root, "add", ".")
        self.git(root, "commit", "-qm", "test fixture")

    def capture_fixture(self, root, schema_ranges, router_ranges):
        hashes = [hashlib.sha256((root / path).read_bytes()).hexdigest() for path in self.paths]
        authorities = yaml.safe_load((root / CURRENT.RUNTIME_ASSURANCE).read_bytes())["authority_fingerprint"]["ordered_sources"]
        authority_hashes = [hashlib.sha256((root / path).read_bytes()).hexdigest() for path in authorities]
        fingerprint = hashlib.sha256()
        for path, digest in zip(authorities, authority_hashes):
            fingerprint.update(f"{path}\0{digest}\n".encode())
        reads = [{"origin": "skill", "path": path, "resolution": "exact", "when": None,
                  "selectors": selectors, "ranges": ranges}
                 for path, selectors, ranges in zip(
                     self.paths, [{}, {"yaml_paths": ["reading.target"]}],
                     [schema_ranges, router_ranges])]
        return {
            "schema_version": 1, "source_commit": self.git(root, "rev-parse", "HEAD"),
            "driver_sha256": hashlib.sha256(Path(MEASURE.__file__).read_bytes()).hexdigest(),
            "cases_sha256": hashlib.sha256((root / self.corpus).read_bytes()).hexdigest(),
            "cases": [{
                "id": "example", "behavior": {"read_now": reads, "conditional": [],
                                              "task_code_execution_allowed": False},
                "source_identity": {
                    "skill_version": "11.4.0", "authority_sha256": fingerprint.hexdigest(),
                    "sources": [{"path": p, "sha256": h} for p, h in zip(authorities, authority_hashes)]},
                "read_source_sha256": {"read_now": hashes, "conditional": []},
            }],
        }

    def compare(self, after):
        return MEASURE.compare_current(self.before, after, self.reference, self.current)

    def test_planner_replacement_requires_both_raw_fingerprints_and_the_same_position(self):
        old, new = CURRENT.LEGACY_PLANNER, CURRENT.CURRENT_PLANNER
        original = [self.paths[0], old, self.paths[1]]
        replacement = [self.paths[0], new, self.paths[1]]

        def capture(root, paths, version, *, retain_old=False):
            if root == self.current and old not in paths:
                (root / old).unlink(missing_ok=True)
                if retain_old:
                    (root / old).write_text("# Retired entrypoint still present.\n", encoding="utf-8")
            for path in paths:
                target = root / path
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("# Independently committed planner fixture.\n", encoding="utf-8")
            (root / CURRENT.RUNTIME_ASSURANCE).write_text(yaml.safe_dump({
                "version": version, "authority_fingerprint": {"ordered_sources": paths},
            }), encoding="utf-8", newline="\n")
            self.commit(root)
            return self.capture_fixture(root, [[1, 2]], [[1, 1], [3, 4]])

        self.before = capture(self.reference, original, "2.5.0")
        after = capture(self.current, replacement, "3.0.0")
        with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]):
            self.assertEqual(self.compare(after)["status"], "pass")
            for side in (0, 1):
                for mutation in ("digest", "aggregate", "membership", "order", "duplicate"):
                    reports = [deepcopy(self.before), deepcopy(after)]
                    identity = reports[side]["cases"][0]["source_identity"]
                    rows = identity["sources"]
                    if mutation == "digest":
                        rows[1]["sha256"] = "0" * 64
                    elif mutation == "aggregate":
                        identity["authority_sha256"] = "0" * 64
                    elif mutation == "membership":
                        rows[1]["path"] = new if side == 0 else old
                    elif mutation == "order":
                        rows.reverse()
                    else:
                        rows.insert(1, deepcopy(rows[1]))
                    with self.subTest(side=side, mutation=mutation), self.assertRaisesRegex(ValueError, "fingerprint"):
                        MEASURE.compare_current(*reports, self.reference, self.current)
            for field, value in (("pause_state", "awaiting_model_approval"),
                                 ("pre_delivery_gates", [{"name": "extra_gate"}]),
                                 ("task_code_execution_allowed", True)):
                changed = deepcopy(after)
                changed["cases"][0]["behavior"][field] = value
                with self.subTest(behavior=field):
                    report = self.compare(changed)
                    self.assertEqual(report["status"], "blocked")
                    self.assertEqual([row["path"] for row in report["cases"][0]["behavior_deltas"]], [field])
            retained = capture(self.current, replacement, "3.0.0", retain_old=True)
            with self.assertRaisesRegex(ValueError, "Git tree must contain workflow_plan.py and omit resolve_workflow.py"):
                self.compare(retained)
            for name, paths, version in (
                ("moved", [new, *self.paths], "3.0.0"),
                ("extra", [*replacement, "core/bootstrap.yaml"], "3.0.0"),
                ("missing", self.paths, "3.0.0"),
                ("retained", original, "3.0.0"),
                ("duplicate", [self.paths[0], new, new, self.paths[1]], "3.0.0"),
                ("other replacement", [self.paths[0], "scripts/other_plan.py", self.paths[1]], "3.0.0"),
                ("unregistered version", replacement, "9.0.0"),
                ("unchanged path with unregistered version", original, "9.0.0"),
            ):
                rejected = capture(self.current, paths, version)
                with self.subTest(source_change=name), self.assertRaisesRegex(ValueError, "authority|planner"):
                    self.compare(rejected)
            self.before = capture(self.reference, replacement, "2.5.0")
            unchanged_paths = capture(self.current, replacement, "3.0.0")
            with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]), \
                    self.assertRaisesRegex(ValueError, "version change requires the registered path replacement"):
                self.compare(unchanged_paths)

    def test_figure_role_retirement_preserves_terminal_membership_and_order(self):
        legacy = ["preprocessing_matlab_script", "preprocessing_figures", "matlab_scripts",
                  "figure_contracts", "approved_figures", "model_paper_framework"]
        current = ["preprocessing_plot_script", "preprocessing_figures", "figure_scripts",
                   "figure_contracts", "approved_figures", "model_paper_framework"]
        self.before["cases"][0]["behavior"]["terminal_outputs"] = legacy
        after = self.capture_fixture(self.current, [[1, 2]], [[1, 1], [3, 4]])
        after["cases"][0]["behavior"]["terminal_outputs"] = current
        self.assertEqual(self.compare(after)["status"], "pass")
        for change, roles in (
            ("retired roles retained", legacy),
            ("retired role mixed back", [*current[:2], "matlab_scripts", *current[3:]]),
            ("public role renamed", [*current[:4], "unapproved_figures", current[5]]),
            ("member omitted", current[:-1]),
            ("member added", [*current, "unexpected_role"]),
            ("member duplicated", [*current, "approved_figures"]),
            ("order changed", list(reversed(current))),
        ):
            with self.subTest(change=change):
                changed = deepcopy(after)
                changed["cases"][0]["behavior"]["terminal_outputs"] = roles
                result = self.compare(changed)
                self.assertEqual(result["status"], "blocked")
                self.assertTrue(all(row["path"].startswith("terminal_outputs")
                                    for row in result["cases"][0]["behavior_deltas"]))

    def test_stage_output_retirement_preserves_every_other_declared_field(self):
        path = "core/output_contract.yaml"
        current = (
            "per_question:\n  question_directory: 问题{中文序号}求解/\n"
            "  solver_scripts:\n    python: {primary: solve.py, result_analysis: analysis.py}\n"
            "    matlab: {primary: solve.m, result_analysis: analysis.m}\n"
            "  mandatory_workbooks: {solution: 求解结果.xlsx}\n"
            "  conditional_workbooks:\n    result_analysis: {path: analysis.xlsx, when: passed}\n"
            "  plot_scripts: {python: plot.py, matlab: plot.m}\n"
            "  stage_policy: {primary: freeze, result_analysis: required_only, not_required: reason}\n"
            "  retained_policy: strict\n"
            "outside: unchanged\n"
        )
        retired = (
            "  python_scripts:\n    primary: solve.py\n    result_analysis: analysis.py\n"
            "  matlab_script: plot.m\n  base_default_files: [solve.py, 求解结果.xlsx, plot.m]\n"
            "  analysis_required_additional_files: [analysis.py, analysis.xlsx]\n"
            "  two_python_stage_policy:\n    primary: freeze\n    result_analysis: required_only\n"
            "    not_required: reason\n    no_backwrite: true\n    raw_shared_data_read: conditional\n"
            "  legacy_compatibility:\n    result_directory: 结果数据表/问题{中文序号}/\n"
            "    single_evolving_python: root Python\n"
            "    sensitivity_robustness_filename: old analysis.xlsx\n"
            "    v7_13_primary_without_verification_id: read_only\n    mode: read_only\n"
        )
        original = current.replace("per_question:\n", "per_question:\n" + retired, 1)

        def capture(root, content):
            (root / path).write_bytes(content.encode("utf-8"))
            self.commit(root)
            report = self.capture_fixture(root, [[1, 2]], [[1, 1], [3, 4]])
            case = report["cases"][0]
            case["behavior"]["read_now"].append({
                "path": path, "origin": "skill", "resolution": "exact", "when": None,
                "selectors": {"yaml_paths": ["per_question"]},
                "ranges": [[1, len(content.splitlines()) - 1]],
            })
            case["read_source_sha256"]["read_now"].append(hashlib.sha256(content.encode()).hexdigest())
            return report

        self.before = capture(self.reference, original)
        with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]):
            after = capture(self.current, current)
            self.assertEqual(self.compare(after)["status"], "pass")
            for name, content in (
                ("retired fields retained", original),
                ("current output renamed", current.replace("求解结果.xlsx", "其他结果.xlsx")),
                ("current analysis policy changed", current.replace("required_only", "always")),
                ("current solver mapping removed", current.replace(
                    "    matlab: {primary: solve.m, result_analysis: analysis.m}\n", "")),
                ("unrelated policy changed", current.replace("retained_policy: strict", "retained_policy: relaxed")),
            ):
                with self.subTest(change=name):
                    rejected = self.compare(capture(self.current, content))
                    self.assertEqual((rejected["status"], rejected["unapproved_delta_count"]), ("blocked", 1))
            after = capture(self.current, current)
            after["cases"][0]["behavior"]["read_now"][-1]["ranges"][0][1] -= 1
            with self.assertRaisesRegex(ValueError, "incomplete YAML"):
                self.compare(after)
        for group in ("python_scripts", "two_python_stage_policy", "legacy_compatibility"):
            with self.subTest(unregistered_group_child=group):
                extra = "    unregistered_policy: keep\n"
                reference_with_extra = original.replace(f"  {group}:\n", f"  {group}:\n" + extra, 1)
                current_with_extra = current.replace(
                    "per_question:\n", f"per_question:\n  {group}:\n" + extra, 1)
                self.before = capture(self.reference, reference_with_extra)
                with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]):
                    self.assertEqual(self.compare(capture(self.current, current_with_extra))["status"], "pass")
                    rejected = self.compare(capture(self.current, current))
                    self.assertEqual((rejected["status"], rejected["unapproved_delta_count"]), ("blocked", 1))

    def test_schema_regrouping_keeps_verified_sources_and_behavior_strict(self):
        separate, grouped = _state_schema_pair()
        for root, source in ((self.reference, separate), (self.current, grouped)):
            (root / CURRENT.STATE_SCHEMA).write_bytes(source.encode("utf-8"))
            self.commit(root)
        router_ranges = [[1, 1], [3, 4]]
        self.before = self.capture_fixture(self.reference, [[1, len(separate.splitlines())]], router_ranges)
        with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]):
            after = self.capture_fixture(self.current, [[1, len(grouped.splitlines())]], router_ranges)
            result = self.compare(after)
            self.assertEqual((result["status"], result["unapproved_delta_count"]), ("pass", 0))
            self.assertFalse(result["state_schema_semantics_changed"])
            self.assertNotEqual(CURRENT.yaml_identity(separate.encode("utf-8")),
                                CURRENT.yaml_identity(grouped.encode("utf-8")))
            self.assertNotEqual(result["cases"][0]["source_identity_before"],
                                result["cases"][0]["source_identity_after"])
            baseline_report = self.current.parent / "baseline.json"
            candidate_report = self.current.parent / "candidate.json"
            output = self.current.parent / "comparison.json"
            baseline_report.write_bytes(json.dumps(self.before).encode("utf-8"))
            argv = ["measure", "compare-current", "--baseline-report", str(baseline_report),
                    "--candidate-report", str(candidate_report), "--reference-root", str(self.reference),
                    "--source-root", str(self.current), "--output", str(output)]
            for name, consumer, pause, status, failures in (
                ("consumer passed", {"status": "pass", "issues": []}, False, "pass", 0),
                ("consumer mismatch", {"status": "blocked", "issues": ["value differs", "source differs"]},
                 False, "blocked", 2),
                ("consumer fixture missing", {"status": "blocked", "issues": ["missing consumer fixture"]},
                 False, "blocked", 1),
                ("existing pause remains", {"status": "pass", "issues": []}, True, "blocked", 1),
            ):
                candidate = deepcopy(after)
                if pause:
                    candidate["cases"][0]["behavior"]["pause_state"] = "awaiting_model_approval"
                candidate_report.write_bytes(json.dumps(candidate).encode("utf-8"))
                with self.subTest(cli=name), patch.object(sys, "argv", argv), \
                        patch.object(MEASURE, "measure_state_consumers", return_value=consumer) as measure, \
                        patch("builtins.print"):
                    self.assertEqual(MEASURE.main(), int(status == "blocked"))
                measure.assert_called_once_with(self.before, candidate, self.reference, self.current)
                saved = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual((saved["status"], saved["unapproved_delta_count"]), (status, failures))
                self.assertEqual(saved["state_consumers"], consumer)
                self.assertFalse(saved["state_schema_semantics_changed"])
            for field, value in (("pause_state", "awaiting_model_approval"),
                                 ("pre_delivery_gates", [{"name": "extra_gate"}]),
                                 ("task_code_execution_allowed", True)):
                broken = deepcopy(after)
                broken["cases"][0]["behavior"][field] = value
                with self.subTest(behavior=field):
                    rejected = self.compare(broken)
                    self.assertEqual((rejected["status"], rejected["unapproved_delta_count"]), ("blocked", 1))
                    self.assertFalse(rejected["state_schema_semantics_changed"])
                    self.assertEqual(rejected["cases"][0]["behavior_deltas"][0]["path"], field)
            forged = deepcopy(after)
            forged["cases"][0]["read_source_sha256"]["read_now"][0] = "0" * 64
            with self.assertRaisesRegex(ValueError, "read fingerprint"):
                self.compare(forged)
            incomplete = deepcopy(after)
            incomplete["cases"][0]["behavior"]["read_now"][0]["ranges"][0][1] -= 1
            with self.assertRaisesRegex(ValueError, "incomplete full-source"):
                self.compare(incomplete)
            for name, source in (("outside target", grouped.replace("Stable schema.", "Changed schema.")),
                                 ("inside target", grouped.replace("maxItems: 512", "maxItems: 511"))):
                (self.current / CURRENT.STATE_SCHEMA).write_bytes(source.encode("utf-8"))
                self.commit(self.current)
                changed = self.capture_fixture(self.current, [[1, len(source.splitlines())]], router_ranges)
                with self.subTest(constraint=name):
                    rejected = self.compare(changed)
                    self.assertEqual((rejected["status"], rejected["unapproved_delta_count"]), ("blocked", 1))
                    self.assertTrue(rejected["state_schema_semantics_changed"])
            (self.current / CURRENT.STATE_SCHEMA).write_bytes(grouped.encode("utf-8"))
            with self.assertRaisesRegex(ValueError, "working source differs"):
                self.compare(changed)

    def test_word_review_requires_complete_protocol_for_same_and_changed_blob(self):
        headings = list(EXPECTED.REVIEW_PROTOCOL_HEADINGS)
        figure_section = "## 让图表参与论证"
        old_headings = [heading for heading in headings if heading != figure_section]
        original = "# Protocol fixture\nGlobal applicability.\n## 0. Unselected\nOutside review.\n"
        for heading in headings:
            if heading == "### 连接段落与各问":
                original += "## 连接段落和章节\nScope of the local and assembled handoff.\n"
            original += heading + "\nCurrent rule.\n"
            if heading == "### 连接段落与各问":
                original += "### 核对装配后的章节交接\nConditional source.\n"
            if heading == figure_section:
                original += "### Current figure placement\nWord caption rule.\nAccepted value and unit rule.\n"
        original += "## 17. Unselected\nOutside review.\n"
        for root in (self.reference, self.current):
            path = root / EXPECTED.PROTOCOL
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(original.encode("utf-8"))
            (root / self.corpus).write_bytes(
                b"schema_version: 1\ncases: [{id: review_word_readonly, request: review}]\n")
            router = root / "core/router.yaml"
            selection = old_headings if root == self.reference else headings
            router.write_bytes(router.read_bytes() + yaml.safe_dump(
                {"review_protocol": selection}, allow_unicode=True).encode("utf-8"))
            self.commit(root)

        def fixture_ranges(raw, selected_headings):
            # The handoff body is an H3 sibling. Include its parent preamble and omit its other child.
            lines = raw.decode("utf-8").splitlines()
            boundaries = [i for i, line in enumerate(lines) if line.startswith("## ")]
            selected = set(range(boundaries[0]))
            for heading in selected_headings:
                start = lines.index(heading)
                if heading.startswith("### "):
                    parent = max(i for i in boundaries if i < start)
                    selected.update(range(parent, start))
                    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(("## ", "### ")))
                else:
                    end = next((i for i in boundaries if i > start), len(lines))
                selected.update(range(start, end))
            ranges = []
            for index in sorted(selected):
                if ranges and index == ranges[-1][1]:
                    ranges[-1][1] = index + 1
                else:
                    ranges.append([index + 1, index + 1])
            return ranges

        def capture(root, selected_headings):
            report = self.capture_fixture(root, [[1, 2]], [[1, 1], [3, 4]])
            case = report["cases"][0]
            case["id"] = "review_word_readonly"
            case["behavior"].update(load_order=list(EXPECTED.WORD_REVIEW_LOAD),
                                    writing_mode=None, writing_stage_ids=[])
            raw = (root / EXPECTED.PROTOCOL).read_bytes()
            case["behavior"]["read_now"].append({
                "path": EXPECTED.PROTOCOL, "origin": "skill", "resolution": "exact", "when": None,
                "selectors": {"headings": list(selected_headings)},
                "ranges": fixture_ranges(raw, selected_headings),
            })
            case["read_source_sha256"]["read_now"].append(hashlib.sha256(raw).hexdigest())
            return report

        def expected_ranges(reference, candidate, path, selectors):
            self.assertEqual(path, EXPECTED.PROTOCOL)
            self.assertEqual(set(selectors), {"headings"})
            return fixture_ranges(candidate.source(path), selectors["headings"])

        self.before = capture(self.reference, old_headings)
        # The fixture isolates this read_now row; its conditional contract is explicitly empty.
        with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]), \
                patch.object(EXPECTED, "word_review_expected", return_value=[]), \
                patch.object(EXPECTED, "expected_ranges", side_effect=expected_ranges):
            for changed in (False, True):
                if changed:
                    path = self.current / EXPECTED.PROTOCOL
                    path.write_bytes(original.replace("Word caption rule.",
                                                     "Current Word caption rule.\nCurrent reference rule.").encode("utf-8"))
                    self.commit(self.current)
                after = capture(self.current, headings)
                self.assertEqual(
                    self.before["cases"][0]["read_source_sha256"]["read_now"][-1]
                    == after["cases"][0]["read_source_sha256"]["read_now"][-1], not changed,
                )
                with self.subTest(changed_blob=changed):
                    self.assertEqual(self.compare(after)["status"], "pass")
                for mutation in ("omit_figure_section", "truncate_figure_section", "selector", "selector_order",
                                 "when", "other_source_order", "pause", "gate", "execution"):
                    broken = deepcopy(after)
                    case = broken["cases"][0]
                    behavior = case["behavior"]
                    row = behavior["read_now"][-1]
                    raw = (self.current / EXPECTED.PROTOCOL).read_bytes()
                    if mutation == "omit_figure_section":
                        row["selectors"]["headings"].remove(figure_section)
                        row["ranges"] = fixture_ranges(raw, row["selectors"]["headings"])
                    elif mutation == "truncate_figure_section":
                        # Keep the section heading, but omit its final substantive line.
                        omitted = raw.decode("utf-8").splitlines().index("## 撰写固定格式摘要")
                        row["ranges"] = [part for start, end in row["ranges"]
                                         for part in ([[start, omitted - 1], [omitted + 1, end]]
                                                      if start <= omitted <= end else [[start, end]])
                                         if part[0] <= part[1]]
                    elif mutation == "selector":
                        row["selectors"]["headings"][-1] = "## 17. Unselected"
                    elif mutation == "selector_order":
                        row["selectors"]["headings"].reverse()
                    elif mutation == "when":
                        row["when"] = "current_cumcm_review"
                    elif mutation == "other_source_order":
                        behavior["read_now"][:2] = reversed(behavior["read_now"][:2])
                        hashes = case["read_source_sha256"]["read_now"]
                        hashes[:2] = reversed(hashes[:2])
                    elif mutation == "pause":
                        behavior["pause_state"] = "awaiting_model_approval"
                    elif mutation == "gate":
                        behavior["pre_delivery_gates"] = [{"name": "model_approval"}]
                    else:
                        behavior["task_code_execution_allowed"] = True
                    with self.subTest(changed_blob=changed, mutation=mutation):
                        self.assertEqual(self.compare(broken)["status"], "blocked")

    def test_figure_reads_require_current_complete_sources_and_exact_conditions(self):
        identifiers = ("pure_python_figures", "explicit_figure_scope", "review_word_readonly")
        review = EXPECTED.REVIEW_FIGURE_HEADINGS
        old_review = [heading for heading in EXPECTED.PRIOR_REVIEW_FIGURE_HEADINGS
                      if heading != EXPECTED.PRIOR_PUBLICATION_HEADING]
        profiles = {
            current: EXPECTED.figure_profile_specs("figure_design", current=current, matlab_api=current)
            for current in (False, True)
        }
        enhancement_path = "templates/figure/figure_enhancement_patterns.md"
        resources = {}
        for specs in profiles.values():
            for rows in specs.values():
                for path, selectors, _ in rows:
                    titles = resources.setdefault(path, [])
                    for heading in selectors.get("headings", []):
                        if heading not in titles:
                            titles.append(heading)
        for heading in [*old_review, *review, EXPECTED.MECHANISM_HEADING]:
            if heading not in resources[EXPECTED.FIGURE]:
                resources[EXPECTED.FIGURE].append(heading)
        resources.setdefault(EXPECTED.MECHANISM_QA, ["## QA"])
        for root in (self.reference, self.current):
            for path, headings in resources.items():
                # Put the old and current sections in both trees for the router-only case.
                # Each menu lists headings of unselected sections, but never their body.
                fixture = "# Fixture\n适用范围与上下文。\n## Unselected\nOutside selection.\n"
                for heading in [*headings, "## Example"]:
                    fixture += f"{heading}\n完整当前规则。\n### {heading[3:]} child condition\n保留子级条件和规则。\n"
                fixture += "## Outside\nNot selected.\n"
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(fixture, encoding="utf-8")
            (root / self.corpus).write_text(yaml.safe_dump({
                "schema_version": 1, "cases": [{"id": name, "request": "figures"} for name in identifiers],
            }), encoding="utf-8")
            router = root / "core/router.yaml"
            router.write_bytes(router.read_bytes() + yaml.safe_dump({
                "review_figure": old_review if root == self.reference else review,
                "matlab_condition": None if root == self.reference else EXPECTED.MATLAB_PLOT_API,
            }, allow_unicode=True).encode("utf-8"))
            self.commit(root)

        def fixture_ranges(raw, selectors):
            lines = raw.decode("utf-8").splitlines()
            if not selectors:
                return [[1, len(lines)]]
            boundaries = [i for i, line in enumerate(lines) if line.startswith("## ")]
            selected = set(range(boundaries[0]))
            if selectors.get("section_index"):
                selected.update(index for index, line in enumerate(lines) if line.startswith(("## ", "### ")))
            else:
                for heading in selectors["headings"]:
                    start = lines.index(heading)
                    end = next((i for i in boundaries if i > start), len(lines))
                    selected.update(range(start, end))
            ranges = []
            for index in sorted(selected):
                if ranges and index == ranges[-1][1]:
                    ranges[-1][1] = index + 1
                else:
                    ranges.append([index + 1, index + 1])
            return ranges

        def row(root, path, selectors, when=None):
            return {"path": path, "origin": "skill", "resolution": "exact", "when": when,
                    "selectors": deepcopy(selectors), "ranges": fixture_ranges((root / path).read_bytes(), selectors)}

        def capture(root, current):
            report = self.capture_fixture(root, [[1, 2]], [[1, 1], [3, 4]])
            original = report["cases"][0]
            report["cases"] = []
            for name in identifiers:
                case = deepcopy(original)
                case["id"] = name
                behavior = case["behavior"]
                word = name == "review_word_readonly"
                if word:
                    selected = review if current else old_review
                    behavior["read_now"].append(row(root, EXPECTED.FIGURE, {"headings": selected}))
                    behavior.update(load_order=list(EXPECTED.WORD_REVIEW_LOAD), writing_mode=None, writing_stage_ids=[])
                    if current:
                        behavior["conditional"] = [
                            row(root, EXPECTED.FIGURE, {"headings": [EXPECTED.MECHANISM_HEADING]}, EXPECTED.MECHANISM_REVIEW),
                            row(root, EXPECTED.MECHANISM_QA, {}, EXPECTED.MECHANISM_REVIEW),
                        ]
                else:
                    for group, specs in profiles[current].items():
                        behavior[group].extend(row(root, path, selectors, when) for path, selectors, when in specs)
                case["read_source_sha256"] = {
                    group: [hashlib.sha256((root / source["path"]).read_bytes()).hexdigest() for source in behavior[group]]
                    for group in ("read_now", "conditional")
                }
                report["cases"].append(case)
            return report

        def independent_ranges(reference, candidate, path, selectors):
            return fixture_ranges(candidate.source(path), selectors)

        def word_conditions(reference, candidate):
            # The small fixture isolates these two additions; the real five-route test reads every source.
            return [{"path": path, "origin": "skill", "resolution": "exact", "when": EXPECTED.MECHANISM_REVIEW,
                     "selectors": selectors, "ranges": independent_ranges(reference, candidate, path, selectors)}
                    for path, selectors in ((EXPECTED.FIGURE, {"headings": [EXPECTED.MECHANISM_HEADING]}),
                                            (EXPECTED.MECHANISM_QA, {}))]

        self.before = capture(self.reference, False)
        with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]), \
                patch.object(EXPECTED, "expected_ranges", side_effect=independent_ranges), \
                patch.object(EXPECTED, "word_review_expected", side_effect=word_conditions):
            for changed in (False, True):
                if changed:
                    target = self.current / EXPECTED.FIGURE
                    original = target.read_text(encoding="utf-8")
                    target.write_text(original.replace("完整当前规则。", "当前完整规则与示例。\n额外说明。"), encoding="utf-8")
                    with (self.current / EXPECTED.MATLAB_README).open("a", encoding="utf-8") as stream:
                        stream.write("当前 MATLAB 参数示例。\n")
                    self.commit(self.current)
                after = capture(self.current, True)
                def figure_digest(report):
                    case = report["cases"][0]
                    return next(sha for item, sha in zip(case["behavior"]["read_now"],
                                                         case["read_source_sha256"]["read_now"])
                                if item["path"] == EXPECTED.FIGURE)
                self.assertEqual(figure_digest(self.before) == figure_digest(after), not changed)
                self.assertEqual(self.compare(after)["status"], "pass")
                mutations = ("publication", "publication_truncated", "publication_h3", "preface", "selector",
                             "selector_order", "when", "conditional_missing", "missing_a", "conditional_when",
                             "conditional_order", "conditional_range", "gate", "pause", "execution")
                for case_index, name in enumerate(identifiers):
                    for mutation in mutations:
                        if mutation == "missing_a" and name != "review_word_readonly":
                            continue
                        broken = deepcopy(after)
                        case = broken["cases"][case_index]
                        behavior = case["behavior"]
                        selected = next(item for item in behavior["read_now"] if item["path"] == EXPECTED.FIGURE)
                        conditional = behavior["conditional"]
                        if mutation == "publication":
                            selected["selectors"]["headings"].remove(EXPECTED.PUBLICATION_HEADING)
                            selected["ranges"] = fixture_ranges((self.current / EXPECTED.FIGURE).read_bytes(), selected["selectors"])
                        elif mutation == "publication_truncated":
                            lines = (self.current / EXPECTED.FIGURE).read_text(encoding="utf-8").splitlines()
                            start = lines.index(EXPECTED.PUBLICATION_HEADING)
                            omitted = next(i for i, line in enumerate(lines) if i > start and line.startswith("## "))
                            selected["ranges"] = [part for first, last in selected["ranges"]
                                                  for part in ([[first, omitted - 1], [omitted + 1, last]]
                                                               if first <= omitted <= last else [[first, last]])
                                                  if part[0] <= part[1]]
                        elif mutation == "publication_h3":
                            titles = selected["selectors"]["headings"]
                            titles[titles.index(EXPECTED.PUBLICATION_HEADING)] = "### " + EXPECTED.PUBLICATION_HEADING[3:] + " child condition"
                            selected["ranges"] = fixture_ranges((self.current / EXPECTED.FIGURE).read_bytes(), selected["selectors"])
                        elif mutation == "preface":
                            selected["ranges"][0][0] += 1
                        elif mutation == "selector":
                            selected["selectors"]["headings"][-1] = "## Outside"
                        elif mutation == "selector_order":
                            selected["selectors"]["headings"].reverse()
                        elif mutation == "when":
                            selected["when"] = "unregistered_condition"
                        elif mutation == "conditional_missing":
                            conditional.pop()
                            case["read_source_sha256"]["conditional"].pop()
                        elif mutation == "missing_a":
                            conditional.pop(0)
                            case["read_source_sha256"]["conditional"].pop(0)
                        elif mutation == "conditional_when":
                            conditional[-1]["when"] = "unregistered_condition"
                        elif mutation == "conditional_order":
                            conditional.reverse()
                            case["read_source_sha256"]["conditional"].reverse()
                        elif mutation == "conditional_range":
                            selected = conditional[0] if name == "review_word_readonly" else conditional[-1]
                            if len(selected["ranges"]) > 1:
                                selected["ranges"].pop()
                            else:
                                selected["ranges"][-1][1] -= 1
                        elif mutation == "gate":
                            behavior["pre_delivery_gates"] = [{"name": "extra_gate"}]
                        elif mutation == "pause":
                            behavior["pause_state"] = "awaiting_model_approval"
                        else:
                            behavior["task_code_execution_allowed"] = True
                        with self.subTest(changed_blob=changed, case=name, mutation=mutation):
                            if mutation == "conditional_range" and name != "review_word_readonly":
                                with self.assertRaisesRegex(ValueError, "section index"):
                                    self.compare(broken)
                            else:
                                self.assertEqual(self.compare(broken)["status"], "blocked")
                for name in ("menu_lost_heading", "menu_imported_body", "menu_claims_full_section", "menu_whole_file"):
                    broken = deepcopy(after)
                    item = next(entry for entry in broken["cases"][0]["behavior"]["conditional"]
                                if entry["path"] == enhancement_path and entry["selectors"].get("section_index"))
                    raw = (self.current / enhancement_path).read_bytes()
                    if name == "menu_lost_heading":
                        item["ranges"].pop()
                    elif name == "menu_imported_body":
                        item["ranges"][-1][1] += 1
                    elif name == "menu_claims_full_section":
                        item["selectors"] = {"headings": ["## Example"]}
                    else:
                        item["ranges"] = [[1, len(raw.splitlines())]]
                    with self.subTest(changed_blob=changed, mutation=name):
                        if name == "menu_claims_full_section":
                            self.assertEqual(self.compare(broken)["status"], "blocked")
                        else:
                            with self.assertRaisesRegex(ValueError, "section index"):
                                self.compare(broken)
                moved_menu = deepcopy(after)
                case = moved_menu["cases"][0]
                for field in ("behavior", "read_source_sha256"):
                    case[field]["read_now"].append(case[field]["conditional"].pop())
                with self.assertRaisesRegex(ValueError, "section index must be conditional"):
                    self.compare(moved_menu)
                overshoot = deepcopy(after)
                option = next(entry for entry in overshoot["cases"][0]["behavior"]["conditional"]
                              if entry["path"] == enhancement_path)
                count = len((self.current / enhancement_path).read_bytes().splitlines())
                option["ranges"][-1][1] = count + 1
                with self.assertRaisesRegex(ValueError, "invalid reading range"):
                    self.compare(overshoot)
                forged = deepcopy(after)
                forged["cases"][0]["read_source_sha256"]["conditional"][-1] = "0" * 64
                with self.assertRaisesRegex(ValueError, "read fingerprint"):
                    self.compare(forged)

    def test_comparison_rejects_mismatched_report_identity(self):
        after = self.capture_fixture(self.current, [[1, 2]], [[1, 1], [3, 4]])
        self.assertEqual(self.compare(after)["status"], "pass")
        for side in ("reference", "candidate"):
            for field, value, reason in (
                ("schema_version", 0, "driver, corpus or schema identity"),
                ("driver_sha256", "wrong", "driver, corpus or schema identity"),
                ("cases_sha256", "wrong", "driver, corpus or schema identity"),
                ("source_commit", "wrong", "frozen v11.4.0 reference|authority checkout"),
            ):
                before, candidate = deepcopy(self.before), deepcopy(after)
                target = before if side == "reference" else candidate
                target[field] = value
                with self.subTest(side=side, field=field), self.assertRaisesRegex(ValueError, reason):
                    MEASURE.compare_current(before, candidate, self.reference, self.current)
            before, candidate = deepcopy(self.before), deepcopy(after)
            target = before if side == "reference" else candidate
            target["cases"][0]["id"] = "wrong"
            with self.subTest(side=side, field="case ID"), self.assertRaisesRegex(ValueError, "membership or order"):
                MEASURE.compare_current(before, candidate, self.reference, self.current)

    def test_source_identity_change_does_not_hide_pause_change(self):
        schema = self.current / CURRENT.STATE_SCHEMA
        schema.write_bytes(b"# comment\n" + schema.read_bytes())
        self.commit(self.current)
        after = self.capture_fixture(self.current, [[1, 3]], [[1, 1], [3, 4]])
        self.before["cases"][0]["behavior"]["pause_state"] = None
        after["cases"][0]["behavior"]["pause_state"] = None
        result = self.compare(after)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["unapproved_delta_count"], 0)
        case = result["cases"][0]
        self.assertNotEqual(case["source_identity_before"], case["source_identity_after"])
        after["cases"][0]["behavior"]["pause_state"] = "awaiting_model_approval"
        result = self.compare(after)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["unapproved_delta_count"], 1)
        self.assertEqual(result["cases"][0]["behavior_deltas"][0]["path"], "pause_state")

    def test_comment_moves_whole_read_and_nested_selector_without_a_migration(self):
        for path in self.paths:
            source = self.current / path
            source.write_bytes(b"# new comment\n" + source.read_bytes())
        self.commit(self.current)
        after = self.capture_fixture(self.current, [[1, 3]], [[2, 2], [4, 5]])
        self.assertEqual(self.compare(after)["status"], "pass")
        for index, ranges, reason in ((0, [[1, 2]], "incomplete full-source"),
                                      (1, [[4, 5]], "parent key")):
            with self.subTest(ranges=ranges):
                broken = deepcopy(after)
                broken["cases"][0]["behavior"]["read_now"][index]["ranges"] = ranges
                with self.assertRaisesRegex(ValueError, reason):
                    self.compare(broken)
        # Keep the target and its parent, but omit the nested flag.
        after["cases"][0]["behavior"]["read_now"][1]["ranges"] = [[2, 2], [4, 4]]
        with self.assertRaisesRegex(ValueError, "incomplete YAML selector subtree"):
            self.compare(after)

    def test_semantic_changes_and_read_identity_forgery_are_rejected(self):
        schema = self.current / CURRENT.STATE_SCHEMA
        schema.write_bytes(schema.read_bytes().replace(b"false", b"true "))
        self.commit(self.current)
        after = self.capture_fixture(self.current, [[1, 2]], [[1, 1], [3, 4]])
        after["cases"][0]["behavior"]["task_code_execution_allowed"] = True
        result = self.compare(after)
        self.assertEqual(result["unapproved_delta_count"], 2)
        self.assertTrue(result["state_schema_semantics_changed"])
        self.assertEqual(result["cases"][0]["behavior_deltas"][0]["path"],
                         "task_code_execution_allowed")
        for field in ("authority_sha256", "sources", "read_source_sha256"):
            forged = deepcopy(after)
            row = forged["cases"][0]
            if field == "read_source_sha256":
                row[field]["read_now"][0] = "f" * 64
            elif field == "sources":
                row["source_identity"][field].reverse()
            else:
                row["source_identity"][field] = "f" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.compare(forged)
        schema.write_bytes(schema.read_bytes().replace(b"true ", b"false"))
        with self.assertRaisesRegex(ValueError, "working source differs"):
            self.compare(after)


if __name__ == "__main__":
    unittest.main()
