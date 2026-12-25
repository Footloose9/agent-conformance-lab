"""Read-only GitHub observer for the incumbent Public Integrity App."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from tools.lifecycle_reconciler import digest, summarize, validate_spec
from tools.reconciliation_store import canonical, retain

APP = 5872933
CONTEXT = 'hyperfabric/public-integrity'
API = 'https://api.github.com'
PENDING = {'queued', 'in_progress', 'requested', 'waiting', 'pending'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get(path):
    if not path.startswith('/repos/'):
        raise ValueError('repository API path required')
    request = Request(API + path, method='GET', headers={
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
        'Cache-Control': 'no-cache',
    })
    with build_opener(NoRedirect()).open(request, timeout=30) as response:
        limit = 8 * 1024 * 1024
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError('GitHub response too large')
    return json.loads(body)


def positive_id(value):
    return type(value) is int and value > 0


def scope_digest(spec):
    return digest(canonical(['public-integrity-work-v1', spec, APP, CONTEXT]))


def validate_config(config):
    if set(config) != {'repository', 'spec', 'receipt', 'max_age_seconds'}:
        raise ValueError('invalid observer configuration fields')
    validate_spec(config['spec'])
    name = config['repository']
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', name):
        raise ValueError('canonical owner/repository required')
    if name.split('/')[1] in ('.', '..'):
        raise ValueError('invalid repository name')
    branch = config['spec']['target_ref'][len('refs/heads/'):]
    if any(part in ('', '.', '..') for part in branch.split('/')):
        raise ValueError('invalid target ref path')
    if config['max_age_seconds'] is not None and not positive_id(config['max_age_seconds']):
        raise ValueError('positive freshness window required')
    receipt = config['receipt']
    if receipt is not None:
        if (not isinstance(receipt, dict)
                or set(receipt) != {'scope_digest', 'run_id', 'external_id'}
                or receipt['scope_digest'] != scope_digest(config['spec'])
                or not positive_id(receipt['run_id'])
                or not isinstance(receipt['external_id'], str)
                or not receipt['external_id'].strip()):
            raise ValueError('invalid independently supplied receipt pin')


def checked_id(value):
    if not positive_id(value):
        raise ValueError('invalid GitHub numeric identity')
    return value


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{40}', value):
        raise ValueError('invalid GitHub commit SHA')
    return value


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z', value):
        raise ValueError('expected GitHub UTC timestamp')
    return datetime.fromisoformat(value[:-1] + '+00:00')


def snapshot(fetch, root, spec):
    repo = fetch(root)
    pr = fetch(root + '/pulls/' + str(spec['pull_request']))
    ref = spec['target_ref']
    branch = fetch(root + '/git/ref/' + quote(ref[len('refs/'):], safe='/'))
    if branch['object']['type'] != 'commit':
        raise ValueError('target ref does not resolve to a commit')
    return {
        'repository': repo['full_name'], 'repository_id': checked_id(repo['id']),
        'base_repository_id': checked_id(pr['base']['repo']['id']),
        'pull_request': checked_id(pr['number']),
        'head': sha(pr['head']['sha']), 'base': sha(pr['base']['sha']),
        'pr_target_ref': 'refs/heads/' + pr['base']['ref'],
        'target_ref': branch['ref'], 'target_tip': sha(branch['object']['sha']),
    }


def all_rows(fetch, path, key, params=None):
    rows, seen, total = [], set(), None
    for page in range(1, 101):
        query = dict(params or {}, page=page, per_page=100)
        data = fetch(path + '?' + urlencode(query))
        count, batch = data['total_count'], data[key]
        if (type(count) is not int or not 0 <= count <= 10000
                or (total is not None and count != total)
                or not isinstance(batch, list)
                or len(batch) != min(100, count - len(rows))):
            raise ValueError('incomplete or unstable GitHub pagination')
        total = count
        for row in batch:
            ident = checked_id(row['id'])
            if ident in seen:
                raise ValueError('duplicate GitHub ID across listed records')
            seen.add(ident)
            rows.append(row)
        if len(rows) == total:
            return rows
    raise ValueError('GitHub pagination limit reached')


def app_id(row):
    app = row['app']
    return None if app is None else checked_id(app['id'])


def run_fields(row):
    data = {k: row[k] for k in ('id', 'name', 'head_sha', 'status',
                               'conclusion', 'external_id', 'completed_at')}
    checked_id(data['id'])
    sha(data['head_sha'])
    if not isinstance(data['name'], str) or not isinstance(data['status'], str):
        raise ValueError('invalid check name or status')
    if any(data[k] is not None and not isinstance(data[k], str)
           for k in ('conclusion', 'external_id', 'completed_at')):
        raise ValueError('invalid nullable check fields')
    data['app_id'] = app_id(row)
    return data


def observe(config, fetch=get, clock=lambda: datetime.now(timezone.utc)):
    validate_config(config)
    spec, receipt = config['spec'], config['receipt']
    root = '/repos/' + config['repository']
    expected = {
        'repository': config['repository'], 'repository_id': spec['repository_id'],
        'base_repository_id': spec['repository_id'], 'pull_request': spec['pull_request'],
        'head': spec['candidate'], 'base': spec['base'], 'target_tip': spec['base'],
        'pr_target_ref': spec['target_ref'], 'target_ref': spec['target_ref'],
    }
    before = snapshot(fetch, root, spec)
    after, runs, suites, direct = None, [], [], None
    outcome = 'stale_scope'
    if before == expected:
        commit = root + '/commits/' + spec['candidate']
        listed = all_rows(fetch, commit + '/check-runs', 'check_runs',
                          {'check_name': CONTEXT, 'filter': 'all'})
        runs = sorted((run_fields(row) for row in listed if row['name'] == CONTEXT),
                      key=lambda row: row['id'])
        incumbent = [row for row in runs if row['app_id'] == APP]
        if not incumbent:
            listed_suites = all_rows(fetch, commit + '/check-suites', 'check_suites',
                                     {'app_id': APP})
            suites = sorted(({k: row[k] for k in ('id', 'head_sha', 'status')}
                             for row in listed_suites
                             if app_id(row) == APP and sha(row['head_sha']) == spec['candidate']),
                            key=lambda row: row['id'])
        if (len(incumbent) == 1 and receipt is not None
                and incumbent[0]['id'] == receipt['run_id']):
            direct = run_fields(fetch(root + '/check-runs/' + str(receipt['run_id'])))
        after = snapshot(fetch, root, spec)
        if after != expected:
            outcome = 'stale_scope'
        elif len(incumbent) > 1:
            outcome = 'ambiguous_runs'
        elif not incumbent:
            if runs:
                outcome = 'issuer_mismatch'
            elif any(row['status'] in PENDING for row in suites):
                outcome = 'queued_suite_only'
            else:
                outcome = 'missing_check'
        else:
            row = incumbent[0]
            if row['head_sha'] != spec['candidate']:
                outcome = 'stale_check_head'
            elif receipt is not None and row['id'] != receipt['run_id']:
                outcome = 'unexpected_run_id'
            elif receipt is not None and direct != row:
                outcome = 'inconsistent_readback'
            elif receipt is not None and row['external_id'] != receipt['external_id']:
                outcome = 'external_id_mismatch'
            elif row['status'] in PENDING and row['conclusion'] is None:
                outcome = 'queued_check' if row['status'] == 'queued' else 'pending_check'
            elif row['status'] != 'completed' or not row['conclusion']:
                outcome = 'unrecognized_check_state'
            elif receipt is None:
                outcome = 'unbound_completed_check'
            else:
                outcome = 'completed_check_not_action_required'
                if row['conclusion'] == 'action_required':
                    outcome = 'action_required'
    now = clock()
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('timezone-aware observation clock required')
    now = now.astimezone(timezone.utc)
    if outcome in {'action_required', 'completed_check_not_action_required'}:
        try:
            age = (now - timestamp(direct['completed_at'])).total_seconds()
        except ValueError:
            outcome = 'invalid_completion_time'
        else:
            if age < 0 or (config['max_age_seconds'] is not None and age > config['max_age_seconds']):
                outcome = 'stale_or_future_completion'
    return {
        'schema': 'public-integrity-observation-v1',
        'scope_digest': scope_digest(spec), 'expected': expected, 'receipt': receipt,
        'app_id': APP, 'context': CONTEXT, 'before': before, 'after': after,
        'runs': runs, 'suites_if_no_incumbent_run': suites, 'direct': direct,
        'observed_at': now.isoformat().replace('+00:00', 'Z'),
        'max_age_seconds': config['max_age_seconds'], 'outcome': outcome,
        'authority': 'observation-only', 'merge_authorized': False,
    }


def project_with_observation(spec, validated_events, observation, payment=None):
    """Use the existing verified event/payment path; never synthesize a stage event."""
    validate_spec(spec)
    if (observation['schema'] != 'public-integrity-observation-v1'
            or observation['scope_digest'] != scope_digest(spec)):
        raise ValueError('observation is not bound to this work specification')
    projection = summarize(spec, list(validated_events), payment)
    return {
        'lifecycle': projection,
        'public_integrity': {
            'outcome': observation['outcome'],
            'evidence_digest': digest(canonical(observation)),
            'authority': 'observation-only',
        },
        'merge_authorized': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('evidence_root', type=Path, help='existing reconciliation evidence root')
    args = parser.parse_args()
    try:
        if not args.evidence_root.is_dir():
            raise ValueError('existing evidence directory required')
        config = json.loads(args.config.read_text(encoding='utf-8'))
        observation = observe(config)
        result = project_with_observation(config['spec'], [], observation)
        if retain(args.evidence_root, observation) != result['public_integrity']['evidence_digest']:
            raise ValueError('retained evidence digest mismatch')
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(2, 'Observation unavailable: ' + type(exc).__name__ + '\n')
    print(json.dumps({'observation': observation, 'projection': result}, sort_keys=True))


if __name__ == '__main__':
    main()
