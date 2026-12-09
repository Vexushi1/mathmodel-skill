#!/usr/bin/env python3
"""Audit workbook claims in the selected manuscript and qualify formal delivery."""
from __future__ import annotations

import paper_policy as PAPER
import argparse
from decimal import Decimal, DecimalException, ROUND_HALF_EVEN, localcontext
import hashlib
from heapq import merge
from itertools import chain
import json
from pathlib import Path
import re
from typing import Any, Mapping

import yaml
import safe_yaml
from jsonschema import Draft202012Validator

import claim_evidence
import claim_docx
import claim_figure
from claim_sources import ROOT
from claim_tex import (SELECTED_LITERAL_BODY_COMMANDS, SELECTED_LITERAL_ENVIRONMENTS,
                       scan_static_latex, source_location)
from claim_values import EvidenceError, NeedsReview, Value, converted, unit_info
from claim_workbook import current_profile
from conformance_gate import merge_read_sets
import model_code_conformance as bounded
from project_transaction import JOURNAL_RELATIVE_PATH
from validate_project_state import _validate_claim_consumption_policy, _validate_paper_fragments


STATE = 'state/project_state.yaml'
FRAMEWORK = '模型论文框架.md'
CONTRACT = 'core/claim_consumption_contract.yaml'
SCHEMA = 'core/project_state.schema.yaml'
CLAIM_CONTRACT = 'core/claim_evidence_contract.yaml'
FRAGMENT_HEADER = '### Paper Fragment Dependency Map'
NUMBER = re.compile(r'(?<![\w.])[-+−]?(?:\d+(?:[.,]\d+)?|\.\d+)(?:[eE][-+−]?\d+)?(?!\w|\.\d)')
GLOBAL_OPTIMAL = re.compile(r'全局最优|global(?:ly)?\s+optimal|global\s+optimum', re.I)
BROAD_ROBUST = re.compile(r'广泛稳健|全面稳健|(?:robust|stable)\s+(?:under|across)\s+all', re.I)
DOCX_FIGURE_NUMBER_PREFIX = re.compile(
    r'^\s*(?:Figure|Fig\.?|图)\s*(?P<number>[0-9]+)(?=\s|[.：:、-])', re.I,
)
DOCX_BODY_FIGURE_NUMBER = re.compile(
    r'(?:Figure|Fig\.?|图)\s*(?P<number>[0-9]+)(?=\s|[.：:、,，-]|$)', re.I,
)
UNCERTAIN_CLAIM_WORDING = re.compile(
    r'\b(?:not|no|never|without|cannot|can\x27t|may|might|could|perhaps|possibly|'
    r'uncertain|unproven|unverified|unconfirmed|unsupported)\b|[不未非无]|可能|或许|尚待', re.I)
MAX_WORDING_CANDIDATES = 100
EXIT = {'observed': 0, 'blocked': 1, 'needs_review': 2, 'not_assessed': 2}


def _report() -> dict:
    return {'status': 'not_assessed', 'mode': None, 'policy_protocol_version': None,
            'execution_authorized': False,
            'semantic_support': 'not_established', 'human_semantic_coverage': 'not_assessed',
            'formal_delivery_gate': 'not_run', 'b1_status': 'not_assessed',
            'carrier_format': None, 'paper_scan': {},
            'fragment_locations': [], 'registered_location_gaps': [], 'required_coverage': [], 'numeric_checks': [],
            'figure_identity_checks': [], 'figure_source_checks': [],
            'figure_caption_numeric_checks': [],
            'unregistered_candidates': [], 'wording_findings': [],
            'unregistered_wording_candidates': [], 'unregistered_wording_overflow': False,
            'suggested_stale_fragment_ids': [], 'stale_reason_paths': [],
            'errors': [], 'issues': [], 'observed_sources': {'project': {}, 'skill': {}}}


def _selected_carrier(root: Path, policy: Mapping[str, Any], tex_main: str | Path) -> tuple[str, str, Path]:
    """Return carrier format, project-relative entrypoint and resolved path."""
    if PAPER.policy_pair(policy) in PAPER.SELECTED_FORMATS:
        source = policy.get('paper_source')
        if not isinstance(source, Mapping):
            raise EvidenceError('B2 1.5.0 requires one selected paper_source')
        paper_format, relative = source.get('format'), source.get('entrypoint')
        if paper_format not in {'latex', 'docx'} or not isinstance(relative, str):
            raise EvidenceError('B2 1.5.0 paper_source is malformed')
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise EvidenceError('selected paper entrypoint is outside the project')
        return paper_format, relative, path
    main = Path(tex_main)
    path = main.resolve() if main.is_absolute() else (root / main).resolve()
    if not path.is_relative_to(root):
        raise EvidenceError('LaTeX entrypoint is outside the project')
    return 'latex', path.relative_to(root).as_posix(), path


def _docx_as_text_scan(raw: Mapping[str, Any], relative: str) -> dict[str, Any]:
    """Adapt normalized DOCX body text to the existing bounded lexical checks."""
    text = raw.get('text') if isinstance(raw.get('text'), str) else ''
    digest = raw.get('sha256') if isinstance(raw.get('sha256'), str) else ''
    return {
        'status': raw.get('status'),
        'active_files': [relative] if raw.get('status') == 'scanned' else [],
        'files': {relative: {'text': text, 'masked': text, 'sha256': digest, 'bom_bytes': 0}},
        'segments': [{'path': relative, 'start': 0, 'end': len(text), 'in_document': True}],
        'issues': list(raw.get('issues') or []),
        'carrier_format': 'docx',
        'docx': raw,
    }


def _binding_locator(policy: Mapping[str, Any], binding: Mapping[str, Any]) -> tuple[str, str]:
    if PAPER.policy_pair(policy) in PAPER.SELECTED_FORMATS:
        locator = binding.get('carrier_locator')
        if not isinstance(locator, Mapping):
            raise EvidenceError('B2 1.5.0 Figure binding lacks carrier_locator')
        return str(locator.get('kind') or ''), str(locator.get('value') or '')
    return 'latex_label', str(binding.get('latex_label') or '')


def _literal_hits_outside_ranges(text: str, literal: str,
                                 ranges: list[tuple[int, int]]) -> list[int]:
    """Find at most two whole literal matches disjoint from all Figure ranges."""
    hits: list[int] = []
    if not literal:
        return hits
    cursor = 0
    while True:
        found = text.find(literal, cursor)
        if found < 0:
            break
        finish = found + len(literal)
        if all(finish <= start or found >= end for start, end in ranges):
            hits.append(found)
        cursor = found + max(1, len(literal))
        if len(hits) > 1:
            break
    return hits


def _read_yaml(root: Path, relative: str, limit: int, target: dict) -> tuple[bytes, Any]:
    raw = bounded._read(root, relative, limit, target)
    return raw, bounded._yaml(raw.decode('utf-8-sig'), 32)


def _clean_cell(value: str) -> str:
    value = value.strip()
    return value[1:-1].strip() if len(value) >= 2 and value.startswith('`') and value.endswith('`') else value


def _framework_rows(text: str) -> list[dict]:
    if text.count(FRAGMENT_HEADER) != 1:
        raise EvidenceError('framework requires exactly one Paper Fragment Dependency Map')
    section = text.split(FRAGMENT_HEADER, 1)[1]
    section = re.split(r'(?m)^#{1,4}\s+', section, maxsplit=1)[0]
    rows = []
    for line in section.splitlines():
        if not line.startswith('|'):
            continue
        cells = [part.strip() if index == 3 else _clean_cell(part)
                 for index, part in enumerate(line.strip().strip('|').split('|'))]
        if not cells or cells[0] in ('Fragment ID', '') or re.fullmatch(r'-+', cells[0]):
            continue
        if len(cells) != 7:
            raise EvidenceError('framework fragment row must have seven columns')
        cells[3] = ','.join(_clean_cell(part) for part in re.split(r'[,，;；]', cells[3]) if part.strip())
        rows.append(dict(zip(('id', 'kind', 'scope', 'depends_on', 'anchor', 'source_file', 'status'), cells)))
    if len({row['id'] for row in rows}) != len(rows):
        raise EvidenceError('duplicate framework fragment ID')
    return rows


def _check_projection(framework: Mapping[str, Any], text: str) -> None:
    state_rows = framework.get('paper_fragments', [])
    if not isinstance(state_rows, list):
        raise EvidenceError('paper_fragments must be a list')
    by_id = {row.get('id'): row for row in state_rows if isinstance(row, dict)}
    if len(by_id) != len(state_rows):
        raise EvidenceError('duplicate or malformed State fragment ID')
    rows = _framework_rows(text)
    if set(by_id) != {row['id'] for row in rows}:
        raise EvidenceError('State and Framework fragment ID sets differ')
    for row in rows:
        state = by_id[row['id']]
        expected = {key: _clean_cell(str(state.get(key, '')))
                    for key in ('id', 'kind', 'scope', 'anchor', 'source_file', 'status')}
        if any(row[key] != expected[key] for key in expected):
            raise EvidenceError(f"State and Framework fragment row differ: {row['id']}")
        raw_deps = [item.strip() for item in re.split(r'[,，;；]', row['depends_on']) if item.strip()]
        state_deps = state.get('depends_on', [])
        if len(raw_deps) != len(set(raw_deps)) or set(raw_deps) != set(state_deps):
            raise EvidenceError(f"State and Framework fragment dependencies differ: {row['id']}")


def _locations(fragments: list[dict], scan: dict) -> list[dict]:
    body = [item for item in scan['segments'] if item['in_document']]
    located = []
    for fragment in fragments:
        row = {'id': fragment['id'], 'kind': fragment['kind'], 'scope': fragment['scope'],
               'status': 'not_assessed', 'source_file': fragment.get('source_file'),
               'fragment_status': fragment['status']}
        path, anchor = fragment.get('source_file'), fragment.get('anchor')
        if not path or not anchor:
            row['reason'] = 'source_file and nonempty anchor are required for static location'
        elif path not in scan['files'] or path not in scan['active_files']:
            row['reason'] = 'source_file is not in the proven active include graph'
        else:
            masked = scan['files'][path].get('prose', scan['files'][path]['masked'])
            hits = [match.start() for match in re.finditer(re.escape(anchor), masked)
                    if any(segment['path'] == path and segment['start'] <= match.start()
                           and match.end() <= segment['end'] for segment in body)]
            if len(hits) != 1:
                row['reason'] = 'anchor is absent or ambiguous in active document text'
            else:
                offset = hits[0]
                segment = next(item for item in body if item['path'] == path
                               and item['start'] <= offset < item['end'])
                row.update(status='located', offset=offset, segment_end=segment['end'],
                           **source_location(scan['files'], path, offset))
        located.append(row)
    positions: dict[tuple[str, int], list[dict]] = {}
    for row in located:
        if row['status'] == 'located':
            positions.setdefault((row['source_file'], row['offset']), []).append(row)
    for group in positions.values():
        if len(group) > 1:
            for row in group:
                row.update(status='not_assessed', reason='multiple fragments share one source anchor position')
    for row in located:
        if row['status'] != 'located':
            continue
        later = [other['offset'] for other in located if other['status'] == 'located'
                 and other['source_file'] == row['source_file']
                 and row['offset'] < other['offset'] < row['segment_end']]
        row['end_offset'] = min(later, default=row['segment_end'])
    return located


def _fragment_text(scan: dict, row: dict) -> str:
    entry = scan['files'][row['source_file']]
    return entry.get('prose', entry['masked'])[row['offset']:row['end_offset']]


def _unregistered_wording(scan: dict, fragments: list[dict], locations: list[dict],
                          claim_by_id: dict[str, dict], skill_reads: dict, *,
                          skip_figure_spans: bool = True) -> tuple[list[dict], bool, str | None]:
    by_id = {row['id']: row for row in locations}
    registered_spans = []
    for fragment in fragments:
        location = by_id[fragment['id']]
        if location['status'] != 'located':
            continue
        codes = set()
        for dependency in fragment['depends_on']:
            if not dependency.startswith('claim:'):
                continue
            claim_text = claim_by_id[dependency.split(':', 1)[1]]['text']
            # A negated or uncertain clause cannot automatically register an
            # affirmative manuscript phrase; this remains lexical screening.
            for clause in re.split(r'[.!?。！？;；\r\n]', claim_text):
                if UNCERTAIN_CLAIM_WORDING.search(clause):
                    continue
                if GLOBAL_OPTIMAL.search(clause):
                    codes.add('unregistered_global_optimality')
                if BROAD_ROBUST.search(clause):
                    codes.add('unregistered_broad_robustness')
        if codes:
            registered_spans.append((location['source_file'], location['offset'],
                                     location['end_offset'], codes))

    def unmatched_matches():
        for segment in scan['segments']:
            if not segment['in_document']:
                continue
            path = segment['path']
            entry = scan['files'][path]
            masked = entry.get('prose', entry['masked'])
            matches = merge(
                ((match.start(), match.end(), 'unregistered_global_optimality', match.group())
                 for match in GLOBAL_OPTIMAL.finditer(masked, segment['start'], segment['end'])),
                ((match.start(), match.end(), 'unregistered_broad_robustness', match.group())
                 for match in BROAD_ROBUST.finditer(masked, segment['start'], segment['end'])),
            )
            for start, end, code, literal in matches:
                if not any(source == path and span_start <= start and end <= span_end and code in codes
                           for source, span_start, span_end, codes in registered_spans):
                    yield path, start, end, code, literal

    unmatched = unmatched_matches()
    first = next(unmatched, None)
    if first is None:
        return [], False, None
    figure_spans = []
    if skip_figure_spans:
        if 'scripts/claim_figure.py' not in skill_reads:
            bounded._read(ROOT, 'scripts/claim_figure.py', 2 * 1024 * 1024, skill_reads)
        figures = claim_figure.inspect_static_figures(scan)
        structural = {'figure_scan_budget_exceeded', 'invalid_figure_scan_segment',
                      'figure_end_without_begin_in_segment'}
        malformed = {'figure_not_closed_in_same_segment', 'mismatched_figure_environment'}
        if structural.intersection(figures['issues']) or any(
                malformed.intersection(row['issues']) for row in figures['figures']):
            return [], False, 'unregistered strong wording Figure environment inventory incomplete'
        figure_spans = [(row['source_file'], row['begin_offset'], row['end_offset'])
                        for row in figures['figures']]
    candidates = []
    for path, start, end, code, literal in chain((first,), unmatched):
        if any(source == path and span_start <= start and end <= span_end
               for source, span_start, span_end in figure_spans):
            continue
        if len(candidates) == MAX_WORDING_CANDIDATES:
            return candidates, True, None
        candidates.append({'source_file': path,
                           **source_location(scan['files'], path, start),
                           'literal': literal, 'code': code,
                           'status': 'candidate_needs_review'})
    return candidates, False, None


def _figure_identity_checks(root: Path, state: dict, policy: dict, framework_text: str,
                            scan: dict, locations: list[dict], observed: dict,
                            tex_main_dir: Path) -> list[dict]:
    """Check declared result-figure identities, without approving visual evidence."""
    bindings = policy.get('figure_bindings', [])
    if not bindings:
        return []
    registry = claim_figure.parse_framework_figure_rows(framework_text)
    static = claim_figure.inspect_static_figures(scan)
    fragments = {row['id']: row for row in state['paper_framework']['paper_fragments']}
    located = {row['id']: row for row in locations}
    artifacts = state.get('artifacts') or {}
    declared = set(artifacts.get('figures') or [])
    approved = set(artifacts.get('approved_figures') or [])
    checks = []
    for binding in bindings:
        figure_id = binding['figure_id']
        fragment_id = binding['fragment_id']
        locator_kind, label = _binding_locator(policy, binding)
        image_path = binding['image_path']
        issues = []
        if locator_kind != 'latex_label':
            issues.append('LaTeX Figure binding requires a latex_label locator')
        row = registry.get(figure_id)
        if row is None:
            issues.append('Figure ID has no unique Framework registry row')
        else:
            exports = [item.strip().strip('`') for item in
                       re.split(r'<br\s*/?>|[;；]', row['export_file'], flags=re.I) if item.strip()]
            if image_path not in exports:
                issues.append('bound image is absent from the Framework export files')
            if not row['paper_caption']:
                issues.append('Framework caption is empty')
            if not row['body_reference']:
                issues.append('Framework body reference location is empty')
            if not row['workbook'] or not row['worksheet_headers'] or not row['plotting_program']:
                issues.append('result-figure source registry fields are incomplete')
        fragment = fragments[fragment_id]
        location = located[fragment_id]
        if location['status'] != 'located' or fragment['status'] != 'current':
            issues.append('bound claim fragment is not current and located')
        matches = [item for item in static['figures'] if item.get('label') == label]
        if len(matches) != 1 or matches[0].get('status') != 'located':
            issues.append('literal active LaTeX figure label is missing, ambiguous or unsupported')
        else:
            figure = matches[0]
            caption = figure.get('caption', '')
            if row is not None and ' '.join(row['paper_caption'].split()) != ' '.join(caption.split()):
                issues.append('Framework caption differs from the literal LaTeX caption')
            if (fragment.get('anchor', '') not in caption
                    or location.get('source_file') != figure['caption_location']['source_file']
                    or not figure['caption_location']['char_offset'] <= location.get('offset', -1) < figure['end_offset']):
                issues.append('claim fragment anchor is not in this Figure caption')
            image_literal = figure.get('image', '')
            if not image_literal or not image_literal.lower().endswith(('.pdf', '.png', '.svg')):
                issues.append('LaTeX image path is not an explicit supported file')
            else:
                # TeX resolves graphics from the main document's working directory,
                # including when the command lives in an included child file.
                actual = (tex_main_dir / image_literal).resolve()
                expected = (root / image_path).resolve()
                if not actual.is_relative_to(root) or actual != expected:
                    issues.append('LaTeX image does not resolve to the bound approved file')
            if not figure.get('body_ref_locations'):
                issues.append('active body has no literal reference to the Figure label')
            elif row is not None and row['body_reference'] not in {
                    f"{ref['source_file']}:{ref['line']}" for ref in figure['body_ref_locations']}:
                issues.append('Framework body reference location differs from the active literal reference')
        if static['status'] != 'scanned':
            issues.append('active LaTeX figure structure is not fully assessed')
        if image_path not in declared or image_path not in approved:
            issues.append('bound image is not both actual and approved in State')
        else:
            try:
                if image_path not in observed['project']:
                    bounded._read(root, image_path, 64 * 1024 * 1024, observed['project'])
            except (OSError, ValueError) as exc:
                issues.append('bound approved image cannot be read: ' + str(exc)[:256])
        checks.append({'figure_id': figure_id, 'fragment_id': fragment_id,
                       'latex_label': label, 'image_path': image_path,
                       'identity_status': 'matched' if not issues else 'needs_review',
                       'approval_freshness': 'not_assessed',
                       'source_and_visual_semantics': 'not_assessed',
                       'issues': sorted(set(issues))})
    return checks


def _docx_figure_identity_checks(root: Path, state: dict, policy: dict,
                                 framework_text: str, scan: dict,
                                 locations: list[dict], observed: dict) -> list[dict]:
    """Bind a DOCX bookmark, embedded media bytes and one external approved image."""
    bindings = policy.get('figure_bindings', [])
    if not bindings:
        return []
    registry = claim_figure.parse_framework_figure_rows(framework_text)
    fragments = {row['id']: row for row in state['paper_framework']['paper_fragments']}
    located = {row['id']: row for row in locations}
    artifacts = state.get('artifacts') or {}
    declared = set(artifacts.get('figures') or [])
    approved = set(artifacts.get('approved_figures') or [])
    raw = scan['docx']
    source_file = scan['active_files'][0]
    text = raw['text']
    declared_bookmarks = {
        str((binding.get('carrier_locator') or {}).get('value') or '')
        for binding in bindings if isinstance(binding, Mapping)
    }
    figure_ranges = [
        (bookmark['start'], bookmark['end']) for bookmark in raw['bookmarks']
        if bookmark.get('name') in declared_bookmarks
    ]
    checks = []
    for binding in bindings:
        figure_id = binding['figure_id']
        fragment_id = binding['fragment_id']
        locator = binding.get('carrier_locator') or {}
        locator_kind, bookmark_name = _binding_locator(policy, binding)
        body_reference = locator.get('body_reference') if isinstance(locator, Mapping) else None
        image_path = binding['image_path']
        issues = []
        row = registry.get(figure_id)
        if locator_kind != 'docx_bookmark':
            issues.append('DOCX Figure binding requires a docx_bookmark locator')
        if row is None:
            issues.append('Figure ID has no unique Framework registry row')
        else:
            exports = [item.strip().strip('`') for item in
                       re.split(r'<br\s*/?>|[;；]', row['export_file'], flags=re.I) if item.strip()]
            if image_path not in exports:
                issues.append('bound image is absent from the Framework export files')
            if not row['paper_caption'] or not row['body_reference']:
                issues.append('Framework caption or body reference location is empty')
            if not row['workbook'] or not row['worksheet_headers'] or not row['plotting_program']:
                issues.append('result-figure source registry fields are incomplete')
        fragment = fragments[fragment_id]
        location = located[fragment_id]
        if location['status'] != 'located' or fragment['status'] != 'current':
            issues.append('bound claim fragment is not current and located')
        bound = claim_docx.bind_bookmark_figure(raw, bookmark_name, fragment.get('anchor', ''))
        caption = ''
        caption_start = None
        bookmark_end = None
        body_reference_start = None
        body_reference_structural_number_start = None
        body_reference_structural_number_end = None
        caption_structural_number_start = None
        caption_structural_number_end = None
        if bound.get('status') != 'matched':
            issues.append('DOCX Figure bookmark, caption anchor or embedded image is not uniquely matched')
        else:
            bookmark = next(item for item in raw['bookmarks'] if item['name'] == bookmark_name)
            caption = bookmark['text']
            caption_start = bookmark['start']
            bookmark_end = bookmark['end']
            figure_number = DOCX_FIGURE_NUMBER_PREFIX.match(caption)
            if figure_number is not None:
                caption_structural_number_start = (
                    caption_start + figure_number.start('number'))
                caption_structural_number_end = (
                    caption_start + figure_number.end('number'))
            if row is not None and ' '.join(row['paper_caption'].split()) != ' '.join(caption.split()):
                issues.append('Framework caption differs from the literal DOCX bookmark caption')
            if (location.get('source_file') != source_file
                    or not bookmark['start'] <= location.get('offset', -1) < bookmark['end']):
                issues.append('claim fragment anchor is not in this DOCX Figure bookmark')
            if image_path not in declared or image_path not in approved:
                issues.append('bound image is not both actual and approved in State')
            else:
                try:
                    external = bounded._read(root, image_path, 64 * 1024 * 1024,
                                             observed['project'])
                    if hashlib.sha256(external).hexdigest() != bound.get('image_sha256'):
                        issues.append('DOCX embedded image bytes differ from the bound approved file')
                except (OSError, ValueError) as exc:
                    issues.append('bound approved image cannot be read: ' + str(exc)[:256])
            hits = (_literal_hits_outside_ranges(text, body_reference, figure_ranges)
                    if isinstance(body_reference, str) else [])
            if len(hits) != 1:
                issues.append('DOCX body has no unique literal reference outside all bound Figure bookmarks')
            else:
                candidate_start = hits[0]
                candidate_end = candidate_start + len(body_reference)
                hyperlinks = [item for item in raw.get('hyperlinks', [])
                              if item.get('anchor') == bookmark_name
                              and not item.get('relationship_id')
                              and item.get('start') <= candidate_start
                              and item.get('end') >= candidate_end]
                if len(hyperlinks) != 1:
                    issues.append(
                        'DOCX body reference is not uniquely linked to the bound Figure bookmark'
                    )
                else:
                    body_reference_start = candidate_start
                    body_numbers = list(DOCX_BODY_FIGURE_NUMBER.finditer(body_reference))
                    caption_number = (figure_number.group('number')
                                      if figure_number is not None else None)
                    matching_numbers = (
                        body_numbers if caption_number is None else
                        [match for match in body_numbers
                         if match.group('number') == caption_number]
                    )
                    if len(matching_numbers) == 1:
                        body_reference_structural_number_start = (
                            candidate_start + matching_numbers[0].start('number'))
                        body_reference_structural_number_end = (
                            candidate_start + matching_numbers[0].end('number'))
            if type(body_reference_start) is int and row is not None:
                paragraph = next((item for item in raw['paragraphs']
                                  if item['start'] <= body_reference_start <= item['end']), None)
                expected = f"{source_file}:p{paragraph['index']}" if paragraph else None
                if expected is None or row['body_reference'] != expected:
                    issues.append('Framework body reference location differs from the active DOCX reference')
        checks.append({
            'figure_id': figure_id, 'fragment_id': fragment_id,
            'carrier_locator': {'kind': locator_kind, 'value': bookmark_name},
            'image_path': image_path,
            'identity_status': 'matched' if not issues else 'needs_review',
            'approval_freshness': 'not_assessed',
            'source_and_visual_semantics': 'not_assessed',
            'caption_text': caption, 'caption_start': caption_start,
            'caption_end': bookmark_end, 'source_file': source_file,
            'caption_structural_number_start': caption_structural_number_start,
            'caption_structural_number_end': caption_structural_number_end,
            'body_reference_text': body_reference,
            'body_reference_start': body_reference_start,
            'body_reference_end': (body_reference_start + len(body_reference)
                                   if type(body_reference_start) is int
                                   and isinstance(body_reference, str) else None),
            'body_reference_structural_number_start':
                body_reference_structural_number_start,
            'body_reference_structural_number_end':
                body_reference_structural_number_end,
            'issues': sorted(set(issues)),
        })
    return checks


def _numeric_tokens(text: str) -> list[tuple[Decimal, str, str]]:
    tokens = []
    for match in NUMBER.finditer(text):
        literal = match.group().replace(',', '').replace('−', '-')
        try:
            number = Decimal(literal)
        except DecimalException:
            continue
        after = text[match.end():match.end() + 40]
        if after.startswith('\\%') or after.startswith('%'):
            unit = 'percent'
        elif (re.match(r'^\s*\\[,;:!]\s*\\%', after)
              or re.match(r'^}\s*{\s*\\percent\b', after)
              or re.match(r'^\s*(?:percent|百分比)\b', after, re.I)):
            unit = 'ambiguous_percent_notation'
        else:
            unit = 'plain'
        tokens.append((number, unit, literal))
    return tokens


def _expected_number(claim: dict, b1: dict, state: dict, claim_contract: dict,
                     location: str) -> tuple[Decimal, str, str, int | None]:
    asserted = claim['assertion']
    ref = asserted['evidence_ref']
    kind, identifier = ref.split(':', 1)
    rows = b1['sources'] if kind == 'source' else b1['derivations']
    matches = [row for row in rows if row.get('id') == identifier]
    if len(matches) != 1 or matches[0].get('value_type') != 'scalar':
        raise NeedsReview('scalar original evidence is unavailable for this location')
    item = matches[0]
    value = Value('scalar', Decimal(str(item['value'])), item['unit'], item['identity'],
                  frozenset(item.get('physical_sources', [])))
    profile_id = claim.get('numeric_profile_id')
    if not profile_id:
        return converted(value, asserted['unit'], claim_contract).value, 'plain', 'raw', None
    profile = current_profile(state['paper_framework'].get('numeric_profile', []),
                              profile_id, item['identity']['metric'])
    target = converted(value, profile['unit'], claim_contract)
    places = profile.get(location + '_decimals')
    if type(places) is not int or not 0 <= places <= claim_contract['limits']['profile_decimals']:
        raise NeedsReview('location-specific Numeric Profile precision is missing')
    if profile['display_form'] not in ('decimal', 'integer', 'scientific', 'percent'):
        raise NeedsReview('non-scalar display form is outside this text scanner')
    with localcontext() as context:
        context.prec = claim_contract['limits']['decimal_precision']
        exponent = ((target.value.adjusted() if target.value else 0) - places
                    if profile['display_form'] == 'scientific' else -places)
        expected = target.value.quantize(Decimal(1).scaleb(exponent), rounding=ROUND_HALF_EVEN)
    return expected, 'percent' if profile['display_form'] == 'percent' else 'plain', profile['display_form'], places


def _literal_matches_profile(literal: str, form: str, places: int | None) -> bool:
    if ',' in literal:
        return False  # Thousands/decimal comma is locale dependent without an explicit format protocol.
    mantissa, separator, _ = literal.lower().partition('e')
    decimals = len(mantissa.partition('.')[2]) if '.' in mantissa else 0
    if form == 'raw':
        return True
    if form == 'scientific':
        return bool(separator) and decimals == places
    if separator:
        return False
    if form == 'integer':
        return '.' not in mantissa and places == 0
    return decimals == places


def _figure_caption_numeric_checks(state: dict, policy: dict, scan: dict, b1: dict,
                                   locations: list[dict], identity_checks: list[dict],
                                   source_checks: list[dict],
                                   claim_contract: dict) -> list[dict]:
    """Compare one literal Figure caption number with current B1 scalar evidence.

    This is a narrow numeric observation, not visual or caption semantic approval.
    A short optional caption, TeX macro, extra number, missing unit or missing
    location-specific precision cannot be promoted to a match.
    """
    bindings = policy.get('figure_bindings', [])
    if not bindings:
        return []
    framework = state['paper_framework']
    fragments = {row['id']: row for row in framework['paper_fragments']}
    claims = {row['id']: row for row in framework['claim_evidence']['claims']}
    b1_claims = {row['id']: row for row in b1['claims']}
    fragments_located = {row['id']: row for row in locations}
    identities = {row['figure_id']: row for row in identity_checks}
    sources = {row['figure_id']: row for row in source_checks}
    carrier_format = scan.get('carrier_format', 'latex')
    figures = (claim_figure.inspect_static_figures(scan)['figures']
               if carrier_format == 'latex' else [])
    checks = []
    for binding in bindings:
        figure_id = binding['figure_id']
        fragment_id = binding['fragment_id']
        check = {'figure_id': figure_id, 'fragment_id': fragment_id,
                 'status': 'not_assessed', 'visual_semantics': 'not_assessed',
                 'caption_semantic_support': 'not_established'}
        checks.append(check)
        identity = identities.get(figure_id, {})
        source = sources.get(figure_id, {})
        if identity.get('identity_status') != 'matched':
            check.update(status='needs_review', reason='Figure identity is not matched')
            continue
        if source.get('status') != 'current' or source.get('approval_freshness') != 'current':
            check.update(reason='current B1 Figure source and original approval bundle are not both established')
            continue
        fragment = fragments[fragment_id]
        linked = [dep.split(':', 1)[1] for dep in fragment['depends_on']
                  if dep.startswith('claim:')]
        if len(linked) != 1:
            check.update(reason='caption fragment needs exactly one direct claim')
            continue
        claim = claims[linked[0]]
        check['claim_id'] = claim['id']
        live_claim = b1_claims.get(claim['id'], {})
        if ('assertion' not in claim or live_claim.get('arithmetic_status') != 'checked'
                or live_claim.get('assertion_check', {}).get('status') != 'matched'):
            check.update(reason='one current scalar B1 claim assertion is required')
            continue
        if carrier_format == 'latex':
            _, label = _binding_locator(policy, binding)
            figure_matches = [row for row in figures if row.get('label') == label
                              and row.get('status') == 'located']
            if len(figure_matches) != 1:
                check.update(reason='one literal active Figure caption is required')
                continue
            figure = figure_matches[0]
            caption = figure['caption']
            source_file = figure['source_file']
            offset = figure['caption_location']['char_offset']
            masked = scan['files'][source_file]['masked']
            prefix = re.match(r'\\caption\s*\{', masked[offset:figure['end_offset']])
            if prefix is None:
                check.update(reason='short optional, starred or nonliteral caption is unsupported')
                continue
            caption_start = offset + prefix.end()
            if masked[caption_start:caption_start + len(caption)] != caption:
                check.update(reason='caption source span is not literal')
                continue
        else:
            caption = identity.get('caption_text')
            caption_start = identity.get('caption_start')
            source_file = identity.get('source_file')
            if (not isinstance(caption, str) or not caption
                    or type(caption_start) is not int or not isinstance(source_file, str)):
                check.update(reason='one literal DOCX Figure caption is required')
                continue
        tokens = list(NUMBER.finditer(caption))
        if carrier_format == 'docx':
            structural_start = identity.get('caption_structural_number_start')
            structural_end = identity.get('caption_structural_number_end')
            if type(structural_start) is int and type(structural_end) is int:
                tokens = [token for token in tokens
                          if not (caption_start + token.start() == structural_start
                                  and caption_start + token.end() == structural_end)]
        if len(tokens) != 1:
            check.update(reason='caption needs exactly one literal numeric value')
            continue
        number_match = tokens[0]
        literal = number_match.group()
        number_offset = caption_start + number_match.start()
        number_location = source_location(scan['files'], source_file, number_offset)
        check.update(source_file=source_file, line=number_location['line'],
                     literal=literal, number_offset=number_offset,
                     number_byte_offset=number_location['byte_offset'])
        fragment_location = fragments_located[fragment_id]
        if (fragment_location.get('status') != 'located'
                or fragment_location.get('source_file') != source_file
                or not fragment_location['offset'] <= number_offset < fragment_location['end_offset']):
            check.update(status='needs_review',
                         reason='caption number is outside the bound claim fragment span')
            continue
        try:
            if not claim.get('numeric_profile_id'):
                raise NeedsReview('caption needs a dedicated current Numeric Profile')
            asserted = claim['assertion']
            ref_kind, ref_id = asserted['evidence_ref'].split(':', 1)
            evidence_rows = b1['sources'] if ref_kind == 'source' else b1['derivations']
            evidence = [row for row in evidence_rows if row.get('id') == ref_id]
            if len(evidence) != 1 or evidence[0].get('value_type') != 'scalar':
                raise NeedsReview('caption assertion evidence is not one current scalar')
            profile = current_profile(framework.get('numeric_profile', []),
                                      claim['numeric_profile_id'], evidence[0]['identity']['metric'])
            unit = profile.get('unit')
            if not isinstance(unit, str) or not unit or unit == 'not_applicable':
                raise NeedsReview('caption Numeric Profile unit is not explicit')
            expected, _, form, places = _expected_number(
                claim, b1, state, claim_contract, 'figure_caption')
            if form == 'percent' and unit_info(unit, claim_contract)[2] != 'percent':
                raise NeedsReview('percent caption display requires an explicit percent unit')
            suffix = caption[number_match.end():]
            unit_match = re.match(r'\s+' + re.escape(unit) +
                                  r'(?=$|[\s.,;:!?，。；：！？])', suffix)
            remainder = suffix[unit_match.end():] if unit_match else ''
            if (unit_match is None
                    or re.match(r'\s*[\^/*·×⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻-]', remainder)
                    or re.search(r'\b(?:per|each|every)\b|每', remainder, re.I)
                    or any(re.search(r'(?<!\w)' + re.escape(other) + r'(?!\w)',
                                     remainder)
                           for other in claim_contract['units'] if other != unit)):
                check.update(status='needs_review', reason='caption numeric unit is absent or ambiguous')
                continue
            if ',' in literal:
                check.update(status='needs_review', reason='comma numeric notation has no declared locale')
                continue
            observed_value = Decimal(literal.replace('−', '-'))
            check.update(observed_value=str(observed_value), expected_value=str(expected),
                         display_form=form, display_places=places, unit=unit)
            if observed_value != expected:
                check['status'] = 'conflict'
            elif _literal_matches_profile(literal, form, places):
                check['status'] = 'matched'
            else:
                check.update(status='needs_review', reason='literal form or precision differs from Figure caption Numeric Profile')
        except (EvidenceError, DecimalException, KeyError, ValueError) as exc:
            check.update(reason=str(exc)[:512])
    return checks


def _current_paper_figures(root, state, policy, framework, scan, main, observed):
    """Reconcile requested figures, the selected manuscript and live source evidence."""
    issues = []
    bindings = policy.get('figure_bindings', [])
    bound_ids = {row['figure_id'] for row in bindings}
    registry = (claim_figure.parse_framework_figure_rows(framework)
                if claim_figure.SECTION.search(framework) else {})
    required = claim_figure.planned_paper_figures(framework)
    mechanism = {}
    graphics = []
    mechanism_paths = []
    mechanism_files = set()
    for figure_id, row in registry.items():
        program = row['plotting_program']
        if re.match(r'^(?:表|table\b|tab[_-])', figure_id, re.I):
            continue
        required.add(figure_id)
        if figure_id in bound_ids or not program.endswith(('.mechanism.yaml', '.drawio')):
            continue
        # The registry identifies the editable source or its specification.
        relative = (program if program.endswith('.mechanism.yaml')
                    else program.removesuffix('.drawio') + '.mechanism.yaml')
        _, spec = _read_yaml(root, relative, 2 * 1024 * 1024, observed['project'])
        if spec.get('figure_id') != figure_id:
            raise EvidenceError('机理图编号与登记规格不符: ' + figure_id)
        for implementation in ('scripts/sync_project.py', 'scripts/generate_mechanism_drawio.py',
                               'scripts/validate_drawio_figure.py', 'scripts/runtime_assurance.py'):
            bounded._read(ROOT, implementation, 2 * 1024 * 1024, observed['skill'])
        import sync_project
        snapshot = sync_project.RUNTIME_ASSURANCE.ProjectStateSnapshot.capture(root)
        contract_raw = bounded._read(ROOT, 'core/output_contract.yaml', 2 * 1024 * 1024, observed['skill'])
        check = sync_project.inspect_mechanism_delivery(
            root, snapshot, safe_yaml.safe_load(contract_raw), write_requested=False, mechanism_spec=relative)
        merge_read_sets(observed, {'project': check['observed_sources']})
        if check['status'] != 'passed':
            issues.extend(check['issues'])
            continue
        artifact = spec['artifact']
        mechanism_files.update((relative, artifact['editable_source'], artifact['preview']))
        mechanism_files.update(artifact['final_exports'])
        if program not in {artifact['spec_source'], artifact['editable_source']}:
            raise EvidenceError('图表登记的可编辑源与规格不一致: ' + figure_id)
        exports = [path.strip().strip('`') for path in re.split(r'<br\s*/?>|[;；]', row['export_file'])]
        for path in sorted(set(exports).intersection(artifact['final_exports'])):
            if path in mechanism:
                raise EvidenceError('两幅机理图共用同一导出文件: ' + path)
            mechanism[path] = (figure_id, row['paper_caption'])
    seen = set(bound_ids)
    if scan.get('carrier_format') == 'docx':
        docx = scan['docx']
        bound_events = set()
        by_name = {item['name']: item for item in docx['bookmarks']}
        for binding in bindings:
            bookmark = by_name.get(binding['carrier_locator']['value'])
            if bookmark:
                bound_events.update(event['order'] for event in docx['image_events']
                                    if bookmark['start_order'] < event['order'] < bookmark['end_order'])
        images = {item['relationship_id']: item['sha256'] for item in docx['images']}
        for event in docx['image_events']:
            if event['order'] in bound_events:
                continue
            digest = images.get(event['relationship_id'])
            paragraph = docx['paragraphs'][event['paragraph'] - 1]
            matches = [path for path, (_, caption) in mechanism.items()
                       if digest == observed['project'].get(path) and caption and caption in paragraph['text']]
            if len(matches) != 1:
                issues.append(f"DOCX 第 {event['paragraph']} 段的图片缺少来源绑定")
            else:
                path = matches[0]
                seen.add(mechanism[path][0])
                mechanism_paths.append(path)
    else:
        static = claim_figure.inspect_static_figures(scan)
        if static['status'] != 'scanned' or static.get('loose_graphics'):
            issues.append('选定 LaTeX 稿有未定位的图片')
        labels = {row['carrier_locator']['value'] for row in bindings}
        for fig in static['figures']:
            if fig.get('label') in labels:
                continue
            token = fig.get('image')
            resolved = (main.parent / token).resolve() if token else None
            path = resolved.relative_to(root).as_posix() if resolved and resolved.is_relative_to(root) else None
            if path not in mechanism or mechanism[path][1] != fig.get('caption'):
                issues.append(f"LaTeX 图片缺少来源绑定: {fig.get('label') or token}")
                continue
            figure_id = mechanism[path][0]
            seen.add(figure_id)
            mechanism_paths.append(path)
            graphics.append({'figure_id': figure_id, 'image_token': token, 'image_path': path})
    if PAPER.preprocessing_figure_required(state) and not any(
        '预处理' in registry.get(figure_id, {}).get('figure_role', '')
        or '数据预处理/' in registry.get(figure_id, {}).get('plotting_program', '')
        for figure_id in seen
    ):
        issues.append('实际数据变换缺少登记并入文的预处理图')
    issues.extend('选定稿缺少必交或预登记图: ' + figure_id for figure_id in sorted(required - seen))
    return {'issues': issues, 'mechanism_graphics': graphics, 'mechanism_paths': mechanism_paths,
            'mechanism_files': sorted(mechanism_files)}


def _suggested_stale(state: dict, fragments: list[dict], claims: list[dict]) -> tuple[list[str], list[dict], list[str]]:
    by_id = {row['id']: row for row in fragments}
    claim_by_id = {row['id']: row for row in claims}
    text_to_ids: dict[str, list[str]] = {}
    for row in claims:
        text_to_ids.setdefault(row['text'], []).append(row['id'])
    suggestions, paths, issues = set(), [], []
    for question, entry in state.get('subproblems', {}).items():
        for disposition in entry.get('analysis_evidence_dispositions', []) or []:
            if disposition.get('status', 'current') != 'current' or disposition.get('disposition') not in ('modify', 'reject'):
                continue
            target = disposition.get('target_claim', '')
            claim_ids = ([target] if target in claim_by_id else text_to_ids.get(target, []))
            if len(claim_ids) != 1:
                issues.append(f"{question}/{disposition.get('id')}: disposition target cannot be linked to one B1 claim")
                continue
            queue = [(row['id'], ['claim:' + claim_ids[0], row['id']]) for row in fragments
                     if 'claim:' + claim_ids[0] in row.get('depends_on', [])]
            seen = set()
            while queue:
                fragment_id, path = queue.pop(0)
                if fragment_id in seen:
                    continue
                seen.add(fragment_id)
                suggestions.add(fragment_id)
                paths.append({'disposition_id': disposition['id'], 'question': question,
                              'disposition': disposition['disposition'], 'path': path})
                queue.extend((row['id'], path + [row['id']]) for row in fragments
                             if row['id'] not in seen and fragment_id in row.get('depends_on', []))
    return sorted(suggestions), paths, issues


def inspect_project(project_root: str | Path, *, tex_main: str | Path = 'final_latex/main.tex') -> dict:
    root = Path(project_root).expanduser().resolve()
    report = _report()
    observed = report['observed_sources']
    source_recheck_checks: list[dict] = []
    source_audit_cache: dict = {}
    state: dict = {}
    try:
        if (root / JOURNAL_RELATIVE_PATH).exists() or (root / JOURNAL_RELATIVE_PATH).is_symlink():
            raise EvidenceError('pending project transaction requires recovery')
        _, state = _read_yaml(root, STATE, 2 * 1024 * 1024, observed['project'])
        if not isinstance(state, dict) or not isinstance(state.get('paper_framework'), dict):
            raise EvidenceError('project state or paper framework is malformed')
        if issue := PAPER.current_issue(state, required=True):
            raise EvidenceError(issue)
        framework = state['paper_framework']
        if 'claim_consumption_policy' not in framework:
            report['reason'] = 'No B2 opt-in policy; original routes remain unchanged.'
            return report
        _, contract = _read_yaml(ROOT, CONTRACT, 2 * 1024 * 1024, observed['skill'])
        schema = safe_yaml.safe_load(bounded._read(ROOT, SCHEMA, 2 * 1024 * 1024, observed['skill']).decode('utf-8'))
        _, claim_contract = _read_yaml(ROOT, CLAIM_CONTRACT, 2 * 1024 * 1024, observed['skill'])
        for path in ('scripts/claim_consumption.py', 'scripts/paper_policy.py', 'scripts/claim_tex.py', 'scripts/prepare_cumcm_class.py',
                     'scripts/validate_project_state.py', safe_yaml.SOURCE_RELATIVE_PATH):
            bounded._read(ROOT, path, 2 * 1024 * 1024, observed['skill'])
        if contract.get('version') != '1.8.0':
            raise EvidenceError('unsupported B2 contract version')
        policy = framework['claim_consumption_policy']
        if isinstance(policy, Mapping) and (policy.get('figure_bindings') or PAPER.policy_pair(policy) == PAPER.CURRENT):
            bounded._read(ROOT, 'scripts/claim_figure.py', 2 * 1024 * 1024,
                          observed['skill'])
            if any(isinstance(item, Mapping) and item.get('source_bindings')
                   for item in policy.get('figure_bindings', [])):
                for path in ('scripts/claim_figure_source.py', 'scripts/project_snapshot.py',
                             'scripts/artifact_fingerprint.py', 'scripts/stage_code.py',
                             'scripts/claim_workbook.py', 'scripts/claim_values.py'):
                    bounded._read(ROOT, path, 2 * 1024 * 1024, observed['skill'])
                import claim_figure_source
        if isinstance(policy, Mapping):
            report['mode'] = policy.get('mode') if isinstance(policy.get('mode'), str) else None
            report['policy_protocol_version'] = (policy.get('protocol_version')
                                                 if isinstance(policy.get('protocol_version'), str) else None)
        validator = Draft202012Validator({'$ref': '#/$defs/claim_consumption_policy', '$defs': schema['$defs']})
        error = next(validator.iter_errors(policy), None)
        if error:
            raise EvidenceError('B2 policy schema: ' + error.message[:4096])
        issues = _validate_claim_consumption_policy(framework)
        fragment_issues, _ = _validate_paper_fragments(framework)
        issues.extend(fragment_issues)
        if issues:
            raise EvidenceError('B2 policy relations: ' + '; '.join(issues[:8]))
        if 'claim_evidence' not in framework:
            raise EvidenceError('B2 policy requires an explicit B1 claim record')
        fragment_validator = Draft202012Validator({'$ref': '#/$defs/paper_fragment_entry', '$defs': schema['$defs']})
        for index, fragment in enumerate(framework.get('paper_fragments', [])):
            error = next(fragment_validator.iter_errors(fragment), None)
            if error:
                raise EvidenceError(f'paper fragment {index} schema: ' + error.message[:4096])
        raw = bounded._read(root, FRAMEWORK, 2 * 1024 * 1024, observed['project'])
        framework_text = raw.decode('utf-8-sig')
        normalized = framework_text.replace('\r\n', '\n').replace('\r', '\n')
        expected_hash = framework.get('sha256')
        if expected_hash and expected_hash.lower() != hashlib.sha256(normalized.encode('utf-8')).hexdigest():
            raise EvidenceError('paper_framework.sha256 does not match current Framework bytes')
        _check_projection(framework, framework_text)
        b1 = claim_evidence.inspect_project(root)
        report['b1_status'] = b1['status']
        if 'observed_sources' in b1:
            merge_read_sets(observed, b1['observed_sources'])
        if b1['status'] != 'evidence_checked':
            report['status'] = 'blocked' if b1['status'] == 'blocked' else 'needs_review'
            report['issues'].append('live B1 source qualification or assertion check is not evidence_checked')
            report['b1_errors'] = b1.get('errors', [])
            return report
        bindings = policy.get('figure_bindings', [])
        if bindings:
            registry = claim_figure.parse_framework_figure_rows(framework_text)
            for binding in bindings:
                if binding.get('source_bindings'):
                    check = claim_figure_source.inspect_source_binding(
                        root, state, binding, registry.get(binding['figure_id'], {}),
                        b1, observed, claim_contract, cache=source_audit_cache)
                    source_recheck_checks.append(check)
                else:
                    check = {'figure_id': binding['figure_id'], 'status': 'not_assessed',
                             'approval_freshness': 'not_assessed',
                             'issues': ['Figure source bindings are not declared']}
                report['figure_source_checks'].append(check)
        carrier_format, entrypoint, main_path = _selected_carrier(root, policy, tex_main)
        report['carrier_format'] = carrier_format
        if carrier_format == 'docx':
            bounded._read(ROOT, 'scripts/claim_docx.py', 2 * 1024 * 1024,
                          observed['skill'])
            raw_docx = claim_docx.scan_docx(main_path)
            if isinstance(raw_docx.get('sha256'), str):
                merge_read_sets(observed, {'project': {entrypoint: raw_docx['sha256']}})
            scan = _docx_as_text_scan(raw_docx, entrypoint)
            report['docx_scan'] = {
                'status': raw_docx['status'], 'issues': raw_docx['issues'],
                'paragraph_count': len(raw_docx['paragraphs']),
                'bookmark_count': len(raw_docx['bookmarks']),
                'image_count': len(raw_docx['images']),
                'scope': raw_docx['scope'],
            }
        else:
            scan = scan_static_latex(
                root, main_path,
                selected_carrier=PAPER.policy_pair(policy) in PAPER.SELECTED_FORMATS,
            )
        for path, entry in scan['files'].items():
            merge_read_sets(observed, {'project': {path: entry['sha256']}})
        scan_summary = {'status': scan['status'], 'active_files': scan['active_files'],
                        'issues': scan['issues'],
                        'scope': ('literal_static_include_source_only_no_macro_expansion_or_pdf'
                                  if carrier_format == 'latex' else
                                  'main_document_body_only_normalized_ooxml_text')}
        report['paper_scan'] = scan_summary
        if carrier_format == 'latex':
            report['tex_scan'] = scan_summary
        if scan['status'] != 'scanned':
            report['status'] = scan['status']
            return report
        fragments = framework.get('paper_fragments', [])
        locations = _locations(fragments, scan)
        bound_fragments = {binding['fragment_id'] for binding in bindings}
        if PAPER.policy_pair(policy) == PAPER.CURRENT:
            for row in locations:
                if (row['status'] == 'located' and row['kind'] == 'figure_or_table_claim'
                        and row['id'] not in bound_fragments):
                    end = claim_figure.table_row_end(scan, row['source_file'], row['offset'])
                    if end is None:
                        row.update(status='not_assessed', reason='表格主张锚点未落在选定稿件的表行')
                    else:
                        row['end_offset'] = min(row['end_offset'], end)
            report['paper_figures'] = _current_paper_figures(
                root, state, policy, framework_text, scan, main_path, observed)
            report['issues'].extend(report['paper_figures']['issues'])
        report['fragment_locations'] = [{key: value for key, value in row.items()
                                         if key not in ('offset', 'end_offset', 'segment_end')}
                                         for row in locations]
        if carrier_format == 'latex':
            claim_linked = {fragment['id'] for fragment in fragments
                            if any(dep.startswith('claim:') for dep in fragment['depends_on'])}
            claim_anchors = [fragment.get('anchor', '') for fragment in fragments
                             if fragment['id'] in claim_linked and fragment.get('anchor')]
            definitions: dict[tuple[str, str], list[str]] = {}
            for definition in scan.get('custom_definitions', []):
                key = (str(definition.get('kind')), str(definition.get('name')))
                definitions.setdefault(key, []).append(str(definition.get('body') or ''))
            generated_structure = re.compile(
                r'\\(?:caption|includegraphics|label|ref|pageref|autoref|input|include|'
                r'import|subimport|subfile|subfileinclude|inputfrom|includefrom|'
                r'subinputfrom|subincludefrom|phantom|hphantom|vphantom|texorpdfstring|'
                r'invisible|visible|uncover|only|alt|onslide|color|textcolor)\b|'
                r'\\begin\s*\{figure\*?\}', re.I,
            )
            custom_command_reference = re.compile(
                r'\\(?P<name>[A-Za-z@][A-Za-z0-9@:_]*)')
            custom_environment_reference = re.compile(
                r'\\begin\s*\{(?P<name>[A-Za-z@]+)\}')
            sensitivity_cache: dict[tuple[str, str], bool] = {}

            def definition_sensitive(key: tuple[str, str],
                                     trail: frozenset[tuple[str, str]] = frozenset()) -> bool:
                """Conservatively follow project-local macro aliases without executing TeX."""
                if key in sensitivity_cache:
                    return sensitivity_cache[key]
                if key in trail:
                    return True
                bodies = definitions.get(key, [])
                if not bodies:
                    return True
                nested_trail = trail | {key}
                for body in bodies:
                    if (not body or GLOBAL_OPTIMAL.search(body) or BROAD_ROBUST.search(body)
                            or generated_structure.search(body)
                            or any(anchor in body for anchor in claim_anchors)
                            or NUMBER.search(body)):
                        sensitivity_cache[key] = True
                        return True
                    references = [
                        ('command', match.group('name'))
                        for match in custom_command_reference.finditer(body)
                    ]
                    references.extend(
                        ('environment', match.group('name'))
                        for match in custom_environment_reference.finditer(body)
                    )
                    if any(
                        (reference in definitions
                         and definition_sensitive(reference, nested_trail))
                        or (reference not in definitions
                            and reference[0] == 'command'
                            and reference[1] not in SELECTED_LITERAL_BODY_COMMANDS)
                        or (reference not in definitions
                            and reference[0] == 'environment'
                            and reference[1] not in SELECTED_LITERAL_ENVIRONMENTS)
                        for reference in references
                    ):
                        sensitivity_cache[key] = True
                        return True
                sensitivity_cache[key] = False
                return False

            for macro_issue in scan.get('issues', []):
                if macro_issue.get('code') in {
                    'unsupported_definition_form', 'unbounded_redefinition',
                    'global_rendering_assignment', 'preamble_rendering_effect',
                    'preamble_custom_macro_effect', 'opaque_macro_in_preamble',
                    'preamble_environment_unsupported',
                }:
                    reason = {
                        'unsupported_definition_form':
                            'unassessed TeX definition form can alter selected paper rendering',
                        'unbounded_redefinition':
                            'unbounded TeX redefinition can alter selected paper rendering',
                        'global_rendering_assignment':
                            'global TeX rendering assignment can alter selected paper rendering',
                        'preamble_rendering_effect':
                            'preamble rendering command can alter selected paper rendering',
                        'preamble_custom_macro_effect':
                            'preamble custom macro can alter selected paper rendering',
                        'opaque_macro_in_preamble':
                            'unassessed preamble macro can alter selected paper rendering',
                        'preamble_environment_unsupported':
                            'unassessed preamble environment can alter selected paper rendering',
                    }[macro_issue.get('code')]
                    report['issues'].append(
                        f"{reason}: {macro_issue.get('path')}:{macro_issue.get('line')}"
                    )
                    continue
                if macro_issue.get('code') in {
                    'rendering_macro_in_body', 'opaque_macro_in_body',
                    'opaque_environment_in_body',
                }:
                    report['issues'].append(
                        ('rendering macro can alter the selected paper body: '
                         if macro_issue.get('code') == 'rendering_macro_in_body' else
                         'unassessed body macro can alter the selected paper body: '
                         if macro_issue.get('code') == 'opaque_macro_in_body' else
                         'unassessed body environment can alter the selected paper body: ') +
                        f"{macro_issue.get('path')}:{macro_issue.get('line')}"
                    )
                    continue
                if macro_issue.get('code') != 'custom_macro_in_body':
                    continue
                offset = macro_issue.get('char_offset')
                if type(offset) is not int:
                    continue
                definition_key = (str(macro_issue.get('custom_kind')),
                                  str(macro_issue.get('name')))
                sensitive = definition_sensitive(definition_key)
                invocation_end = macro_issue.get('end_offset')
                alters_claim_literal = (
                    type(invocation_end) is int
                    and any(
                        row['id'] in claim_linked and row.get('status') == 'located'
                        and row.get('source_file') == macro_issue.get('path')
                        and offset < row['end_offset'] and invocation_end > row['offset']
                        for row in locations
                    )
                )
                if sensitive or alters_claim_literal:
                    report['issues'].append(
                        'custom macro generates or can alter claim/Figure evidence: '
                        f"{macro_issue.get('path')}:{macro_issue.get('line')}"
                    )
        report['figure_identity_checks'] = (
            _figure_identity_checks(
                root, state, policy, framework_text, scan, locations, observed,
                main_path.parent.resolve())
            if carrier_format == 'latex' else
            _docx_figure_identity_checks(
                root, state, policy, framework_text, scan, locations, observed)
        )
        sources_by_figure = {row['figure_id']: row for row in report['figure_source_checks']}
        for row in report['figure_identity_checks']:
            source = sources_by_figure.get(row['figure_id'], {})
            row['source_qualification'] = source.get('status', 'not_assessed')
            row['approval_freshness'] = source.get('approval_freshness', 'not_assessed')
        report['figure_caption_numeric_checks'] = _figure_caption_numeric_checks(
            state, policy, scan, b1, locations, report['figure_identity_checks'],
            report['figure_source_checks'], claim_contract)
        structural_reference_spans = [
            (row['source_file'], row['body_reference_structural_number_start'],
             row['body_reference_structural_number_end'])
            for row in report['figure_identity_checks']
            if row.get('identity_status') == 'matched'
            and isinstance(row.get('source_file'), str)
            and type(row.get('body_reference_structural_number_start')) is int
            and type(row.get('body_reference_structural_number_end')) is int
        ]
        structural_reference_spans.extend(
            (row['source_file'], row['caption_structural_number_start'],
             row['caption_structural_number_end'])
            for row in report['figure_identity_checks']
            if row.get('identity_status') == 'matched'
            and isinstance(row.get('source_file'), str)
            and type(row.get('caption_structural_number_start')) is int
            and type(row.get('caption_structural_number_end')) is int
        )
        by_id = {row['id']: row for row in locations}
        report['registered_location_gaps'] = [item['id'] for item in fragments
            if any(dep.startswith('claim:') for dep in item['depends_on'])
            and by_id[item['id']]['status'] != 'located']
        claims = framework['claim_evidence']['claims']
        claim_by_id = {row['id']: row for row in claims}
        (report['unregistered_wording_candidates'], report['unregistered_wording_overflow'],
         wording_issue) = _unregistered_wording(scan, fragments, locations, claim_by_id,
                                               observed['skill'],
                                               skip_figure_spans=PAPER.policy_pair(policy) not in PAPER.SELECTED_FORMATS)
        if wording_issue:
            report['issues'].append(wording_issue)
        gaps = False
        for obligation in policy['required_consumptions']:
            for kind in obligation['fragment_kinds']:
                linked = [item for item in fragments if item['kind'] == kind
                          and 'claim:' + obligation['claim_id'] in item['depends_on']]
                located = [item['id'] for item in linked if by_id[item['id']]['status'] == 'located'
                           and item['status'] == 'current']
                status = 'located' if located else 'gap'
                gaps |= status == 'gap'
                report['required_coverage'].append({'claim_id': obligation['claim_id'],
                    'fragment_kind': kind, 'status': status, 'fragment_ids': located,
                    'registered_fragment_ids': [item['id'] for item in linked]})
        for fragment in fragments:
            location = by_id[fragment['id']]
            if location['status'] != 'located':
                continue
            prose = _fragment_text(scan, location)
            linked_ids = [dep.split(':', 1)[1] for dep in fragment['depends_on'] if dep.startswith('claim:')]
            scopes = ({fragment['scope']} if fragment['scope'] in state.get('subproblems', {}) else
                      {claim_by_id[claim_id]['scope'] for claim_id in linked_ids
                       if claim_by_id[claim_id]['scope'] in state.get('subproblems', {})})
            for scope in sorted(scopes):
                subproblem = state['subproblems'][scope]
                if subproblem.get('optimality_claim') in ('heuristic', 'local', 'bounded', 'none') and GLOBAL_OPTIMAL.search(prose):
                    report['wording_findings'].append({'fragment_id': fragment['id'], 'question': scope,
                        'code': 'global_optimality_exceeds_registered_status', 'status': 'needs_review'})
                if subproblem.get('result_analysis_status') == 'not_required' and BROAD_ROBUST.search(prose):
                    report['wording_findings'].append({'fragment_id': fragment['id'], 'question': scope,
                        'code': 'broad_robustness_without_required_analysis', 'status': 'needs_review'})
            if len(linked_ids) > 1:
                report['numeric_checks'].append({'fragment_id': fragment['id'], 'status': 'not_assessed',
                    'reason': 'multiple linked claims need explicit numeric attribution'})
                continue
            if not linked_ids:
                continue
            claim = claim_by_id[linked_ids[0]]
            if 'assertion' not in claim:
                continue
            table_claim = fragment['kind'] == 'figure_or_table_claim'
            if table_claim and (PAPER.policy_pair(policy) != PAPER.CURRENT or fragment['id'] in bound_fragments):
                report['numeric_checks'].append({'claim_id': claim['id'], 'fragment_id': fragment['id'],
                    'status': 'not_assessed', 'reason': 'figure/table caption location and display profile need a later protocol'})
                continue
            location_kind = ('table' if table_claim else
                             'abstract' if fragment['kind'] == 'abstract_claim' else 'body')
            check = {'claim_id': claim['id'], 'fragment_id': fragment['id'],
                     'source_file': location['source_file'], 'line': location['line'],
                     'status': 'not_assessed'}
            try:
                expected, expected_unit, form, places = _expected_number(
                    claim, b1, state, claim_contract, location_kind)
                numeric_prose = prose
                if carrier_format == 'docx':
                    # A hand-numbered Figure prefix or a declared body reference
                    # may fall inside the source span between two registered
                    # anchors.  Those literals identify structure; they are not
                    # result claims and must not create a false multi-number hit.
                    chars = list(prose)
                    for path, start, end in structural_reference_spans:
                        if path != location['source_file']:
                            continue
                        overlap_start = max(start, location['offset'])
                        overlap_end = min(end, location['end_offset'])
                        for index in range(overlap_start, overlap_end):
                            chars[index - location['offset']] = ' '
                    numeric_prose = ''.join(chars)
                tokens = _numeric_tokens(numeric_prose)
                if len(tokens) == 1:
                    observed_value, observed_unit, literal = tokens[0]
                    if ',' in literal:
                        check.update(status='needs_review', reason='comma numeric notation has no declared locale')
                    elif observed_unit != expected_unit:
                        check.update(status='needs_review', reason='literal unit notation needs human attribution')
                    elif observed_value != expected:
                        check['status'] = 'conflict'
                    elif _literal_matches_profile(literal, form, places):
                        check['status'] = 'matched'
                    else:
                        check.update(status='needs_review', reason='literal form or precision differs from Numeric Profile')
                    check.update(observed_value=str(observed_value), expected_value=str(expected),
                                 display_form=form, display_places=places)
                elif len(tokens) == 0:
                    check.update(status='needs_review', reason='no scalar literal located in fragment span')
                else:
                    check.update(status='needs_review', reason='multiple numeric literals require human attribution')
            except (EvidenceError, DecimalException, KeyError, ValueError) as exc:
                check.update(status='needs_review', reason=str(exc)[:512])
            report['numeric_checks'].append(check)
        suggestions, paths, unresolved = _suggested_stale(state, fragments, claims)
        report['suggested_stale_fragment_ids'] = suggestions
        report['stale_reason_paths'] = paths
        report['issues'].extend(unresolved)
        matched_ids = {row['fragment_id'] for row in report['numeric_checks'] if row['status'] == 'matched'}
        checked_spans = [(row['source_file'], row['offset'], row['end_offset']) for row in locations
                         if row['status'] == 'located' and row['id'] in matched_ids]
        for segment in scan['segments']:
            if not segment['in_document']:
                continue
            path = segment['path']
            entry = scan['files'][path]
            masked = entry.get('prose', entry['masked'])
            for match in NUMBER.finditer(masked, segment['start'], segment['end']):
                if any(p == path and start <= match.start() < end for p, start, end in checked_spans):
                    continue
                if any(p == path and start <= match.start() and match.end() <= end
                       for p, start, end in structural_reference_spans):
                    continue
                if len(report['unregistered_candidates']) >= 100:
                    break
                report['unregistered_candidates'].append({'source_file': path,
                    **source_location(scan['files'], path, match.start()),
                    'literal': match.group(), 'status': 'candidate_needs_review'})
        if any(row['status'] == 'conflict' for row in report['numeric_checks']):
            report['status'] = 'blocked'
        elif (gaps or report['registered_location_gaps'] or suggestions or
              report['wording_findings'] or report['unregistered_wording_candidates'] or
              report['unregistered_wording_overflow'] or report['issues'] or
              any(row['identity_status'] != 'matched' for row in report['figure_identity_checks']) or
              any(row['status'] != 'current' for row in report['figure_source_checks']
                  if row['figure_id'] in {b['figure_id'] for b in source_recheck_checks}) or
              any(row['status'] in ('needs_review', 'not_assessed') for row in report['numeric_checks']) or
              report['unregistered_candidates']):
            report['status'] = 'needs_review'
        else:
            report['status'] = 'observed'
    except (OSError, ValueError, TypeError, KeyError, AttributeError, yaml.YAMLError) as exc:
        report['status'] = 'blocked'
        report['errors'].append(str(exc)[:4096])
    finally:
        try:
            if (root / JOURNAL_RELATIVE_PATH).exists() or (root / JOURNAL_RELATIVE_PATH).is_symlink():
                raise EvidenceError('pending project transaction appeared during inspection')
            if source_recheck_checks:
                drift = claim_figure_source.recheck_source_discovery(
                    root, state, source_recheck_checks)
                if drift:
                    raise EvidenceError('Figure source discovery changed: ' + '; '.join(drift[:8]))
            bounded._recheck(root, observed['project'])
            bounded._recheck(ROOT, observed['skill'])
        except (OSError, ValueError, RuntimeError) as exc:
            report['status'] = 'blocked'
            report['errors'].append('read-set conflict: ' + str(exc)[:4096])
    return report


def formal_text_gate(project_root: str | Path, *,
                     tex_main: str | Path = 'final_latex/main.tex') -> dict:
    """Apply only the explicit B2 1.2.0 static modular LaTeX text gate.

    The result is an ephemeral decision with a complete B1/B2 read set, not a
    persisted approval. ``not_applicable`` preserves the old delivery route.
    """
    root = Path(project_root).expanduser().resolve()
    result = {'status': 'failed', 'issues': [],
              'observed_sources': {'project': {}, 'skill': {}},
              'human_semantic_coverage': 'not_assessed'}
    observed = result['observed_sources']
    try:
        if (root / JOURNAL_RELATIVE_PATH).exists() or (root / JOURNAL_RELATIVE_PATH).is_symlink():
            raise EvidenceError('pending project transaction requires recovery')
        if not (root / STATE).is_file():
            observed['project'][STATE] = None
            result.update(status='not_applicable', reason='No project State for B2 opt-in.')
            return result
        _, state = _read_yaml(root, STATE, 2 * 1024 * 1024, observed['project'])
        if not isinstance(state, dict):
            raise EvidenceError('project state is malformed')
        if 'paper_framework' not in state:
            result.update(status='not_applicable', reason='No paper framework or B2 opt-in policy.')
            return result
        if not isinstance(state['paper_framework'], dict):
            raise EvidenceError('paper framework is malformed')
        policy = state['paper_framework'].get('claim_consumption_policy', None)
        if PAPER.current_project(state) or PAPER.policy_pair(policy) == PAPER.CURRENT:
            return formal_figure_gate(root, tex_main=tex_main)
        if 'claim_consumption_policy' not in state['paper_framework']:
            result.update(status='not_applicable', reason='No B2 opt-in policy.')
            return result
        if not isinstance(policy, Mapping):
            raise EvidenceError('B2 policy must be a mapping')
        pair = (policy.get('protocol_version'), policy.get('mode'))
        result['policy_protocol_version'], result['mode'] = pair
        if pair in (('1.0.0', 'observe'), ('1.1.0', 'propagate')):
            bounded._read(ROOT, safe_yaml.SOURCE_RELATIVE_PATH, 2 * 1024 * 1024, observed['skill'])
            schema = safe_yaml.safe_load(bounded._read(ROOT, SCHEMA, 2 * 1024 * 1024,
                                                   observed['skill']).decode('utf-8'))
            validator = Draft202012Validator({'$ref': '#/$defs/claim_consumption_policy',
                                               '$defs': schema['$defs']})
            error = next(validator.iter_errors(policy), None)
            if error:
                raise EvidenceError('B2 policy schema: ' + error.message[:4096])
            issues = _validate_claim_consumption_policy(state['paper_framework'])
            fragment_issues, _ = _validate_paper_fragments(state['paper_framework'])
            issues.extend(fragment_issues)
            if issues:
                raise EvidenceError('B2 policy relations: ' + '; '.join(issues[:8]))
            result.update(status='not_applicable', reason='B2 policy does not opt into formal text enforcement.')
            return result
        if pair != ('1.2.0', 'enforce_latex_text'):
            raise EvidenceError('unsupported B2 policy protocol_version/mode pair')
        main = Path(tex_main)
        if main.is_absolute():
            main = main.resolve()
        else:
            main = (root / main).resolve()
        if main != (root / 'final_latex/main.tex').resolve():
            raise EvidenceError('B2 formal text gate requires final_latex/main.tex')
        audit = inspect_project(root, tex_main=tex_main)
        merge_read_sets(observed, audit.get('observed_sources', {}))
        result['audit_status'] = audit['status']
        result['b1_status'] = audit['b1_status']
        result['fragment_locations'] = audit['fragment_locations']
        if audit['status'] != 'observed':
            result['issues'].append('B2 live claim consumption audit is not observed: ' + audit['status'])
        for field in ('errors', 'issues'):
            result['issues'].extend(str(issue) for issue in audit.get(field, []))
        scan = audit.get('tex_scan', {})
        if scan.get('status') != 'scanned' or len(set(scan.get('active_files', []))) < 2:
            result['issues'].append('B2 formal text gate requires a proven active modular static LaTeX include graph')
        if audit.get('b1_status') != 'evidence_checked':
            result['issues'].append('live B1 source and assertion qualification is not evidence_checked')
        for item in audit['fragment_locations']:
            if item['status'] == 'located' and item['fragment_status'] != 'current':
                result['issues'].append(f"active fragment is not current: {item['id']}")
        allowed_kinds = {'abstract_claim', 'question_result_text'}
        for fragment in state['paper_framework'].get('paper_fragments', []):
            if not any(dep.startswith('claim:') for dep in fragment['depends_on']):
                continue
            if fragment['kind'] not in allowed_kinds:
                result['issues'].append(f"claim-linked fragment kind is outside the formal text gate: {fragment['id']}")
            if fragment['status'] != 'current':
                result['issues'].append(f"claim-linked fragment is not current: {fragment['id']}")
        for item in audit['required_coverage']:
            if item['fragment_kind'] not in allowed_kinds:
                result['issues'].append(
                    f"required fragment kind is outside the formal text gate: {item['claim_id']}/{item['fragment_kind']}")
            if item['status'] != 'located':
                result['issues'].append(
                    f"required text consumption is not current and located: {item['claim_id']}/{item['fragment_kind']}")
        if audit['registered_location_gaps']:
            result['issues'].append('registered claim-linked fragment location gaps: ' +
                                    ', '.join(audit['registered_location_gaps']))
        for item in audit['numeric_checks']:
            if item['status'] != 'matched':
                result['issues'].append(f"numeric claim text is not matched: {item['fragment_id']}/{item['status']}")
        if audit['wording_findings']:
            result['issues'].append('registered claim wording needs review')
        if audit['unregistered_candidates']:
            result['issues'].append('unregistered numeric candidates need review')
        if audit['unregistered_wording_candidates']:
            result['issues'].append('unregistered strong wording candidates need review')
        if audit['unregistered_wording_overflow']:
            result['issues'].append('unregistered strong wording candidate overflow needs review')
        if audit['suggested_stale_fragment_ids']:
            result['issues'].append('current analysis dispositions suggest stale claim fragments')
        result['issues'] = sorted(set(result['issues']))
        if not result['issues']:
            result['status'] = 'passed'
    except (OSError, ValueError, TypeError, KeyError, AttributeError, yaml.YAMLError) as exc:
        result['issues'].append(str(exc)[:4096])
    finally:
        try:
            if (root / JOURNAL_RELATIVE_PATH).exists() or (root / JOURNAL_RELATIVE_PATH).is_symlink():
                raise EvidenceError('pending project transaction appeared during formal text gate')
            bounded._recheck(root, observed['project'])
            bounded._recheck(ROOT, observed['skill'])
        except (OSError, ValueError, RuntimeError) as exc:
            result['status'] = 'failed'
            result['issues'].append('read-set conflict: ' + str(exc)[:4096])
    return result


def formal_figure_gate(project_root: str | Path, *,
                       tex_main: str | Path = 'final_latex/main.tex') -> dict:
    """Gate the explicit 1.3/1.4 LaTeX or 1.5 selected-carrier Figure chain.

    A passing result identifies already approved, current Figure files for a
    separate delivery proof. It does not approve visual evidence, the whole
    caption claim, or human semantic coverage.
    """
    root = Path(project_root).expanduser().resolve()
    result = {'status': 'failed', 'issues': [],
              'observed_sources': {'project': {}, 'skill': {}},
              'human_semantic_coverage': 'not_assessed',
              'policy_protocol_version': None, 'mode': None,
              'carrier_format': None,
              'fragment_locations': [], 'figure_image_paths': [],
              'figure_graphic_bindings': []}
    observed = result['observed_sources']
    state: dict = {}
    audit: dict = {}
    try:
        if (root / JOURNAL_RELATIVE_PATH).exists() or (root / JOURNAL_RELATIVE_PATH).is_symlink():
            raise EvidenceError('pending project transaction requires recovery')
        if not (root / STATE).is_file():
            observed['project'][STATE] = None
            result.update(status='not_applicable', reason='No project State for B2 opt-in.')
            return result
        _, state = _read_yaml(root, STATE, 2 * 1024 * 1024, observed['project'])
        if not isinstance(state, dict):
            raise EvidenceError('project state is malformed')
        if issue := PAPER.current_issue(state, required=True):
            result['policy_protocol_version'] = PAPER.CURRENT_FORMAT
            raise EvidenceError(issue)
        framework = state.get('paper_framework')
        if framework is None or (isinstance(framework, dict)
                                 and 'claim_consumption_policy' not in framework):
            result.update(status='not_applicable', reason='No B2 Figure gate opt-in policy.')
            return result
        if not isinstance(framework, dict):
            raise EvidenceError('paper framework is malformed')
        policy = framework['claim_consumption_policy']
        if not isinstance(policy, Mapping):
            raise EvidenceError('B2 policy must be a mapping')
        pair = (policy.get('protocol_version'), policy.get('mode'))
        result['policy_protocol_version'], result['mode'] = pair
        if pair in (('1.0.0', 'observe'), ('1.1.0', 'propagate'),
                    ('1.2.0', 'enforce_latex_text')):
            bounded._read(ROOT, safe_yaml.SOURCE_RELATIVE_PATH, 2 * 1024 * 1024, observed['skill'])
            schema = safe_yaml.safe_load(bounded._read(ROOT, SCHEMA, 2 * 1024 * 1024,
                                                   observed['skill']).decode('utf-8'))
            validator = Draft202012Validator({'$ref': '#/$defs/claim_consumption_policy',
                                               '$defs': schema['$defs']})
            error = next(validator.iter_errors(policy), None)
            if error:
                raise EvidenceError('B2 policy schema: ' + error.message[:4096])
            issues = _validate_claim_consumption_policy(framework)
            fragment_issues, _ = _validate_paper_fragments(framework)
            issues.extend(fragment_issues)
            if issues:
                raise EvidenceError('B2 policy relations: ' + '; '.join(issues[:8]))
            result.update(status='not_applicable',
                          reason='B2 policy does not opt into the formal Figure chain.')
            return result
        if pair not in {
            ('1.3.0', 'enforce_latex_text_and_figure_chain'),
            ('1.4.0', 'enforce_latex_text_and_figure_chain'),
            ('1.5.0', 'enforce_selected_paper_claim_chain'), PAPER.CURRENT,
        }:
            raise EvidenceError('unsupported B2 policy protocol_version/mode pair')
        carrier_format, _, main = _selected_carrier(root, policy, tex_main)
        result['carrier_format'] = carrier_format
        if pair not in PAPER.SELECTED_FORMATS and main != (root / 'final_latex/main.tex').resolve():
            raise EvidenceError('B2 formal Figure gate requires final_latex/main.tex')
        audit = inspect_project(root, tex_main=main)
        merge_read_sets(observed, audit.get('observed_sources', {}))
        for key in ('status', 'b1_status'):
            result['audit_status' if key == 'status' else key] = audit[key]
        for key in ('fragment_locations', 'figure_identity_checks', 'figure_source_checks',
                    'figure_caption_numeric_checks'):
            result[key] = audit.get(key, [])
        if pair == PAPER.CURRENT:
            result['mechanism_files'] = audit.get('paper_figures', {}).get('mechanism_files', [])
        if audit['status'] not in ('observed', 'needs_review'):
            result['issues'].append('B2 live claim consumption audit is not available: ' + audit['status'])
        for field in ('errors', 'issues'):
            result['issues'].extend(str(issue) for issue in audit.get(field, []))
        paper_scan = audit.get('paper_scan', audit.get('tex_scan', {}))
        minimum_files = 1 if pair in PAPER.SELECTED_FORMATS else 2
        if (paper_scan.get('status') != 'scanned'
                or len(set(paper_scan.get('active_files', []))) < minimum_files):
            result['issues'].append(
                'B2 formal Figure gate requires a fully assessed selected paper carrier'
                if minimum_files == 1 else
                'B2 formal Figure gate requires a proven active modular static LaTeX include graph')
        if audit.get('b1_status') != 'evidence_checked':
            result['issues'].append('live B1 source and assertion qualification is not evidence_checked')
        for item in audit['fragment_locations']:
            if item['status'] == 'located' and item['fragment_status'] != 'current':
                result['issues'].append(f"active fragment is not current: {item['id']}")
        bindings = policy.get('figure_bindings', [])
        if not isinstance(bindings, list) or (not bindings and pair != PAPER.CURRENT):
            result['issues'].append('B2 formal Figure gate requires nonempty Figure bindings')
            bindings = []
        required_kinds = {kind for obligation in policy.get('required_consumptions', [])
                          for kind in obligation.get('fragment_kinds', [])}
        needed = {'abstract_claim', 'question_result_text'}
        if bindings or pair != PAPER.CURRENT:
            needed.add('figure_or_table_claim')
        if not needed <= required_kinds:
            result['issues'].append('B2 formal Figure gate requires abstract, result-body and Figure obligations')
        allowed_kinds = {'abstract_claim', 'question_result_text', 'figure_or_table_claim'}
        locations = {row['id']: row for row in audit.get('fragment_locations', [])}
        for fragment in framework.get('paper_fragments', []):
            if not any(dep.startswith('claim:') for dep in fragment['depends_on']):
                continue
            fragment_id = fragment['id']
            if fragment['kind'] not in allowed_kinds:
                result['issues'].append(f'claim-linked fragment kind is outside the formal Figure gate: {fragment_id}')
            if fragment['status'] != 'current' or locations.get(fragment_id, {}).get('status') != 'located':
                result['issues'].append(f'claim-linked fragment is not current and located: {fragment_id}')
        for row in audit.get('required_coverage', []):
            if row['fragment_kind'] not in allowed_kinds:
                result['issues'].append(
                    f"required fragment kind is outside the formal Figure gate: {row['claim_id']}/{row['fragment_kind']}")
            if row['status'] != 'located':
                result['issues'].append(
                    f"required consumption is not current and located: {row['claim_id']}/{row['fragment_kind']}")
        if audit.get('registered_location_gaps'):
            result['issues'].append('registered claim-linked fragment location gaps: ' +
                                    ', '.join(audit['registered_location_gaps']))
        for row in audit.get('numeric_checks', []):
            if row['status'] != 'matched' and row['fragment_id'] not in {
                    binding.get('fragment_id') for binding in bindings}:
                result['issues'].append(
                    f"numeric claim text is not matched: {row['fragment_id']}/{row['status']}")
        for field, issue in (
            ('wording_findings', 'registered claim wording needs review'),
            ('unregistered_wording_candidates', 'unregistered strong wording candidates need review'),
            ('suggested_stale_fragment_ids', 'current analysis dispositions suggest stale claim fragments'),
        ):
            if audit.get(field):
                result['issues'].append(issue)
        if audit.get('unregistered_wording_overflow'):
            result['issues'].append('unregistered strong wording candidate overflow needs review')
        identity = {row['figure_id']: row for row in audit.get('figure_identity_checks', [])}
        source = {row['figure_id']: row for row in audit.get('figure_source_checks', [])}
        caption = {row['figure_id']: row for row in audit.get('figure_caption_numeric_checks', [])}
        ids = {row.get('figure_id') for row in bindings}
        if any(len(rows) != len(bindings) or set(table) != ids
               for rows, table in ((audit.get('figure_identity_checks', []), identity),
                                   (audit.get('figure_source_checks', []), source),
                                   (audit.get('figure_caption_numeric_checks', []), caption))):
            result['issues'].append('declared Figure audit checks are incomplete or ambiguous')
        matched_caption_numbers = set()
        for binding in bindings:
            figure_id = binding['figure_id']
            figure_identity = identity.get(figure_id, {})
            figure_source = source.get(figure_id, {})
            figure_caption = caption.get(figure_id, {})
            if figure_identity.get('identity_status') != 'matched':
                result['issues'].append(f'Figure identity is not matched: {figure_id}')
            if (figure_source.get('status') != 'current'
                    or figure_source.get('approval_freshness') != 'current'):
                result['issues'].append(f'Figure source or original approval freshness is not current: {figure_id}')
            if figure_caption.get('status') != 'matched':
                result['issues'].append(f'Figure caption scalar numeric check is not matched: {figure_id}')
            else:
                matched_caption_numbers.add((figure_caption.get('source_file'),
                                             figure_caption.get('number_byte_offset'),
                                             figure_caption.get('literal')))
                claim_id = figure_caption.get('claim_id')
                declared = {kind for obligation in policy['required_consumptions']
                            if obligation['claim_id'] == claim_id
                            for kind in obligation['fragment_kinds']}
                if not {'abstract_claim', 'question_result_text', 'figure_or_table_claim'} <= declared:
                    result['issues'].append(
                        f'Figure claim lacks its own abstract, result-body or Figure obligation: {figure_id}')
            fragment = locations.get(binding['fragment_id'], {})
            if fragment.get('status') != 'located' or fragment.get('fragment_status') != 'current':
                result['issues'].append(f"bound Figure fragment is not current and located: {figure_id}")
        for candidate in audit.get('unregistered_candidates', []):
            if (candidate.get('source_file'), candidate.get('byte_offset'),
                    candidate.get('literal')) not in matched_caption_numbers:
                result['issues'].append('unregistered numeric candidates need review')
                break
        if len(audit.get('unregistered_candidates', [])) >= 100:
            result['issues'].append('unregistered numeric candidate report reached its limit')
        if carrier_format == 'latex' and paper_scan.get('status') == 'scanned':
            scan = scan_static_latex(
                root, main,
                selected_carrier=pair in PAPER.SELECTED_FORMATS,
            )
            for path, entry in scan['files'].items():
                merge_read_sets(observed, {'project': {path: entry['sha256']}})
            figures = claim_figure.inspect_static_figures(scan)
            if scan['status'] != 'scanned' or figures['status'] != 'scanned':
                result['issues'].append('active Figure source structure is not fully assessed')
            else:
                graphic_rows = list(audit.get("paper_figures", {}).get("mechanism_graphics", []))
                for binding in bindings:
                    _, label = _binding_locator(policy, binding)
                    hits = [row for row in figures['figures']
                            if row.get('label') == label and row['status'] == 'located']
                    if len(hits) != 1 or not hits[0].get('image'):
                        result['issues'].append('declared Figure literal image token is absent or ambiguous: ' +
                                                binding['figure_id'])
                        continue
                    graphic_rows.append({'figure_id': binding['figure_id'],
                                         'image_token': hits[0]['image'],
                                         'image_path': binding['image_path']})
                by_token = {}
                for row in graphic_rows:
                    prior = by_token.setdefault(row['image_token'], row['image_path'])
                    if prior != row['image_path']:
                        result['issues'].append('one literal Figure image token maps to different approved paths')
                if not result['issues'] and (graphic_rows or pair == PAPER.CURRENT):
                    result['figure_graphic_bindings'] = sorted(graphic_rows, key=lambda row: row['figure_id'])
                    result['figure_image_paths'] = sorted({row['image_path'] for row in graphic_rows})
                    result['status'] = 'passed'
        elif carrier_format == 'docx' and paper_scan.get('status') == 'scanned':
            if not result['issues'] and (bindings or pair == PAPER.CURRENT):
                result['figure_image_paths'] = sorted({row['image_path'] for row in bindings} |
                    set(audit.get('paper_figures', {}).get('mechanism_paths', [])))
                result['status'] = 'passed'
    except (OSError, ValueError, TypeError, KeyError, AttributeError, yaml.YAMLError) as exc:
        result['issues'].append(str(exc)[:4096])
    finally:
        try:
            if (root / JOURNAL_RELATIVE_PATH).exists() or (root / JOURNAL_RELATIVE_PATH).is_symlink():
                raise EvidenceError('pending project transaction appeared during formal Figure gate')
            if audit.get('figure_source_checks'):
                import claim_figure_source
                drift = claim_figure_source.recheck_source_discovery(
                    root, state, audit['figure_source_checks'])
                if drift:
                    raise EvidenceError('Figure source discovery changed: ' + '; '.join(drift[:8]))
            bounded._recheck(root, observed['project'])
            bounded._recheck(ROOT, observed['skill'])
        except (OSError, ValueError, RuntimeError) as exc:
            result['status'] = 'failed'
            result['issues'].append('read-set conflict: ' + str(exc)[:4096])
        result['issues'] = sorted(set(result['issues']))
        if result['status'] != 'passed':
            result['figure_image_paths'] = []
            result['figure_graphic_bindings'] = []
    return result


def formal_paper_gate(project_root: str | Path) -> dict:
    """Check the selected manuscript and its current source evidence."""
    result = formal_figure_gate(project_root)
    if result.get('policy_protocol_version') in {'1.5.0', PAPER.CURRENT_FORMAT}:
        return result
    if result.get('status') == 'not_applicable':
        return result
    return {
        **result,
        'status': 'not_applicable',
        'reason': 'B2 policy does not select the 1.5.0 paper-carrier gate.',
        'issues': [], 'figure_image_paths': [], 'figure_graphic_bindings': [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project_root', type=Path)
    parser.add_argument('--tex-main', type=Path, default=Path('final_latex/main.tex'))
    args = parser.parse_args()
    result = inspect_project(args.project_root, tex_main=args.tex_main)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return EXIT[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
