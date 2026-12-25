"""Pure lifecycle projection; no execution or distributed authority."""
import hashlib
import json
import re

from tools.integration_lifecycle import STAGES, project
from tools.reconciliation_store import canonical

ORDER = ('discovered', 'executed', 'tested', 'qualified', 'validated',
         'integrated', 'activated', 'actualized', 'reconciled')

DDL = (
    '''CREATE TABLE IF NOT EXISTS lifecycle_work (
           work_key text PRIMARY KEY, spec text NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS lifecycle_payment (
           paid_key text PRIMARY KEY,
           origin text NOT NULL REFERENCES lifecycle_work(work_key),
           receipt text, conflict boolean NOT NULL DEFAULT false)''',
    '''CREATE TABLE IF NOT EXISTS lifecycle_event (
           work_key text NOT NULL REFERENCES lifecycle_work(work_key),
           event_id text NOT NULL, body text NOT NULL,
           PRIMARY KEY (work_key, event_id))''',
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hex_value(value, size):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


def text(value):
    return isinstance(value, str) and bool(value.strip()) and '\x00' not in value


def validate_spec(spec):
    if set(spec) != {'repository_id', 'pull_request', 'candidate', 'base',
                     'target_ref', 'policy_digest', 'generation', 'paid'}:
        raise ValueError('invalid work fields')
    for field in ('repository_id', 'pull_request', 'generation'):
        if type(spec[field]) is not int or spec[field] < 1:
            raise ValueError('invalid ' + field)
    if not all(hex_value(spec[k], 40) for k in ('candidate', 'base')):
        raise ValueError('exact candidate and base commits required')
    if not text(spec['target_ref']) or not spec['target_ref'].startswith('refs/heads/'):
        raise ValueError('fully qualified target branch required')
    if not hex_value(spec['policy_digest'], 64):
        raise ValueError('exact policy digest required')
    paid = spec['paid']
    if paid is not None and (not isinstance(paid, dict)
            or set(paid) != {'billing_scope', 'request_digest'}
            or not text(paid['billing_scope'])
            or not hex_value(paid['request_digest'], 64)):
        raise ValueError('invalid paid request specification')


def payment_key(spec):
    return None if spec['paid'] is None else digest(canonical(['lifecycle-paid-v1', spec['paid']]))


def validate_event(key, event, spec):
    required = {'id', 'source', 'work_key', 'stage', 'status', 'revision',
                'reference', 'evidence_digest'}
    if not required <= event.keys() or event['work_key'] != key:
        raise ValueError('event is not bound to this work')
    if not all(text(event[k]) for k in ('id', 'source', 'reference')):
        raise ValueError('invalid event identity or reference')
    stage, status = event['stage'], event['status']
    if stage not in ORDER or status not in ('pass', 'fail'):
        raise ValueError('invalid stage or status')
    if not hex_value(event['revision'], 40) or not hex_value(event['evidence_digest'], 64):
        raise ValueError('exact revision and evidence digest required')
    if ORDER.index(stage) <= ORDER.index('integrated') and event['revision'] != spec['candidate']:
        raise ValueError('candidate revision mismatch')
    extras = set()
    if stage == 'integrated' and status == 'pass':
        extras.add('integrated_revision')
        if not hex_value(event.get('integrated_revision'), 40):
            raise ValueError('exact integrated revision required')
    if stage == 'executed' and status == 'pass' and spec['paid'] is not None:
        extras.update(('paid_key', 'receipt'))
        if event.get('paid_key') != payment_key(spec) or not text(event.get('receipt')):
            raise ValueError('bound provider receipt required')
    if set(event) != required | extras:
        raise ValueError('unexpected event fields')


def summarize(spec, events, payment=None):
    validate_spec(spec)
    key = digest(canonical(['lifecycle-work-v1', spec]))
    events = list(events)
    identities = {}
    for event in events:
        validate_event(key, event, spec)
        previous = identities.setdefault(event['id'], event)
        if previous != event:
            raise ValueError('conflicting event identity')
    events = list(identities.values())
    candidate = spec['candidate']
    legacy, completed = [], []
    projection = project(candidate, legacy)

    def result(stage, reason):
        return {'candidate': candidate, 'revision': projection['revision'],
                'completed': completed, 'next': stage, 'reason': reason,
                'complete': stage is None, 'payment': payment,
                'next_is_proposal': stage is not None, 'merge_authorized': False,
                'observations': events}

    for stage in ORDER:
        matches = [e for e in events if e['stage'] == stage
                   and e['revision'] == projection['revision']]
        if any(e['status'] == 'fail' for e in matches):
            return result(stage, 'failed_evidence')
        if stage == 'executed' and spec['paid'] is not None and payment is not None:
            if payment['conflict']:
                return result(stage, 'conflicting_provider_receipts')
            if not matches:
                return result(stage, 'awaiting_verified_receipt')
            if any(e['receipt'] != payment['receipt'] for e in matches):
                return result(stage, 'receipt_mismatch')
        if not matches:
            return result(stage, 'missing_evidence')
        if stage == 'executed' and spec['paid'] is not None and payment is None:
            return result(stage, 'missing_reservation')
        if stage == 'integrated' and len({e['integrated_revision'] for e in matches}) != 1:
            return result(stage, 'conflicting_integrated_revisions')
        if stage in STAGES:
            legacy.extend(matches)
            projection = project(candidate, legacy)
        completed.append(stage)
    return result(None, None)

