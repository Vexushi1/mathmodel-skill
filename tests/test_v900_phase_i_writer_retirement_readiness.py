from __future__ import annotations

import ast
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SEMANTIC_GOVERNANCE_PATH = ROOT / "scripts/validate_semantic_governance.py"
MODEL_APPROVAL_PATH = ROOT / "scripts/validate_model_approval.py"
RUNTIME_ASSURANCE_PATH = ROOT / "scripts/runtime_assurance.py"
SCHEMA_PATH = ROOT / "core/project_state.schema.yaml"

LEGACY_FIELDS = {
    "semantic_hash",
    "validated_semantic_hash",
    "approved_semantic_hash",
    "model_hash",
    "validated_model_hash",
}


def _literal_subscript_key(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Subscript):
        return None
    key = node.slice
    if isinstance(key, ast.Constant) and isinstance(key.value, str):
        return key.value
    return None


def _direct_subscript_assignments(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    assigned: set[str] = set()
    for node in ast.walk(tree):
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            targets.extend(node.targets)
        elif isinstance(node, ast.AnnAssign):
            targets.append(node.target)
        elif isinstance(node, ast.AugAssign):
            targets.append(node.target)
        for target in targets:
            key = _literal_subscript_key(target)
            if key is not None:
                assigned.add(key)
    return assigned


class PhaseII2WriterRetirementTests(unittest.TestCase):
    def test_no_active_script_directly_assigns_legacy_identity_candidates(self):
        direct_writes: set[tuple[str, str]] = set()
        for path in sorted((ROOT / "scripts").glob("*.py")):
            for field in _direct_subscript_assignments(path) & LEGACY_FIELDS:
                direct_writes.add((path.name, field))

        self.assertEqual(direct_writes, set())

    def test_structured_identity_writer_surface_is_distinct_and_remains_active(self):
        assigned = _direct_subscript_assignments(SEMANTIC_GOVERNANCE_PATH)
        for field in (
            "semantic_identity_schema_version",
            "semantic_identity_hash",
            "semantic_text_hash",
            "validated_semantic_identity_hash",
        ):
            self.assertIn(field, assigned)

        self.assertNotIn("semantic_hash", assigned)
        self.assertNotIn("validated_semantic_hash", assigned)
        semantic_text = SEMANTIC_GOVERNANCE_PATH.read_text(encoding="utf-8")
        self.assertIn("legacy_write_blocked_sources", semantic_text)
        self.assertIn("write_allowed = write and not legacy_write_blocked_sources", semantic_text)
        self.assertIn("historical provenance only", semantic_text)

    def test_current_schema_and_historical_reader_boundaries(self):
        schema = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
        subproblem_fields = schema["properties"]["subproblems"]["additionalProperties"]["properties"]
        for key in ("semantic_hash", "validated_semantic_hash", "approved_semantic_hash"):
            with self.subTest(field=key):
                field = subproblem_fields[key]
                self.assertEqual(field["type"], "string")
                self.assertIn("只读", field["description"])
        self.assertNotIn("model_hash", subproblem_fields)
        self.assertNotIn("validated_model_hash", subproblem_fields)

        approval_text = MODEL_APPROVAL_PATH.read_text(encoding="utf-8")
        self.assertIn("allow_legacy_read_only", approval_text)
        self.assertIn("legacy semantic_hash approval is read-only compatibility", approval_text)

        runtime_text = RUNTIME_ASSURANCE_PATH.read_text(encoding="utf-8")
        self.assertIn("legacy_review_required", runtime_text)


if __name__ == "__main__":
    unittest.main()
