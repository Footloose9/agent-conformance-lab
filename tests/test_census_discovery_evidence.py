import unittest
from tools.census_lifecycle import discovery_events, reconcile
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
