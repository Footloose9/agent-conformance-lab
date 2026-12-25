#!/usr/bin/env python3
import json
from pathlib import Path
import subprocess
import sys
import unittest

from acl62_compare import compare

# Synthetic only: never used as the reported OpenClaw head in these tests.
SYNTHETIC_HEAD = 'a' * 40
REPORTED_HEAD = '902de7fd0ef2a322d75b76461952b003ccc05ee'


def a2a(baseline='pass', candidate='pass', **overrides):
    row = {
        'kind': 'a2a', 'mode': 'execution',
        'baseline_revision': '5f931b8a25fe66789f987ec4a55fc16ee9fe41ee',
        'candidate_revision': 'bdd9c9edfaeb11c33714fee059bd73c65ddda4d9',
        'tck_revision': '5e6f37c2d38eb3d7684686243c34d365c83df49b',
        'transport': 'fixture-transport', 'version': 'fixture-version',
        'behavior': 'fixture-behavior',
        'baseline_requirement': 'fixture:baseline-requirement',
        'candidate_requirement': 'fixture:candidate-requirement',
        'tck_assertion': 'fixture:tck-assertion',
        'baseline_execution_evidence': 'fixture:runs#baseline',
        'candidate_execution_evidence': 'fixture:runs#candidate',
        'baseline_outcome': baseline, 'candidate_outcome': candidate,
    }
    return {**row, **overrides}


def r018(mode='execution', **overrides):
    return {'kind': 'r018', 'mode': mode, 'transport': 'local-provider-lifecycle',
            'version': 'fixture-version', 'behavior': 'R018 silent expiry', **overrides}


def report(*rows, **extras):
    return compare({'issue': 62, 'rows': list(rows), **extras})


def resolved(*rows):
    return report(*rows, openclaw_head_resolution={
        'revision': SYNTHETIC_HEAD, 'evidence': 'fixture:head-resolution',
    })['comparisons'][0]


class ComparatorTests(unittest.TestCase):
    def test_a2a_outcome_matrix(self):
        for before, after, expected in [
            ('pass', 'pass', 'PASS'), ('pass', 'fail', 'REGRESSION'),
            ('fail', 'pass', 'IMPROVEMENT'), ('fail', 'fail', 'FAIL'),
        ]:
            with self.subTest(before=before, after=after):
                result = report(a2a(before, after))['comparisons'][0]
                self.assertEqual(result['result'], expected)
                self.assertEqual(result['qualification']['function']['status'], 'UNKNOWN')

    def test_missing_evidence_is_not_failure_or_success(self):
        row = a2a('fail', 'fail')
        del row['candidate_execution_evidence']
        result = report(row)['comparisons'][0]
        self.assertEqual(result['result'], 'UNKNOWN')
        self.assertEqual(result['admitted_outcomes'], {'baseline': 'FAIL',
                                                       'candidate': 'UNKNOWN'})
        self.assertEqual(result['missing'], ['candidate_execution_evidence'])
        row = a2a()
        del row['tck_assertion']
        result = report(row)['comparisons'][0]
        self.assertEqual(result['result'], 'UNKNOWN')
        self.assertEqual(result['admitted_outcomes']['candidate'], 'UNKNOWN')

    def test_exact_pins_and_explicit_scope(self):
        for field, bad in [('baseline_revision', 'b' * 40),
                           ('candidate_revision', 'bdd9c9ed'),
                           ('tck_revision', 'c' * 40), ('transport', ' '),
                           ('version', ''), ('behavior', 1)]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                report(a2a(**{field: bad}))
        output = report(a2a(), a2a(transport='other'), a2a(version='other'))
        self.assertEqual(len(output['comparisons']), 3)

    def test_dimensions_are_independent(self):
        q = {'function': {'status': 'PASS', 'evidence': 'fixture:function-review'},
             'rights': {'status': 'HOLD', 'evidence': 'fixture:rights-review'},
             'integration': {'status': 'PASS', 'evidence': 'fixture:integration'}}
        result = report(a2a(qualification=q))['comparisons'][0]
        self.assertEqual({k: v['status'] for k, v in result['qualification'].items()},
                         {'function': 'PASS', 'rights': 'HOLD', 'integration': 'PASS',
                          'review': 'UNKNOWN', 'deployment': 'UNKNOWN'})
        with self.assertRaisesRegex(ValueError, 'function PASS'):
            report(a2a('pass', 'fail', qualification=q))
        with self.assertRaisesRegex(ValueError, 'rights.evidence'):
            report(a2a(qualification={'rights': {'status': 'PASS'}}))

    def test_duplicate_scope_and_contradictions(self):
        for second in [a2a(), a2a(candidate='fail')]:
            with self.assertRaisesRegex(ValueError, 'duplicate comparison scope'):
                report(a2a(), second)
        with self.assertRaisesRegex(ValueError, 'duplicate comparison scope'):
            report(r018(), r018('structural'))
        with self.assertRaisesRegex(ValueError, 'duplicate execution locator'):
            report(a2a(candidate_execution_evidence='fixture:runs#baseline'))
        with self.assertRaisesRegex(ValueError, 'candidate_outcome'):
            report(a2a(candidate='timeout'))
        with self.assertRaisesRegex(ValueError, 'unexpected fields'):
            resolved(r018('structural', candidate_outcome='pass'))

    def test_reported_openclaw_head_is_not_an_exact_pin(self):
        output = report(r018('structural'), r018_patch_blob='fixture:archived-patch')
        pins = output['pins']
        self.assertEqual(pins['openclaw_main_reported'], REPORTED_HEAD)
        self.assertEqual(len(REPORTED_HEAD), 39)
        self.assertEqual(pins['openclaw_historical'], '2aab24fbb4a346ee201da31821d62e079e28e707')
        self.assertEqual(pins['r018_patch_base'], 'cf5cf7a8c609d8b26bd81495634eda973a2e4742')
        self.assertEqual(pins['r018_patch_blob'], 'fixture:archived-patch')
        self.assertIsNone(pins['openclaw_head_resolution'])
        self.assertEqual(output['comparisons'][0]['result'], 'UNKNOWN')
        self.assertIn('openclaw_head_resolution', output['comparisons'][0]['missing'])
        with self.assertRaisesRegex(ValueError, '40-hex'):
            report(openclaw_head_resolution={'revision': REPORTED_HEAD, 'evidence': 'x'})
        with self.assertRaisesRegex(ValueError, 'resolved OpenClaw head'):
            report(r018(candidate_revision=SYNTHETIC_HEAD))

    def test_r018_red_green_requires_a_red_control_and_exact_head(self):
        row = r018(baseline_revision=SYNTHETIC_HEAD, candidate_revision=SYNTHETIC_HEAD,
                   regression_design='fixture:shared-assertion-and-control',
                   baseline_outcome='fail', candidate_outcome='pass',
                   baseline_execution_evidence='fixture:control',
                   candidate_execution_evidence='fixture:native')
        self.assertEqual(resolved(row)['result'], 'RED_GREEN')
        self.assertEqual(resolved({**row, 'baseline_outcome': 'pass'})['result'],
                         'CONTROL_NOT_RED')
        self.assertEqual(resolved({**row, 'candidate_outcome': 'fail'})['result'],
                         'CANDIDATE_FAIL')
        with self.assertRaisesRegex(ValueError, 'baseline_revision'):
            resolved({**row, 'baseline_revision': 'b' * 40})
        del row['regression_design']
        self.assertEqual(resolved(row)['result'], 'UNKNOWN')

    def test_marker_inspection_alone_is_not_structural_coverage(self):
        row = r018('structural', candidate_revision=SYNTHETIC_HEAD,
                   source_evidence='fixture:marker-not-found')
        self.assertEqual(resolved(row)['result'], 'UNKNOWN')
        row.update(structural_rationale='fixture explanation of equivalent invariant',
                   source_evidence='fixture:equivalent-current-path',
                   coverage_evidence='fixture:coverage-argument')
        result = resolved(row)
        self.assertEqual(result['result'], 'STRUCTURAL_COVERAGE')
        self.assertNotIn('admitted_outcomes', result)

    def test_crosswalk_links_do_not_claim_verification(self):
        output = report(a2a(), r018(), crosswalk='portfolio.md#acl-62',
                        report_ref='evidence/acl62.json')
        self.assertIs(output['upstream_verified'], False)
        self.assertEqual([x['evidence'] for x in output['crosswalk_entries']],
                         ['evidence/acl62.json#/comparisons/0',
                          'evidence/acl62.json#/comparisons/1'])
        self.assertEqual(output['crosswalk_entries'][0]['version'], 'fixture-version')
        self.assertEqual(report(a2a())['crosswalk_entries'], [])

    def test_cli_rejects_duplicate_members_before_comparison(self):
        script = Path(__file__).with_name('acl62_compare.py')
        command = [sys.executable, str(script)]
        invalid = '{"issue":62,"rows":[{"candidate_outcome":"pass","candidate_outcome":"fail"}]}'
        proc = subprocess.run(command, input=invalid, text=True, capture_output=True)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, '')
        self.assertIn('duplicate JSON member', proc.stderr)
        valid = json.dumps({'issue': 62, 'rows': [a2a('pass', 'fail')]})
        proc = subprocess.run(command, input=valid, text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['comparisons'][0]['result'], 'REGRESSION')


if __name__ == '__main__':
    unittest.main()
