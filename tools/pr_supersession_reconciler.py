"""Deterministically classify and optionally reconcile superseded managed PRs."""
from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPOS = (
    "agent-conformance-lab",
    "acpx",
    "clawmas-repository-archaeologist",
    "scientia-universalis",
    "hyperfabric-evolution",
    "pro-se-legal-assistant",
    "hermes-agent",
    "hermes-agent-self-evolution",
    "hermes-paperclip-adapter",
    "openclaw",
)
API = "https://api.github.com"


def request(method: str, path: str, payload=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "public-integrity-pr-reconciler",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    req = urllib.request.Request(API + path, headers=headers, data=data, method=method)
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def paged(path: str):
    page = 1
    while True:
        value = request("GET", path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        if not isinstance(value, list):
            raise ValueError("unexpected paginated response")
        yield from value
        if len(value) < 100:
            return
        page += 1


def content_sha(repo: str, path: str, ref: str):
    encoded = urllib.parse.quote(path, safe="/")
    try:
        value = request("GET", f"/repos/{repo}/contents/{encoded}?ref={ref}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if not isinstance(value, dict) or value.get("type") != "file":
        return None
    return value.get("sha")


def classify_files(repo: str, base_ref: str, files: list[dict], fetch_sha):
    if not files:
        return {"disposition": "inconclusive", "reason": "no_changed_files"}
    evidence = []
    for item in files:
        status = item.get("status")
        path = item.get("filename")
        if not isinstance(path, str) or status == "renamed":
            return {"disposition": "inconclusive", "reason": f"unsupported_file_change:{status}"}
        current = fetch_sha(path, base_ref)
        if status == "removed":
            matches = current is None
        elif status in ("added", "modified"):
            matches = current is not None and current == item.get("sha")
        else:
            return {"disposition": "inconclusive", "reason": f"unsupported_file_change:{status}"}
        evidence.append({"path": path, "status": status, "head_sha": item.get("sha"), "base_sha": current, "matches": matches})
        if not matches:
            return {"disposition": "active_unique", "reason": "changed_file_differs_from_current_base", "evidence": evidence}
    return {"disposition": "already_integrated", "reason": "all_changed_file_blobs_match_current_base", "evidence": evidence}


def reconcile(apply: bool = False):
    observations = []
    for short in REPOS:
        repo = f"Footloose9/{short}"
        for pr in paged(f"/repos/{repo}/pulls?state=open"):
            record = {
                "repository": repo,
                "pull_request": pr["number"],
                "head": pr["head"]["sha"],
                "base": pr["base"]["ref"],
                "draft": pr["draft"],
                "url": pr["html_url"],
                "action": "retain",
            }
            if pr["base"]["ref"] != "main" or pr["head"]["repo"]["full_name"] != repo:
                record.update(disposition="inconclusive", reason="non_main_or_external_head")
                observations.append(record)
                continue
            files = list(paged(f"/repos/{repo}/pulls/{pr['number']}/files"))
            result = classify_files(repo, "main", files, lambda path, ref: content_sha(repo, path, ref))
            record.update(result)
            if result["disposition"] == "already_integrated":
                record["action"] = "close_as_already_integrated"
                if apply:
                    comment = (
                        "Public Integrity deterministic reconciliation: every changed file in this PR "
                        "matches the current main blob at the same path. The proposed tree is already "
                        "integrated, so this PR is being closed as superseded (not_planned).\n\n"
                        f"Evidence: {json.dumps(result['evidence'], sort_keys=True)}"
                    )
                    request("POST", f"/repos/{repo}/issues/{pr['number']}/comments", {"body": comment})
                    request(
                        "PATCH",
                        f"/repos/{repo}/issues/{pr['number']}",
                        {"state": "closed", "state_reason": "not_planned"},
                    )
                    record["applied"] = True
            observations.append(record)
    return {
        "schema": "public-integrity-pr-reconciliation.v1",
        "mode": "apply" if apply else "observe",
        "observations": observations,
        "closed": [x["url"] for x in observations if x.get("applied")],
        "authority": "managed-fork-reconciliation",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    result = reconcile(args.apply)
    Path(args.output).write_text(json.dumps(result, indent=2, sort_keys=True))
    print(json.dumps({"mode": result["mode"], "closed": result["closed"], "observations": len(result["observations"])}, sort_keys=True))


if __name__ == "__main__":
    main()
