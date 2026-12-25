#!/usr/bin/env python3
"""Compare supplied ACL issue 62 evidence; do not verify upstream behavior."""
import json
import re
import sys

A2A_BASE = '5f931b8a25fe66789f987ec4a55fc16ee9fe41ee'
A2A_HEAD = 'bdd9c9edfaeb11c33714fee059bd73c65ddda4d9'
A2A_TCK = '5e6f37c2d38eb3d7684686243c34d365c83df49b'
OPENCLAW_HISTORICAL = '2aab24fbb4a346ee201da31821d62e079e28e707'
OPENCLAW_REPORTED = '902de7fd0ef2a322d75b76461952b003ccc05ee'
R018_PATCH_BASE = 'cf5cf7a8c609d8b26bd81495634eda973a2e4742'
DIMENSIONS = ('function', 'rights', 'integration', 'review', 'deployment')
SCOPE = ('transport', 'version', 'behavior')
SIDES = ('baseline', 'candidate')
COMMON = {'kind', 'mode', *SCOPE, 'baseline_revision', 'candidate_revision',
          'qualification'}
RUN = {f'{side}_{suffix}' for side in SIDES
       for suffix in ('outcome', 'execution_evidence')}
A2A = {'tck_revision', 'baseline_requirement', 'candidate_requirement',
       'tck_assertion'}
STRUCTURE = {'structural_rationale', 'source_evidence', 'coverage_evidence'}


def object_fields(value, allowed, label):
    if not isinstance(value, dict):
        raise ValueError(f'{label} must be an object')
    if value.keys() - allowed:
        raise ValueError(f'{label}: unexpected fields {sorted(value.keys() - allowed)}')


def text(value, label):
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f'{label}: expected nonempty text without surrounding whitespace')
    return value


def revision(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{40}', value):
        raise ValueError(f'{label}: expected a full lowercase 40-hex revision')
    return value


def exact(row, field, expected):
    if revision(row.get(field), field) != expected:
        raise ValueError(f'{field}: revision does not match the comparison pin')


def qualifications(row, result):
    supplied = row.get('qualification', {})
    object_fields(supplied, set(DIMENSIONS), 'qualification')
    output = {}
    for dimension in DIMENSIONS:
        entry = supplied.get(dimension, {'status': 'UNKNOWN'})
        object_fields(entry, {'status', 'evidence'}, dimension)
        status = entry.get('status')
        if status not in ('PASS', 'HOLD', 'UNKNOWN'):
            raise ValueError(f'{dimension}: invalid qualification status')
        if 'evidence' in entry or status != 'UNKNOWN':
            text(entry.get('evidence'), f'{dimension}.evidence')
        if dimension == 'function' and status == 'PASS' and result not in (
            'PASS', 'IMPROVEMENT', 'RED_GREEN', 'STRUCTURAL_COVERAGE'
        ):
            raise ValueError('function PASS requires positive comparison evidence')
        output[dimension] = dict(entry)
    return output


def execution(row, requirements, missing):
    refs = [row.get(f'{side}_execution_evidence') for side in SIDES]
    if refs[0] is not None and refs[0] == refs[1]:
        raise ValueError('duplicate execution locator: identify each run separately')
    admitted = {}
    for side in SIDES:
        outcome_key = f'{side}_outcome'
        evidence_key = f'{side}_execution_evidence'
        if outcome_key in row and row[outcome_key] not in ('pass', 'fail'):
            raise ValueError(f'{outcome_key}: expected pass or fail')
        needed = (*requirements[side], outcome_key, evidence_key)
        absent = [field for field in needed if field not in row]
        missing.update(absent)
        admitted[side] = 'UNKNOWN' if absent else row[outcome_key].upper()
    return admitted


def compare_row(row, resolved_head):
    if not isinstance(row, dict):
        raise ValueError('comparison row must be an object')
    kind, mode = row.get('kind'), row.get('mode')
    if kind == 'a2a' and mode == 'execution':
        extra = A2A | RUN
    elif kind == 'r018' and mode == 'execution':
        extra = RUN | {'regression_design'}
    elif kind == 'r018' and mode == 'structural':
        extra = STRUCTURE
    else:
        raise ValueError('unsupported kind/mode combination')
    object_fields(row, COMMON | extra, 'comparison')
    key = (kind, *(text(row.get(field), field) for field in SCOPE))
    for field in extra & row.keys():
        if field != 'tck_revision' and not field.endswith('_outcome'):
            text(row[field], field)

    missing = set()
    legs = None
    result = 'UNKNOWN'
    if kind == 'a2a':
        exact(row, 'baseline_revision', A2A_BASE)
        exact(row, 'candidate_revision', A2A_HEAD)
        exact(row, 'tck_revision', A2A_TCK)
        legs = execution(row, {side: (f'{side}_requirement', 'tck_assertion')
                               for side in SIDES}, missing)
        result = {('PASS', 'PASS'): 'PASS', ('PASS', 'FAIL'): 'REGRESSION',
                  ('FAIL', 'PASS'): 'IMPROVEMENT', ('FAIL', 'FAIL'): 'FAIL'}.get(
                      tuple(legs.values()), 'UNKNOWN')
    elif resolved_head is None:
        if row.keys() & (extra | {'baseline_revision', 'candidate_revision'}):
            raise ValueError('R018 scoped evidence requires a resolved OpenClaw head')
        missing.add('openclaw_head_resolution')
        if mode == 'execution':
            legs = execution(row, dict.fromkeys(SIDES, ('regression_design',)), missing)
        else:
            missing.update(STRUCTURE)
    else:
        exact(row, 'candidate_revision', resolved_head)
        if mode == 'execution':
            exact(row, 'baseline_revision', resolved_head)
            legs = execution(row, dict.fromkeys(SIDES, ('regression_design',)), missing)
            result = {('FAIL', 'PASS'): 'RED_GREEN',
                      ('PASS', 'PASS'): 'CONTROL_NOT_RED',
                      ('FAIL', 'FAIL'): 'CANDIDATE_FAIL',
                      ('PASS', 'FAIL'): 'CONTROL_NOT_RED_AND_CANDIDATE_FAIL'}.get(
                          tuple(legs.values()), 'UNKNOWN')
        else:
            if 'baseline_revision' in row:
                raise ValueError('structural evidence has no execution baseline')
            missing.update(STRUCTURE - row.keys())
            if not missing:
                result = 'STRUCTURAL_COVERAGE'

    output = {field: value for field, value in row.items() if field != 'qualification'}
    output.update(result=result, missing=sorted(missing),
                  qualification=qualifications(row, result))
    if legs is not None:
        output['admitted_outcomes'] = legs
        if kind == 'r018':
            output['execution_roles'] = {'baseline': 'negative_control',
                                         'candidate': 'unmodified_current_head'}
    return key, output


def compare(document):
    object_fields(document, {'issue', 'rows', 'openclaw_head_resolution',
                             'r018_patch_blob', 'crosswalk', 'report_ref'}, 'document')
    if type(document.get('issue')) is not int or document['issue'] != 62:
        raise ValueError('issue must be the integer 62')
    if not isinstance(document.get('rows'), list):
        raise ValueError('rows must be an array')

    resolution = None
    head = None
    if 'openclaw_head_resolution' in document:
        resolution = document['openclaw_head_resolution']
        object_fields(resolution, {'revision', 'evidence'}, 'openclaw_head_resolution')
        head = revision(resolution.get('revision'), 'openclaw_head_resolution.revision')
        text(resolution.get('evidence'), 'openclaw_head_resolution.evidence')
    patch = None
    if 'r018_patch_blob' in document:
        patch = text(document['r018_patch_blob'], 'r018_patch_blob')
    linked = 'crosswalk' in document or 'report_ref' in document
    if linked:
        crosswalk = text(document.get('crosswalk'), 'crosswalk')
        report_ref = text(document.get('report_ref'), 'report_ref')
        if '#' in report_ref:
            raise ValueError('report_ref must not have a fragment')

    report = {
        'issue': 62, 'upstream_verified': False,
        'pins': {'a2a_catalog_historical': A2A_BASE, 'a2a_registry_observed': A2A_HEAD,
                 'a2a_tck_unchanged': A2A_TCK, 'openclaw_historical': OPENCLAW_HISTORICAL,
                 'openclaw_main_reported': OPENCLAW_REPORTED,
                 'openclaw_head_resolution': resolution,
                 'r018_patch_base': R018_PATCH_BASE, 'r018_patch_blob': patch},
        'comparisons': [], 'crosswalk_entries': [],
    }
    seen = set()
    for index, row in enumerate(document['rows']):
        try:
            key, output = compare_row(row, head)
            if key in seen:
                raise ValueError(f'duplicate comparison scope: {key!r}')
        except ValueError as exc:
            raise ValueError(f'rows[{index}]: {exc}') from exc
        seen.add(key)
        report['comparisons'].append(output)
        if linked:
            report['crosswalk_entries'].append({
                'crosswalk': crosswalk, 'kind': key[0], **dict(zip(SCOPE, key[1:])),
                'evidence': f'{report_ref}#/comparisons/{index}',
            })
    return report


def unique_object(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError(f'duplicate JSON member: {key!r}')
        output[key] = value
    return output


def invalid_constant(value):
    raise ValueError(f'invalid JSON constant: {value}')


def main():
    try:
        document = json.load(sys.stdin, object_pairs_hook=unique_object,
                             parse_constant=invalid_constant)
        report = compare(document)
    except (ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    json.dump(report, sys.stdout, indent=2, sort_keys=True)
    print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
