"""Translate observations into advisory work without inventing qualification."""
import json
import sys
from pathlib import Path
from tools.integration_lifecycle import project
from tools.public_integrity_observer import project_with_observation
from tools.lifecycle_reconciler import digest, summarize, validate_spec, validate_event
from tools.reconciliation_store import canonical


def discovery_events(pr):
    spec = pr['integrity_spec']
    validate_spec(spec)
    if pr['head'] != spec['candidate'] or pr['base'] != spec['base'] or pr['number'] != spec['pull_request']:
        raise ValueError('census scope mismatch')
    key = digest(canonical(['lifecycle-work-v1', spec]))
    evidence = {'spec': spec, 'number': pr['number'], 'head': pr['head'], 'base': pr['base']}
    event = {'id': 'discovery:' + key, 'source': 'github-census', 'work_key': key,
             'stage': 'discovered', 'status': 'pass', 'revision': spec['candidate'],
             'reference': 'github-pr:' + str(spec['repository_id']) + ':' + str(pr['number']),
             'evidence_digest': digest(canonical(evidence))}
    validate_event(key, event, spec)
    return [event]


def integrity_action(outcome):
    if outcome in ("observation_unavailable", "stale_scope", "stale_check_head", "inconsistent_readback"):
        return "recover_integrity_observation"
    if outcome in ("queued_suite_only", "queued_check", "pending_check"):
        return "observe_integrity_progress"
    if outcome == "missing_check":
        return "discover_incumbent_publication"
    if outcome == "unbound_completed_check":
        return "recover_publication_receipt"
    if outcome == "action_required":
        return "reconcile_integrity_advisory"
    return "reconcile_integrity_identity"

def reconcile(census):
    work=[]
    for repo in census["repositories"]:
        name=repo["repository"]
        if not repo["complete"]:
            work.append({"repository":name,"action":"recover_evidence","authority":"advisory"})
        for pr in repo["pull_requests"]:
            state=project(pr["head"],[])
            runs=pr["runs"]
            action="discover_required_checks"
            if not runs:
                action="discover_qualification_workflow"
            elif any(r["status"]!="completed" for r in runs):
                action="observe_pending_checks"
            elif any(r["conclusion"]!="success" for r in runs):
                action="reconcile_check_outcomes"
            integrity=pr.get("public_integrity",{"outcome":"observation_unavailable"})
            if "integrity_spec" in pr:
                events = discovery_events(pr)
                if integrity.get("schema")=="public-integrity-observation-v1":
                    state=project_with_observation(pr["integrity_spec"],events,integrity)
                else:
                    state={"lifecycle":summarize(pr["integrity_spec"],events),
                           "public_integrity":{"outcome":integrity["outcome"],
                                               "authority":"observation-only"},
                           "merge_authorized":False}
            work.append({"public_integrity":integrity,"integrity_action":integrity_action(integrity["outcome"]),"repository":name,"pull_request":pr["number"],"head":pr["head"],"base":pr["base"],"draft":pr["draft"],"lifecycle":state,"action":action,"observed_runs":runs,"authority":"advisory"})
    return {"schema":"integration-work-v1","census_complete":census["complete"],"work":work,"merge_authorized":False}

if __name__=="__main__":
    source,target=map(Path,sys.argv[1:])
    target.write_text(json.dumps(reconcile(json.loads(source.read_text())),indent=2,sort_keys=True))
