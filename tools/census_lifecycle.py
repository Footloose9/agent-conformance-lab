"""Translate observations into advisory work without inventing qualification."""
import json
import sys
from pathlib import Path
from tools.integration_lifecycle import project
from tools.public_integrity_observer import project_with_observation
from tools.lifecycle_reconciler import digest, summarize, validate_spec, validate_event
from tools.reconciliation_store import canonical, historical_census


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


# Narrow incumbent qualification contract; other repositories remain unqualified
# until their native workflow and required step identities are established.
PROFILE_POLICY = (1463327141, 461626731, "repository-profile",
                  "Run complete Python conformance suite (synthetic and loopback)")


def current_attempt(runs):
    """Select only a successor within the same native run identity."""
    if not runs or any(type(r.get("id")) is not int or r["id"] < 1
                       or type(r.get("run_attempt")) is not int or r["run_attempt"] < 1
                       for r in runs):
        return None
    if len({r["id"] for r in runs}) != 1:
        return None
    attempts = {}
    for run in runs:
        prior = attempts.setdefault(run["run_attempt"], run)
        if prior != run:
            return None
    return attempts[max(attempts)]


def native_events(pr):
    spec = pr["integrity_spec"]
    repo_id, workflow_id, job_name, step_name = PROFILE_POLICY
    if spec["repository_id"] != repo_id or spec["paid"] is not None:
        return []
    runs = [r for r in pr["runs"] if r.get("workflow_id") == workflow_id
            and r.get("repository_id") == repo_id
            and r.get("head_sha") == spec["candidate"]]
    run = current_attempt(runs)
    if run is None:
        return []
    if (run.get("status") != "completed" or not run.get("jobs_complete")
            or type(run.get("id")) is not int or run["id"] < 1
            or type(run.get("run_attempt")) is not int or run["run_attempt"] < 1):
        return []
    jobs = [j for j in run["jobs"] if j.get("name") == job_name]
    if len(jobs) != 1:
        return []
    job = jobs[0]
    if (job.get("run_id") != run["id"] or job.get("run_attempt") != run["run_attempt"]
            or job.get("head_sha") != spec["candidate"]
            or job.get("status") != "completed"
            or type(job.get("id")) is not int or job["id"] < 1):
        return []
    steps = [s for s in (job.get("steps") or []) if s.get("name") == step_name]
    if len(steps) != 1 or steps[0].get("status") != "completed":
        return []
    conclusion = steps[0].get("conclusion")
    if conclusion not in ("success", "failure"):
        return []
    if conclusion == "success" and (job.get("conclusion") != "success"
                                      or run.get("conclusion") != "success"):
        return []
    key = digest(canonical(["lifecycle-work-v1", spec]))
    reference = "github-run:%d:%d:%d:%d" % (repo_id, run["id"], run["run_attempt"], job["id"])
    events = []
    for stage, status in (("executed", "pass"),
                          ("tested", "pass" if conclusion == "success" else "fail")):
        event = dict(id=reference + ":" + stage, source="github-census",
                     work_key=key, stage=stage, status=status,
                     revision=spec["candidate"], reference=reference,
                     evidence_digest=digest(canonical(run)))
        validate_event(key, event, spec)
        events.append(event)
    return events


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

def historical_observations(census, history):
    """Retain exact-scope prior observations without treating them as current."""
    index = {}
    for snapshot in history:
        for repo in snapshot["repositories"]:
            for pr in repo["pull_requests"]:
                if "integrity_spec" in pr:
                    discovery_events(pr)
                    key = digest(canonical(pr["integrity_spec"]))
                    record = {"repository": repo["repository"], "observation": pr}
                    index.setdefault(key, {})[digest(canonical(record))] = record
    return index


def reconcile(census, history=()):
    work=[]
    historical = historical_observations(census, history)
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
                prior = list(historical.get(digest(canonical(pr["integrity_spec"])), {}).values())
                # Current observations establish the active run; history cannot
                # introduce an unrelated run or override a current attempt.
                active = {(r.get("id"), r.get("run_attempt")) for r in runs}
                current_ids = {r.get("id") for r in runs}
                earlier = [r for record in prior for r in record["observation"]["runs"]
                           if r.get("id") in current_ids
                           and type(r.get("run_attempt")) is int
                           and any(q.get("id") == r.get("id")
                                   and type(q.get("run_attempt")) is int
                                   and q["run_attempt"] > r["run_attempt"] for q in runs)
                           and (r.get("id"), r.get("run_attempt")) not in active]
                events = discovery_events(pr) + native_events(dict(pr, runs=runs + earlier))
                if integrity.get("schema")=="public-integrity-observation-v1":
                    state=project_with_observation(pr["integrity_spec"],events,integrity)
                else:
                    state={"lifecycle":summarize(pr["integrity_spec"],events),
                           "public_integrity":{"outcome":integrity["outcome"],
                                               "authority":"observation-only"},
                           "merge_authorized":False}
            work.append({"public_integrity":integrity,"integrity_action":integrity_action(integrity["outcome"]),"repository":name,"pull_request":pr["number"],"head":pr["head"],"base":pr["base"],"draft":pr["draft"],"lifecycle":state,"action":action,"observed_runs":runs,"historical_observations":list(historical.get(digest(canonical(pr["integrity_spec"])), {}).values()) if "integrity_spec" in pr else [],"authority":"advisory"})
    return {"schema":"integration-work-v1","census_complete":census["complete"],"work":work,"merge_authorized":False}

if __name__=="__main__":
    source,target=map(Path,sys.argv[1:3])
    history = [historical_census(sys.argv[3], key) for key in sys.argv[4:]] if len(sys.argv)>3 else []
    target.write_text(json.dumps(reconcile(json.loads(source.read_text()), history),indent=2,sort_keys=True))
