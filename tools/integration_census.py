"""Read-only public portfolio census; observed checks are not merge authority."""
import json
import os
import urllib.request
import urllib.error
from tools.public_integrity_observer import NoRedirect
from pathlib import Path
import sys
from tools.public_integrity_observer import observe
from tools.lifecycle_reconciler import digest
from tools.reconciliation_store import canonical

from tools.public_federation_scope import load_names, verify_public

REPOS = tuple(name.split("/", 1)[1] for name in load_names())
BASE="https://api.github.com/repos/Footloose9/"

def get(path):
    headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(urllib.request.Request(BASE+path,headers=headers),timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if "Authorization" not in headers or exc.code not in (401, 403, 404):
            raise
        # Public portfolio reads need not depend on repository-scoped token access.
        headers.pop("Authorization")
        with opener.open(urllib.request.Request(BASE+path,headers=headers),timeout=60) as response:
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

def workflow_receipt(repo, run, fetch):
    receipt = {k: run.get(k) for k in ("id", "name", "status", "conclusion",
               "head_sha", "workflow_id", "run_attempt", "event", "updated_at")}
    receipt["repository_id"] = (run.get("repository") or {}).get("id")
    receipt["jobs"] = []
    receipt["jobs_complete"] = False
    if run.get("status") != "completed":
        return receipt
    try:
        ident, attempt = run["id"], run["run_attempt"]
        if type(ident) is not int or ident < 1 or type(attempt) is not int or attempt < 1:
            raise ValueError("invalid workflow attempt")
        path = repo + "/actions/runs/" + str(ident) + "/attempts/" + str(attempt) + "/jobs"
        jobs = list(pages(path, "jobs", fetch))
        if any(j.get("run_id") != ident or j.get("run_attempt") != attempt
               or j.get("head_sha") != run["head_sha"] for j in jobs):
            raise ValueError("job scope mismatch")
        if len({j["id"] for j in jobs}) != len(jobs):
            raise ValueError("duplicate job identity")
        receipt["jobs"] = [{k: j.get(k) for k in ("id", "name", "run_id",
                            "run_attempt", "head_sha", "status", "conclusion", "steps")}
                           for j in jobs]
        receipt["jobs_complete"] = True
    except Exception as exc:
        receipt["jobs_error"] = type(exc).__name__
    return receipt


def error_detail(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}: {exc.reason}"
    detail = str(exc).strip()
    return detail[:512] if detail else type(exc).__name__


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
                entry["pull_requests"].append({"number":pr["number"],"head":sha,"base":pr["base"]["sha"],"draft":pr["draft"],"runs":[workflow_receipt(repo,r,fetch) for r in runs if r["head_sha"]==sha],"qualification":"unestablished","integrity_spec":spec,"public_integrity":observation})
            entry["complete"]=True
            entry["integrity_complete"]=all(p["public_integrity"]["outcome"]!="observation_unavailable" for p in entry["pull_requests"])
        except Exception as exc:
            entry["error_type"]=type(exc).__name__
            entry["error_detail"] = error_detail(exc)
            if isinstance(exc, urllib.error.HTTPError):
                entry["http_status"] = exc.code
        result.append(entry)
    return {"schema":"integration-census-v1","repositories":result,"complete":all(r["complete"] for r in result),"integrity_complete":all(r.get("integrity_complete",False) for r in result),"authority":"observation-only"}

if __name__=="__main__":
    verify_public(load_names())
    result = census()
    rate_limited = [
        entry for entry in result["repositories"]
        if not entry.get("complete")
        and (
            entry.get("http_status") == 429
            or "rate limit" in str(entry.get("error_detail", "")).lower()
            or "too many requests" in str(entry.get("error_detail", "")).lower()
        )
    ]
    if not result["complete"] and rate_limited and len(rate_limited) == sum(
        not entry.get("complete") for entry in result["repositories"]
    ):
        result["observation_status"] = "degraded_rate_limited"
        print(
            "::warning::integration census completed with deferred REST observations "
            "because the GitHub API rate limit was exhausted",
            file=sys.stderr,
        )
        exit_code = 0
    else:
        exit_code = int(not result["complete"])
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2))
    raise SystemExit(exit_code)
