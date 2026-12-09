"""Current A2 schema and authority boundaries."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

import yaml
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parents[1]
for path in (ROOT/'scripts',ROOT/'tests'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
from test_conformance_execution import bound_fixture
import conformance_gate as gate

class A2AuthorityControls(unittest.TestCase):
    def test_current_schema_keeps_closed_records_and_bundle_requirements(self):
        schema=yaml.safe_load((ROOT/'core/project_state.schema.yaml').read_text(encoding='utf-8'))
        example=yaml.safe_load((ROOT/'state/project_state.example.yaml').read_text(encoding='utf-8'))
        state_validator=Draft202012Validator(schema)
        self.assertTrue(state_validator.is_valid(example))
        self.assertFalse(state_validator.is_valid({**example,'unregistered_field':True}))
        validator=Draft202012Validator({'$ref':'#/$defs/solver_stage_execution','$defs':schema['$defs']})
        self.assertTrue(validator.is_valid({}))
        with tempfile.TemporaryDirectory() as tmp:
            slot=bound_fixture(Path(tmp).resolve())['subproblems']['Q1']['solver_execution']['primary']
            self.assertTrue(validator.is_valid(slot))
            for certificate in (gate.DELIVERY,gate.ACCEPTANCE):
                for field,value in (('protocol_version','2.0.0'),('approved',True)):
                    with self.subTest(certificate=certificate,field=field):
                        changed=deepcopy(slot);changed[certificate][field]=value
                        self.assertFalse(validator.is_valid(changed))
            delivery_only=deepcopy(slot)
            delivery_only.pop(gate.ACCEPTANCE);delivery_only.pop('validated_bundle_sha256')
            self.assertTrue(validator.is_valid(delivery_only))
            delivery_only.pop('bundle_sha256')
            self.assertFalse(validator.is_valid(delivery_only))
            missing_validated=deepcopy(slot);missing_validated.pop('validated_bundle_sha256')
            self.assertFalse(validator.is_valid(missing_validated))
            orphan_acceptance=deepcopy(slot);orphan_acceptance.pop(gate.DELIVERY)
            self.assertFalse(validator.is_valid(orphan_acceptance))

    def test_unknown_bindings_and_boolean_revisions_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=bound_fixture(Path(tmp).resolve());entry=state['subproblems']['Q1']
            for field,value in (('semantic_revision',True),('protocol_version','2.0.0'),('independent_review',True)):
                modified=deepcopy(entry);modified['solver_execution']['primary'][gate.DELIVERY][field]=value
                self.assertTrue(gate.stored_issues(modified,'Q1'))

    def test_corrupted_current_certificates_are_not_satisfied_by_hash_self_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=bound_fixture(Path(tmp).resolve());entry=state['subproblems']['Q1']
            entry['solver_execution']['primary'].pop(gate.ACCEPTANCE)
            self.assertTrue(gate.stored_issues(entry,'Q1'))
            entry['solver_execution']['primary'][gate.DELIVERY]['source_bundle_sha256']='a'*64
            self.assertTrue(gate.stored_issues(entry,'Q1'))

    def test_current_docs_do_not_mislabel_a2_as_unimplemented(self):
        readme=(ROOT/'README.md').read_text(encoding='utf-8')
        self.assertNotIn('A2另行实施',readme)
        authority=yaml.safe_load((ROOT/'core/model_code_conformance_contract.yaml').read_text(encoding='utf-8'))
        self.assertEqual(authority['activation']['integration']['required_structure_result'],'structure_verified')
        self.assertFalse(authority['activation']['automatic_existing_gate_insertion'])
        self.assertEqual(authority['result_semantics']['mathematical_equivalence'],'not_established')
        self.assertFalse(authority['result_semantics']['execution_authorized'])
        self.assertIn('schema',authority['authority']['record_shape'])

if __name__=='__main__':unittest.main()
