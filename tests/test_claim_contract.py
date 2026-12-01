"""Current claim schema and opt-in routing boundaries."""
from pathlib import Path
import sys
import unittest
import yaml
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(ROOT/'tests'))
from resolve_runtime import resolve_runtime
import claim_evidence
from tests.claim_fixture import record

class ClaimContractTests(unittest.TestCase):
    def test_declared_decimal_lexemes_require_unambiguous_shapes(self):
        schema=yaml.safe_load((ROOT/'core/project_state.schema.yaml').read_text(encoding='utf-8'))
        validator=Draft202012Validator({'$ref':'#/$defs/claim_evidence','$defs':schema['$defs']})
        declared=record()
        declared['sources'][0]['selector']['row_key']['value']={'decimal':'1.0000000000000001'}
        self.assertTrue(validator.is_valid(declared))
        for value in (1.5, {'decimal':1.5}, {'decimal':'1','extra':True}):
            with self.subTest(value=value):
                declared['sources'][0]['selector']['row_key']['value']=value
                self.assertFalse(validator.is_valid(declared))
        declared=record()
        declared['claims'][0]['assertion']['value']=1.5
        self.assertFalse(validator.is_valid(declared))
        declared['claims'][0]['assertion']['value']='1.5'
        self.assertTrue(validator.is_valid(declared))
    def test_explicit_route_has_no_writer_or_numerical_authority(self):
        plan=resolve_runtime('claim_evidence_audit')
        self.assertEqual(plan['modules'],[])
        self.assertEqual(plan['terminal_outputs'],['claim_evidence_report'])
        self.assertEqual([x['name'] for x in plan['pre_delivery_gates']],['claim_evidence'])
        self.assertNotIn('--write',plan['pre_delivery_gates'][0]['command'])
        self.assertFalse(plan['task_code_execution_allowed'])
    def test_old_routes_do_not_gain_claim_resources_or_gate(self):
        for intent in ('new_problem_design','code_and_solution','latex','figures','returned_workbook_validation','result_analysis','review'):
            with self.subTest(intent=intent):
                plan=resolve_runtime(intent,objective='optimization')
                self.assertNotIn('core/claim_evidence_contract.yaml',plan['load_order'])
                self.assertNotIn('claim_evidence',[x['name'] for x in plan['pre_delivery_gates']])
    def test_same_a2_contract_and_receipt_versions(self):
        a2=yaml.safe_load((ROOT/'core/model_code_conformance_contract.yaml').read_text(encoding='utf-8'))
        self.assertEqual(a2['version'],'1.1.0')
        self.assertEqual(a2['activation']['integration']['binding_protocol_version'],'1.0.0')
        self.assertEqual(a2['activation']['integration']['required_structure_result'],'structure_verified')
        self.assertFalse(a2['result_semantics']['execution_authorized'])
        ce=yaml.safe_load((ROOT/'core/claim_evidence_contract.yaml').read_text(encoding='utf-8'))
        self.assertEqual(ce['compatibility']['a2_authority_algorithm'],'unchanged')
        self.assertEqual(ce['compatibility']['fingerprint_projection'],'forbidden_in_production')
        self.assertEqual(ce['result_semantics']['exit_codes'],claim_evidence.EXIT_CODES)
    def test_profile_protocol_and_no_b2_writer_claimed(self):
        readme=(ROOT/'README.md').read_text(encoding='utf-8')
        self.assertIn('B2正文消费',readme)
        contract=yaml.safe_load((ROOT/'core/claim_evidence_contract.yaml').read_text(encoding='utf-8'))
        self.assertEqual(contract['activation']['project_writer'],'none')
        self.assertEqual(contract['result_semantics']['semantic_support'],'not_established')
        self.assertFalse(contract['activation']['automatic_existing_gate_insertion'])

if __name__=='__main__':unittest.main()
