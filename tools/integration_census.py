"""Read-only public portfolio census; observed checks are not merge authority."""
import json
import os
import urllib.request
from tools.public_integrity_observer import NoRedirect
from pathlib import Path
import sys
from tools.public_integrity_observer import observe
from tools.lifecycle_reconciler import digest
from tools.reconciliation_store import canonical

REPOS=("agent-conformance-lab","acpx","clawmas-repository-archaeologist","scientia-universalis","hyperfabric-evolution","pro-se-legal-assistant")
BASE="https://api.github.com/repos/Footloose9/"

def get(path):
    headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
    with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(BASE+path,headers=headers),timeout=60) as response:
        return json.load(response)

def pages(path,key=None,fetch=get):
    page=1
    while True:
        data=fetch(path+("&" if "?" in path else "?")+"per_page=100&page="+str(page))
        rows=data[key] if key else data
        if not isinstance(rows,list):
            raise ValueError("unexpected API response")
        yield from rows
        if len(rows)<100:
            break
        page+=1

def census(fetch=get, integrity_fetch=None):
    result=[]
    for repo in REPOS:
        entry={"repository":repo,"complete":False,"pull_requests":[]}
        try:
            metadata=fetch(repo)
            for pr in pages(repo+"/pulls?state=open",fetch=fetch):
                sha=pr["head"]["sha"]
                runs=list(pages(repo+"/actions/runs?head_sha="+sha,"workflow_runs",fetch))
                spec={"repository_id":metadata["id"],"pull_request":pr["number"],"candidate":sha,"base":pr["base"]["sha"],"target_ref":"refs/heads/"+pr["base"]["ref"],"policy_digest":digest(canonical(["integrity-observation-only-v1",5872933])),"generation":1,"paid":None}
                config={"repository":"Footloose9/"+repo,"spec":spec,"receipt":None,"max_age_seconds":None}
                try:
                    observation=observe(config,fetch=integrity_fetch or (lambda path: fetch(path.removeprefix("/repos/Footloose9/"))))
                except Exception as exc:
                    observation={"outcome":"observation_unavailable","error_type":type(exc).__name__}
                entry["pull_requests"].append({"number":pr["number"],"head":sha,"base":pr["base"]["sha"],"draft":pr["draft"],"runs":[{"id":r["id"],"name":r["name"],"status":r["status"],"conclusion":r["conclusion"],"head_sha":r["head_sha"],"workflow_id":r.get("workflow_id"),"run_attempt":r.get("run_attempt"),"repository_id":(r.get("repository") or {}).get("id"),"event":r.get("event"),"updated_at":r.get("updated_at")} for r in runs if r["head_sha"]==sha],"qualification":"unestablished","integrity_spec":spec,"public_integrity":observation})
            entry["complete"]=True
            entry["integrity_complete"]=all(p["public_integrity"]["outcome"]!="observation_unavailable" for p in entry["pull_requests"])
        except Exception as exc:
            entry["error_type"]=type(exc).__name__
        result.append(entry)
    return {"schema":"integration-census-v1","repositories":result,"complete":all(r["complete"] for r in result),"integrity_complete":all(r.get("integrity_complete",False) for r in result),"authority":"observation-only"}

if __name__=="__main__":
    result=census()
    Path(sys.argv[1]).write_text(json.dumps(result,indent=2))
    raise SystemExit(int(not result["complete"]))
