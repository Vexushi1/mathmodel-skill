"""A2 T15/T17/T28 regressions: upstream reads and alias-free synthetic declarations."""
from contextlib import redirect_stdout
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
for location in (ROOT, ROOT / 'scripts'):
    if str(location) not in sys.path:
        sys.path.insert(0, str(location))
import conformance_gate as gate
import model_code_conformance as audit
import project_transaction as tx
import validate_code_delivery as delivery
import validate_user_execution as receipts
from tests import conformance_a2_smoke as smoke
from tests.test_model_code_conformance import fixture, save, bytes_in
from tests.current_receipt_fixture import deliver_stage, load_state, replace_config, run_python_stage
from tests.test_v900_semantic_identity_binding import framework, structured_question


def accepted_primary(root, required=('primary', 'analysis')):
    """Actually run/accept the synthetic primary, with primary-only helper/input."""
    state = smoke.prepare(root, required=required)
    auxiliary = root / 'primary_only.json'
    auxiliary.write_bytes((root / 'constraints.json').read_bytes())
    state['data']['sources'].append({'name': 'primary_constraints', 'path': 'primary_only.json',
                                    'role': 'primary equation offset'})
    model_file = root / '模型论文框架.md'
    sib = yaml.safe_load(model_file.read_text(encoding='utf-8').split('```yaml\n', 1)[1].split('```', 1)[0])
    sib['data_scope'] = [
        {'id': 'D1', 'source': state['preprocessing']['workbook'], 'role': 'equation coefficients'},
        {'id': 'D2', 'source': 'primary_only.json', 'role': 'primary offset'},
        {'id': 'D3', 'source': 'constraints.json', 'role': 'analysis offset'},
    ]
    state['subproblems']['Q1'].update(structured_question(sib))
    model_file.write_text(framework(sib), encoding='utf-8', newline='\n')
    save(root, state)
    code, config = smoke.prepare_stage(root, state, 'python', 'primary')
    helper = code.parent / 'primary_only_helper.py'
    helper.write_text('def identity(value):\n    return value\n', encoding='utf-8')
    config['code_dependencies'].append({'path': helper.relative_to(root).as_posix(),
                                        'sha256': hashlib.sha256(helper.read_bytes()).hexdigest()})
    for role in config['input_roles']:
        if role['role'] == 'constraints':
            role['role'] = 'primary_constraints'
    text = code.read_text(encoding='utf-8').replace('"constraints"', '"primary_constraints"')
    text = text.replace('from stage_run import StageRun',
                        'from stage_run import StageRun\nfrom primary_only_helper import identity')
    text = text.replace('solution = rhs / coefficient',
                        'coefficient = identity(coefficient)\n    solution = rhs / coefficient')
    code.write_text(replace_config(text, config), encoding='utf-8', newline='\n')
    if 'primary' in required:
        smoke.declare(root, state, 'primary')
    deliver_stage(root, code)
    candidate = run_python_stage(root, code, {'model': root / state['preprocessing']['workbook'],
                                            'primary_constraints': auxiliary})
    output = io.StringIO()
    with patch.object(sys, 'argv', ['validate_user_execution.py', str(root), '--workbook',
                                   candidate.relative_to(root).as_posix(), '--write', '--strict']), redirect_stdout(output):
        assert receipts.main() == 0, output.getvalue()
    state = load_state(root)
    return state, {'entry': code, 'helper': helper, 'auxiliary': auxiliary}


class UpstreamReadSetTests(unittest.TestCase):
    def test_analysis_inventory_captures_upstream_without_forcing_primary_policy(self):
        for required in (('analysis',), ('primary', 'analysis')):
            with self.subTest(required=required), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                state, sources = accepted_primary(root, required)
                smoke.prepare_stage(root, state, 'python', 'analysis')
                before = bytes_in(root)
                report = gate.inspect_gate(root, state, 'Q1', 'analysis')
                self.assertFalse(report['issues'], report)
                self.assertEqual(before, bytes_in(root))
                for path in sources.values():
                    relative = path.relative_to(root).as_posix()
                    self.assertEqual(report['observed_sources']['project'].get(relative),
                                     hashlib.sha256(path.read_bytes()).hexdigest(), relative)
                self.assertFalse(report['execution_authorized'])
                if required == ('analysis',):
                    self.assertNotIn('primary', state['subproblems']['Q1'].get('implementation_conformance', {}))
                    self.assertNotIn(gate.DELIVERY, state['subproblems']['Q1']['solver_execution']['primary'])

    def test_analysis_delivery_rejects_late_upstream_entry_helper_or_auxiliary(self):
        for kind in ('entry', 'helper', 'auxiliary'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                state, sources = accepted_primary(root, ('analysis',))
                code, config = smoke.prepare_stage(root, state, 'python', 'analysis')
                before = (root / tx.STATE_RELATIVE_PATH).read_bytes()
                original = tx.commit_project_state
                def late_change(*args, **kwargs):
                    path = sources[kind]
                    path.write_bytes(path.read_bytes() + b'\n ')
                    return original(*args, **kwargs)
                with patch.object(delivery.PROJECT_TX, 'commit_project_state', side_effect=late_change):
                    with self.assertRaises(tx.ReadSetConflictError):
                        delivery.update_state(root, config, code)
                self.assertEqual(before, (root / tx.STATE_RELATIVE_PATH).read_bytes())
                self.assertFalse((root / tx.JOURNAL_RELATIVE_PATH).exists())

    def test_real_analysis_receipt_rejects_late_upstream_sources_before_commit(self):
        for required in (('analysis',), ('primary', 'analysis')):
            with self.subTest(required=required), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                state, sources = accepted_primary(root, required)
                code, config = smoke.prepare_stage(root, state, 'python', 'analysis')
                delivery.update_state(root, config, code)
                candidate = run_python_stage(root, code, {'model': root / state['preprocessing']['workbook'],
                                                        'constraints': root / 'constraints.json'})
                before = (root / tx.STATE_RELATIVE_PATH).read_bytes()
                original = tx.commit_project_state
                for kind, path in sources.items():
                    with self.subTest(kind=kind):
                        old = path.read_bytes()
                        def late_change(*args, **kwargs):
                            path.write_bytes(old + b'\n ')
                            return original(*args, **kwargs)
                        try:
                            with patch.object(receipts.PROJECT_TX, 'commit_project_state', side_effect=late_change), \
                                    patch.object(sys, 'argv', ['validate_user_execution.py', str(root), '--workbook',
                                                              candidate.relative_to(root).as_posix(), '--write', '--strict']), \
                                    redirect_stdout(io.StringIO()):
                                self.assertEqual(receipts.main(), 1)
                            self.assertEqual(before, (root / tx.STATE_RELATIVE_PATH).read_bytes())
                            self.assertFalse((root / tx.JOURNAL_RELATIVE_PATH).exists())
                        finally:
                            path.write_bytes(old)

    def test_upstream_source_changed_before_inspection_is_not_freshly_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            state, sources = accepted_primary(root, ('analysis',))
            smoke.prepare_stage(root, state, 'python', 'analysis')
            path = sources['helper']
            path.write_bytes(path.read_bytes() + b'\n# changed\n')
            before = bytes_in(root)
            report = gate.inspect_gate(root, state, 'Q1', 'analysis')
            self.assertTrue(report['issues'], report)
            self.assertEqual(report['status'], 'blocked')
            self.assertEqual(before, bytes_in(root))


class SyntheticMappingSerializationTests(unittest.TestCase):
    def test_matlab_reverse_candidates_do_not_generate_yaml_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            state, _, _ = fixture(root, 'matlab', expression='max(h * (u - ambient), 0)')
            smoke.declare(root, state, 'primary')
            self.assertTrue(state['subproblems']['Q1']['implementation_conformance']['primary']['reverse_review'])
            text = (root / tx.STATE_RELATIVE_PATH).read_text(encoding='utf-8')
            self.assertFalse(any(isinstance(event, yaml.events.AliasEvent) for event in yaml.parse(text)))
            report = audit.inspect_project(root, 'Q1', 'primary')
            self.assertEqual(report['status'], 'structure_verified', report)
            self.assertEqual(report['native_execution'], 'not_run')


if __name__ == '__main__':
    unittest.main()
