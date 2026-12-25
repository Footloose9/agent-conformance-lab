import os
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor

from tools.lifecycle_reconciler import (ORDER, digest, payment_key,
                                        summarize, validate_event)
from tools.reconciliation_store import canonical

HEAD, BASE, MERGED = '1' * 40, '2' * 40, '3' * 40
REQUEST = {'operation': 'fixture', 'revision': HEAD}


def spec(paid=False, generation=1):
    return {'repository_id': 12, 'pull_request': 34, 'candidate': HEAD, 'base': BASE,
            'target_ref': 'refs/heads/main', 'policy_digest': '4' * 64,
            'generation': generation, 'paid': None if not paid else
            {'billing_scope': 'fixture-account', 'request_digest': digest(canonical(REQUEST))}}


WORK_KEY = digest(canonical(['lifecycle-work-v1', spec()]))


def event(key, stage, **changes):
    item = {'id': stage, 'source': 'fixture-verifier', 'work_key': key,
            'stage': stage, 'status': 'pass', 'evidence_digest': '5' * 64,
            'reference': 'fixture:' + stage,
            'revision': MERGED if ORDER.index(stage) > ORDER.index('integrated') else HEAD}
    if stage == 'integrated':
        item['integrated_revision'] = MERGED
    return dict(item, **changes)


def allow(*args):
    return True  # Fixtures only. Never wire this to production.


class ProjectionTests(unittest.TestCase):
    def test_out_of_order_and_revision_rebinding(self):
        events = [event(WORK_KEY, stage) for stage in reversed(ORDER)]
        events[0]['revision'] = HEAD
        state = summarize(spec(), events)
        self.assertEqual(state['next'], 'reconciled')
        self.assertTrue(state['next_is_proposal'])
        self.assertEqual(state['revision'], MERGED)
        events[0]['revision'] = MERGED
        self.assertTrue(summarize(spec(), events)['complete'])
        self.assertFalse(summarize(spec(), events)['merge_authorized'])

    def test_missing_validation_and_late_failure(self):
        events = [event(WORK_KEY, stage) for stage in ORDER if stage != 'validated']
        self.assertEqual(summarize(spec(), events)['next'], 'validated')
        events.append(event(WORK_KEY, 'tested', id='late-failure', status='fail'))
        state = summarize(spec(), events)
        self.assertEqual((state['next'], state['reason']), ('tested', 'failed_evidence'))
        self.assertIn(event(WORK_KEY, 'integrated'), state['observations'])

    def test_conflicting_integration_and_wrong_work(self):
        events = [event(WORK_KEY, stage) for stage in ORDER]
        events.append(event(WORK_KEY, 'integrated', id='other', integrated_revision='6' * 40))
        self.assertEqual(summarize(spec(), events)['reason'], 'conflicting_integrated_revisions')
        with self.assertRaises(ValueError):
            validate_event('other', events[0], spec())
        with self.assertRaises(ValueError):
            validate_event(WORK_KEY, event(WORK_KEY, 'qualified', revision=BASE), spec())


