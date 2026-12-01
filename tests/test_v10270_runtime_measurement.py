"""Current G1A capture and comparison checks."""
from __future__ import annotations

import hashlib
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

ROOT = Path(__file__).resolve().parents[1]


class CurrentG1ACorpusTests(unittest.TestCase):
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
        fingerprint = hashlib.sha256()
        for path, digest in zip(self.paths, hashes):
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
                    "sources": [{"path": p, "sha256": h} for p, h in zip(self.paths, hashes)]},
                "read_source_sha256": {"read_now": hashes, "conditional": []},
            }],
        }

    def compare(self, after):
        return MEASURE.compare_current(self.before, after, self.reference, self.current)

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
