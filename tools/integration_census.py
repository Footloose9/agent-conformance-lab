"""Read-only public portfolio census; observed checks are not merge authority."""
import json
import os
import urllib.request
from pathlib import Path
import sys

REPOS=("agent-conformance-lab","acpx","clawmas-repository-archaeologist","scientia-universalis","hyperfabric-evolution","pro-se-legal-assistant")
BASE="https://api.github.com/repos/Footloose9/"

def get(path):
    headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(BASE+path,headers=headers),timeout=60) as response:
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

def census(fetch=get):
    result=[]
    for repo in REPOS:
        entry={"repository":repo,"complete":False,"pull_requests":[]}
        try:
            for pr in pages(repo+"/pulls?state=open",fetch=fetch):
                sha=pr["head"]["sha"]
                runs=list(pages(repo+"/actions/runs?head_sha="+sha,"workflow_runs",fetch))
                entry["pull_requests"].append({"number":pr["number"],"head":sha,"base":pr["base"]["sha"],"draft":pr["draft"],"runs":[{"id":r["id"],"name":r["name"],"status":r["status"],"conclusion":r["conclusion"]} for r in runs if r["head_sha"]==sha],"qualification":"unestablished"})
            entry["complete"]=True
        except Exception as exc:
            entry["error_type"]=type(exc).__name__
        result.append(entry)
    return {"schema":"integration-census-v1","repositories":result,"complete":all(r["complete"] for r in result),"authority":"observation-only"}

if __name__=="__main__":
    result=census()
    Path(sys.argv[1]).write_text(json.dumps(result,indent=2))
    raise SystemExit(int(not result["complete"]))
