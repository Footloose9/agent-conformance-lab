"""Translate observations into advisory work without inventing qualification."""
import json
import sys
from pathlib import Path
from tools.integration_lifecycle import project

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
            work.append({"repository":name,"pull_request":pr["number"],"head":pr["head"],"base":pr["base"],"draft":pr["draft"],"lifecycle":state,"action":action,"observed_runs":runs,"authority":"advisory"})
    return {"schema":"integration-work-v1","census_complete":census["complete"],"work":work,"merge_authorized":False}

if __name__=="__main__":
    source,target=map(Path,sys.argv[1:])
    target.write_text(json.dumps(reconcile(json.loads(source.read_text())),indent=2,sort_keys=True))
