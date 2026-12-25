from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlsplit

from tools.lifecycle_reconciler import summarize
from tools.public_integrity_observer import (
    APP, CONTEXT, all_rows, observe, project_with_observation, scope_digest,
)
from tools.reconciliation_store import canonical, retain


HEAD, BASE, OTHER = 'a' * 40, 'b' * 40, 'c' * 40
NOW = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
NAME = 'Footloose9/agent-conformance-lab'
ROOT = '/repos/' + NAME


def check(**changes):
    row = dict(id=88, name=CONTEXT, app={'id': APP}, head_sha=HEAD,
               status='completed', conclusion='action_required',
               external_id='opaque-test-receipt', completed_at='2026-01-02T11:59:00Z')
    return dict(row, **changes)


class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.spec = dict(repository_id=1463327141, pull_request=2, candidate=HEAD,
                         base=BASE, target_ref='refs/heads/main', policy_digest='d' * 64,
                         generation=1, paid=None)
        self.config = dict(repository=NAME, spec=self.spec, max_age_seconds=300,
                           receipt=dict(scope_digest=scope_digest(self.spec), run_id=88,
                                        external_id='opaque-test-receipt'))
        self.runs = [check()]
        self.suites = []
        self.direct = None
        self.reads = 0
        self.base_after = BASE
        self.head_after = HEAD
        self.tip = BASE
        self.repository_id = 1463327141
        self.pr_base_repo_id = 1463327141

    def fetch(self, url):
        parsed = urlsplit(url)
        path = parsed.path
        if path == ROOT:
            return dict(full_name=NAME, id=self.repository_id)
        if path == ROOT + '/pulls/2':
            self.reads += 1
            return dict(number=2, head={'sha': HEAD if self.reads == 1 else self.head_after},
                        base=dict(sha=BASE if self.reads == 1 else self.base_after, ref='main',
                                  repo={'id': self.pr_base_repo_id}))
        if path == ROOT + '/git/ref/heads/main':
            return dict(ref='refs/heads/main', object=dict(type='commit', sha=self.tip))
        if path == ROOT + '/commits/' + HEAD + '/check-runs':
            query = parse_qs(parsed.query)
            self.assertEqual(query['filter'], ['all'])
            self.assertEqual(query['check_name'], [CONTEXT])
            self.assertEqual(query['page'], ['1'])
            return dict(total_count=len(self.runs), check_runs=self.runs)
        if path == ROOT + '/commits/' + HEAD + '/check-suites':
            return dict(total_count=len(self.suites), check_suites=self.suites)
        if path == ROOT + '/check-runs/88':
            return self.runs[0] if self.direct is None else self.direct
        raise AssertionError(url)

    def observation(self):
        self.reads = 0
        return observe(self.config, self.fetch, lambda: NOW)

    def test_bound_action_required_is_not_lifecycle_evidence(self):
        observation = self.observation()
        self.assertEqual(observation['outcome'], 'action_required')
        result = project_with_observation(self.spec, [], observation)
        self.assertEqual(result['lifecycle'], summarize(self.spec, []))
        self.assertEqual(result['lifecycle']['next'], 'discovered')
        self.assertFalse(result['merge_authorized'])
        changed = deepcopy(observation)
        changed['outcome'] = 'missing_check'
        with TemporaryDirectory() as root:
            key = retain(root, observation)
            self.assertEqual(key, result['public_integrity']['evidence_digest'])
            self.assertEqual((Path(root) / (key + '.json')).read_bytes(), canonical(observation))
            self.assertNotEqual(key, retain(root, changed))

    def test_missing_pilot_and_suite_only_are_not_a_run(self):
        self.runs = [check(name=CONTEXT + '-pilot')]
        self.assertEqual(self.observation()['outcome'], 'missing_check')
        self.suites = [dict(id=91, app={'id': APP}, head_sha=HEAD, status='queued')]
        self.assertEqual(self.observation()['outcome'], 'queued_suite_only')

    def test_queued_check_without_receipt(self):
        self.config['receipt'] = None
        self.runs = [check(status='queued', conclusion=None, completed_at=None)]
        self.assertEqual(self.observation()['outcome'], 'queued_check')

    def test_exact_name_from_wrong_issuer_is_not_incumbent(self):
        self.runs = [check(app={'id': 15368, 'slug': 'hf-public-integrity-footloose9'})]
        self.assertEqual(self.observation()['outcome'], 'issuer_mismatch')

    def test_replay_and_inconsistent_readback(self):
        for row, expected in [
            (check(head_sha=OTHER), 'stale_check_head'),
            (check(id=89), 'unexpected_run_id'),
            (check(external_id=BASE + ':' + HEAD), 'external_id_mismatch'),
            (check(completed_at='2026-01-02T11:00:00Z'), 'stale_or_future_completion'),
            (check(completed_at='2026-01-02T12:00:01Z'), 'stale_or_future_completion'),
            (check(completed_at=None), 'invalid_completion_time'),
        ]:
            with self.subTest(expected=expected):
                self.runs = [row]
                self.assertEqual(self.observation()['outcome'], expected)
        self.runs = [check()]
        self.direct = check(app={'id': 15368})
        self.assertEqual(self.observation()['outcome'], 'inconsistent_readback')

    def test_scope_mismatch_and_drift(self):
        for field, value in [('repository_id', 9), ('pr_base_repo_id', 9),
                             ('base_after', OTHER), ('head_after', OTHER), ('tip', OTHER)]:
            with self.subTest(field=field):
                original = getattr(self, field)
                setattr(self, field, value)
                self.assertEqual(self.observation()['outcome'], 'stale_scope')
                setattr(self, field, original)

    def test_unbound_ambiguous_and_success_do_not_qualify(self):
        self.runs = [check(), check(id=89)]
        self.assertEqual(self.observation()['outcome'], 'ambiguous_runs')
        self.runs = [check(conclusion='success')]
        self.assertEqual(self.observation()['outcome'], 'completed_check_not_action_required')
        self.config['receipt'] = None
        self.assertEqual(self.observation()['outcome'], 'unbound_completed_check')

    def test_receipt_and_projection_reject_other_generation(self):
        observation = self.observation()
        self.spec['generation'] = 2
        with self.assertRaises(ValueError):
            self.observation()
        with self.assertRaises(ValueError):
            project_with_observation(self.spec, [], observation)

    def test_fetch_failure_is_not_missing(self):
        def unavailable(path):
            if '/check-runs?' in path:
                raise TimeoutError('test transport unavailable')
            return self.fetch(path)
        with self.assertRaises(TimeoutError):
            observe(self.config, unavailable, lambda: NOW)

    def test_pagination_and_duplicate_rejection(self):
        first = [dict(id=i) for i in range(1, 101)]

        def fetch(path):
            page = parse_qs(urlsplit(path).query)['page']
            return dict(total_count=101, check_runs=first if page == ['1'] else [dict(id=101)])

        self.assertEqual(len(all_rows(fetch, '/test', 'check_runs')), 101)

        def duplicate(path):
            data = fetch(path)
            if data['check_runs'] != first:
                data['check_runs'] = [first[0]]
            return data

        with self.assertRaises(ValueError):
            all_rows(duplicate, '/test', 'check_runs')


if __name__ == '__main__':
    unittest.main()
