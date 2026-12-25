import unittest
from tools.census_lifecycle import discovery_events, reconcile, native_events, PROFILE_POLICY
from tools.lifecycle_reconciler import summarize

class DiscoveryEvidenceTests(unittest.TestCase):
    def fixture(self):
        spec = dict(repository_id=1, pull_request=2, candidate='a'*40,
                    base='b'*40, target_ref='refs/heads/main',
                    policy_digest='c'*64, generation=1, paid=None)
        return dict(number=2, head=spec['candidate'], base=spec['base'],
                    integrity_spec=spec)

    def test_discovery_does_not_imply_execution(self):
        pr = self.fixture()
        events = discovery_events(pr)
        result = summarize(pr['integrity_spec'], events)
        self.assertEqual(result['completed'], ['discovered'])
        self.assertEqual(result['next'], 'executed')
        self.assertFalse(result['merge_authorized'])

    def test_scope_mismatch_refused(self):
        for field, value in [('head','d'*40), ('base','e'*40), ('number',3)]:
            pr = self.fixture()
            pr[field] = value
            with self.assertRaises(ValueError):
                discovery_events(pr)

    def test_stable_identity(self):
        pr = self.fixture()
        self.assertEqual(discovery_events(pr), discovery_events(pr))

    def test_projection_rejects_foreign_or_malformed_events(self):
        pr = self.fixture()
        event = discovery_events(pr)[0]
        for changes in ({'work_key': 'f'*64}, {'revision': 'd'*40},
                        {'evidence_digest': 'invalid'}, {'status': 'unknown'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                summarize(pr['integrity_spec'], [dict(event, **changes)])

    def test_projection_replay_and_conflict(self):
        pr = self.fixture()
        event = discovery_events(pr)[0]
        self.assertEqual(summarize(pr['integrity_spec'], [event, dict(event)]),
                         summarize(pr['integrity_spec'], [event]))
        with self.assertRaises(ValueError):
            summarize(pr['integrity_spec'], [event, dict(event, status='fail')])

    def test_discovery_survives_unavailable_integrity(self):
        pr = dict(self.fixture(), runs=[], draft=True,
                  public_integrity={'outcome': 'observation_unavailable'})
        census = {'complete': True, 'repositories': [
            {'repository': 'fixture', 'complete': True, 'pull_requests': [pr]}]}
        item = reconcile(census)['work'][0]
        self.assertEqual(item['lifecycle']['lifecycle']['completed'], ['discovered'])
        self.assertEqual(item['integrity_action'], 'recover_integrity_observation')
        self.assertFalse(item['lifecycle']['merge_authorized'])

    def native_fixture(self):
        pr = self.fixture()
        repo, workflow, job_name, step_name = PROFILE_POLICY
        pr['integrity_spec']['repository_id'] = repo
        job = dict(id=3, name=job_name, run_id=4, run_attempt=1,
                   head_sha=pr['head'], status='completed', conclusion='success',
                   steps=[dict(name=step_name, status='completed', conclusion='success')])
        pr['runs'] = [dict(id=4, workflow_id=workflow, repository_id=repo,
                           head_sha=pr['head'], run_attempt=1, status='completed',
                           conclusion='success', jobs_complete=True, jobs=[job])]
        return pr

    def test_native_receipts_advance_only_to_qualification(self):
        pr = self.native_fixture()
        result = summarize(pr['integrity_spec'], discovery_events(pr) + native_events(pr))
        self.assertEqual(result['completed'], ['discovered', 'executed', 'tested'])
        self.assertEqual(result['next'], 'qualified')
        self.assertFalse(result['merge_authorized'])

    def test_native_receipts_reject_scope_and_missing_steps(self):
        for field, value in [('repository_id', 1), ('head_sha', 'd'*40),
                             ('jobs_complete', False), ('run_attempt', 2)]:
            pr = self.native_fixture()
            pr['runs'][0][field] = value
            with self.subTest(field=field):
                self.assertEqual(native_events(pr), [])
        pr = self.native_fixture()
        pr['runs'][0]['jobs'][0]['steps'][0]['conclusion'] = 'skipped'
        self.assertEqual(native_events(pr), [])
        pr = self.native_fixture()
        pr['runs'].append(dict(pr['runs'][0], id=5))
        self.assertEqual(native_events(pr), [])

    def test_native_failed_test_is_not_qualification(self):
        pr = self.native_fixture()
        run = pr['runs'][0]
        run['conclusion'] = run['jobs'][0]['conclusion'] = 'failure'
        run['jobs'][0]['steps'][0]['conclusion'] = 'failure'
        result = summarize(pr['integrity_spec'], discovery_events(pr) + native_events(pr))
        self.assertEqual(result['completed'], ['discovered', 'executed'])
        self.assertEqual((result['next'], result['reason']), ('tested', 'failed_evidence'))


class ChunkedEvidenceTests(__import__("unittest").TestCase):
    def test_roundtrip_transfer_and_corruption(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from tools import reconciliation_store as store
        import hashlib
        value = {"payload": "abcdefgh" * 100}
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            with patch.object(store, "CHUNK_BYTES", 64):
                key = store.retain(a, value)
                self.assertEqual(key, hashlib.sha256(store.canonical(value)).hexdigest())
                self.assertEqual(store.load_retained(a, key), value)
                self.assertEqual(store.retain(b, store.load_retained(a, key)), key)
                self.assertEqual(store.load_retained(b, key), value)
                self.assertEqual(store.retain(b, value), key)
                chunk = next((Path(b) / "chunks").iterdir())
                chunk.write_bytes(b"corrupt")
                with self.assertRaises(ValueError):
                    store.load_retained(b, key)
