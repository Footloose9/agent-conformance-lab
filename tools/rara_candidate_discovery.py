"""Discover revision-bound branch candidates without asserting restoration need."""
import json
import sys
from pathlib import Path
from tools.integration_census import REPOS, get, pages

def discover(fetch=get):
    packet = {"candidates": [], "observations": [], "branch_observations": [], "current_heads": {}, "errors": []}
    for repo in REPOS:
        name = "footloose9/" + repo
        try:
            meta = fetch(repo)
            if meta.get("private") is not False:
                raise ValueError("nonpublic repository")
            head = fetch(repo + "/commits/" + meta["default_branch"])["sha"]
            packet["current_heads"][name] = head
            seen = set()
            for branch in pages(repo + "/branches", fetch=fetch):
                branch_name = branch["name"]
                candidate = branch["commit"]["sha"]
                role = next((role for prefix, role in (("evidence/", "evidence_ledger"), ("preservation/", "preserved_submission"), ("engineering/source-", "active_engineering"), ("rara/review-", "active_restoration"), ("rara/upstream-", "active_upstream")) if branch_name.startswith(prefix)), None)
                if role and role.startswith("active_"):
                    from urllib.parse import urlencode
                    query = urlencode({"state":"all","head":"Footloose9:"+branch_name})
                    reviews = pages(repo + "/pulls?" + query, fetch=fetch)
                    exact = [pr for pr in reviews if pr["head"]["sha"] == candidate and pr["head"]["repo"] and pr["head"]["repo"]["full_name"].lower() == name]
                    if not any(pr["state"] == "open" for pr in exact):
                        comparison = fetch(repo + "/compare/" + head + "..." + candidate)
                        disposition = "already_integrated" if comparison["ahead_by"] == 0 else "recovery_required"
                        packet["branch_observations"].append({
                            "repository": name, "branch": branch_name, "candidate": candidate,
                            "baseline": comparison["merge_base_commit"]["sha"],
                            "observed_head": head, "disposition": disposition,
                            "reviews": [pr["number"] for pr in exact],
                            "evidence": "https://api.github.com/repos/" + name + "/compare/" + head + "..." + candidate
                        })
                        if disposition == "recovery_required":
                            packet["candidates"].append({"repository":name,"baseline":comparison["merge_base_commit"]["sha"],"candidate":candidate,"branch":branch_name,"recovery_required":True})
                        continue
                if role:
                    packet["branch_observations"].append({"repository": name, "branch": branch_name, "candidate": candidate, "observed_head": head, "disposition": role})
                    continue
                if candidate == head or candidate in seen:
                    continue
                seen.add(candidate)
                comparison = fetch(repo + "/compare/" + head + "..." + candidate)
                baseline = comparison["merge_base_commit"]["sha"]
                packet["candidates"].append({"repository": name, "baseline": baseline,
                    "candidate": candidate, "branch": branch["name"]})
                if comparison["status"] == "behind" and comparison["ahead_by"] == 0:
                    packet["candidates"].pop()
                    packet["observations"].append({"repository": name, "baseline": baseline,
                        "candidate": candidate, "observed_head": head,
                        "disposition": "already_integrated",
                        "evidence": "https://api.github.com/repos/" + name + "/compare/" + head + "..." + candidate})
        except Exception as exc:
            packet["errors"].append({"repository": name, "error": type(exc).__name__, "http_status": getattr(exc, "code", None)})
    return packet

if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(discover(), sort_keys=True, indent=2))
