"""Replay current manuscript consumers against the qualified workbook fixture."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from tests import test_b2c_total_acceptance as selected
from tests.test_model_code_conformance import save


class CurrentPaperEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected.B2cSelectedLatexAcceptanceTests.setUpClass()

    @classmethod
    def tearDownClass(cls):
        selected.B2cSelectedLatexAcceptanceTests.tearDownClass()

    def paper(self, fmt):
        base = (selected.B2cSelectedLatexAcceptanceTests if fmt == 'latex'
                else selected.B2cSelectedDocxAcceptanceTests)
        fixture = base()
        if fmt == 'docx':
            for field in ('seed', 'base_state', 'claim_contract'):
                setattr(fixture, field, getattr(selected.B2cSelectedLatexAcceptanceTests, field))
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        policy = fixture.state['paper_framework']['claim_consumption_policy']
        self.assertEqual(policy['protocol_version'], '2.0.0')
        self.assertNotIn('mode', policy)
        fixture.save_projection()
        return fixture, policy

    def table(self, fixture, policy, fmt, value='100.000'):
        if 'figure_bindings' in policy:
            policy['figure_bindings'] = []
        fixture.registry_row = ''
        fragment = fixture.fragments[0]
        fragment['anchor'] = 'Table estimate'
        fixture.state['paper_framework']['numeric_profile'][0]['table_decimals'] = 3
        if fmt == 'latex':
            (fixture.latex / 'result.tex').write_text(
                '\\begin{tabular}{lr}\nTable estimate & ' + value + r' \\' + '\n\\end{tabular}\n',
                encoding='utf-8')
        else:
            document = fixture._document_xml()
            start = document.index('<w:p><w:bookmarkStart')
            end = document.index('<w:sectPr/>')
            document = (document[:start] + '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Table estimate</w:t>'
                        '</w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>' + value +
                        '</w:t></w:r></w:p></w:tc></w:tr></w:tbl>' + document[end:])
            with patch.object(fixture, '_document_xml', return_value=document):
                fixture._write_docx()
        fixture.save_projection()

    def test_table_passes_in_selected_carriers_and_extra_number_fails(self):
        for fmt in ('latex', 'docx'):
            with self.subTest(fmt=fmt):
                fixture, policy = self.paper(fmt)
                self.table(fixture, policy, fmt)
                if fmt == 'docx':
                    del policy['figure_bindings']
                    fixture.save_projection()
                gate = selected.claims.formal_paper_gate(fixture.root)
                self.assertEqual(gate['issues'], [])
                self.assertEqual(gate['status'], 'passed')
                self.assertEqual(gate['figure_image_paths'], [])
                policy['figure_bindings'] = []
                self.table(fixture, policy, fmt, '100.000 and 17')
                gate = selected.claims.formal_paper_gate(fixture.root)
                self.assertEqual(gate['status'], 'failed')
                self.assertTrue(any('numeric' in issue for issue in gate['issues']), gate['issues'])

    def test_real_and_required_figures_cannot_disappear_from_bindings(self):
        for fmt in ('latex', 'docx'):
            with self.subTest(fmt=fmt):
                fixture, policy = self.paper(fmt)
                gate = selected.claims.formal_paper_gate(fixture.root)
                self.assertEqual(gate['issues'], [])
                policy.pop('figure_bindings')
                fixture.registry_row = ''
                fixture.save_projection()
                gate = selected.claims.formal_paper_gate(fixture.root)
                self.assertTrue(any('缺少来源绑定' in issue for issue in gate['issues']), gate['issues'])
                self.table(fixture, policy, fmt)
                text = ('\n## 小问计划\n\n#### 论文与图表映射\n\n| Figure ID | 本问用途 | 论文位置 |\n'
                        '|---|---|---|\n| Q1_F02 | 题面要求的变化图 | 结果 |\n')
                path = fixture.root / '模型论文框架.md'
                with path.open('a', encoding='utf-8') as file:
                    file.write(text)
                fixture.state['paper_framework'].pop('sha256', None)
                save(fixture.root, fixture.state)
                gate = selected.claims.formal_paper_gate(fixture.root)
                self.assertIn('选定稿缺少必交或预登记图: Q1_F02', gate['issues'])

    def test_unbound_extra_image_is_detected_alongside_a_valid_binding(self):
        for fmt in ('latex', 'docx'):
            with self.subTest(fmt=fmt):
                fixture, _ = self.paper(fmt)
                if fmt == 'latex':
                    with (fixture.latex / 'body.tex').open('a', encoding='utf-8') as body:
                        body.write(r'\includegraphics{../figures/q1_f01.png}')
                else:
                    fixture._write_docx(extra_markup='<w:p><w:r>' + selected.DOCX_VALID_DRAWING + '</w:r></w:p>')
                gate = selected.claims.formal_paper_gate(fixture.root)
                self.assertEqual(gate['status'], 'failed')
                self.assertTrue(any('图片' in issue for issue in gate['issues']), gate['issues'])

    def test_formal_current_project_rejects_missing_and_old_policy(self):
        fixture, policy = self.paper('latex')
        fixture.state['project']['evidence_format'] = '2.0.0'
        policy.update(protocol_version='1.0.0', mode='observe')
        fixture.save_projection()
        gate = selected.claims.formal_paper_gate(fixture.root)
        self.assertEqual(gate['status'], 'failed', gate)
        del fixture.state['paper_framework']['claim_consumption_policy']
        save(fixture.root, fixture.state)
        gate = selected.claims.formal_paper_gate(fixture.root)
        self.assertIn('正式交付缺少论文主张记录', gate['issues'])
