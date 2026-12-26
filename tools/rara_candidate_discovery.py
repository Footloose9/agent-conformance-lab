"""Discover revision-bound branch candidates without asserting restoration need."""
import argparse
import json
from pathlib import Path
from tools.integration_census import REPOS, get, pages


def discover_repository(repo, fetch=get):
    packet = {
        "candidates": [],
        "observations": [],
        "branch_observations": [],
        "current_heads": {},
        "errors": [],
    }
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
            role = next(
                (
                    role
                    for prefix, role in (
                        ("evidence/", "evidence_ledger"),
                        ("preservation/", "preserved_submission"),
                        ("engineering/source-", "active_engineering"),
                        ("rara/review-", "active_restoration"),
                        ("rara/upstream-", "active_upstream"),
                    )
                    if branch_name.startswith(prefix)
                ),
                None,
            )
            if role and role.startswith("active_"):
                from urllib.parse import urlencode

                query = urlencode({"state": "all", "head": "Footloose9:" + branch_name})
                reviews = pages(repo + "/pulls?" + query, fetch=fetch)
                exact = [
                    pr
                    for pr in reviews
                    if pr["head"]["sha"] == candidate
                    and pr["head"]["repo"]
                    and pr["head"]["repo"]["full_name"].lower() == name
                ]
                if not any(pr["state"] == "open" for pr in exact):
                    comparison = fetch(repo + "/compare/" + head + "..." + candidate)
                    disposition = (
                        "already_integrated"
                        if comparison["ahead_by"] == 0
                        else "recovery_required"
                    )
                    packet["branch_observations"].append(
                        {
                            "repository": name,
                            "branch": branch_name,
                            "candidate": candidate,
                            "baseline": comparison["merge_base_commit"]["sha"],
                            "observed_head": head,
                            "disposition": disposition,
                            "reviews": [pr["number"] for pr in exact],
                            "evidence": "https://api.github.com/repos/"
                            + name
                            + "/compare/"
                            + head
                            + "..."
                            + candidate,
                        }
                    )
                    if disposition == "recovery_required":
                        packet["candidates"].append(
                            {
                                "repository": name,
                                "baseline": comparison["merge_base_commit"]["sha"],
                                "candidate": candidate,
                                "branch": branch_name,
                                "recovery_required": True,
                            }
                        )
                    continue
            if role:
                packet["branch_observations"].append(
                    {
                        "repository": name,
                        "branch": branch_name,
                        "candidate": candidate,
                        "observed_head": head,
                        "disposition": role,
                    }
                )
                continue
            if candidate == head or candidate in seen:
                continue
            seen.add(candidate)
            comparison = fetch(repo + "/compare/" + head + "..." + candidate)
            baseline = comparison["merge_base_commit"]["sha"]
            packet["candidates"].append(
                {
                    "repository": name,
                    "baseline": baseline,
                    "candidate": candidate,
                    "branch": branch_name,
                }
            )
            if comparison["status"] == "behind" and comparison["ahead_by"] == 0:
                packet["candidates"].pop()
                packet["observations"].append(
                    {
                        "repository": name,
                        "baseline": baseline,
                        "candidate": candidate,
                        "observed_head": head,
                        "disposition": "already_integrated",
                        "evidence": "https://api.github.com/repos/"
                        + name
                        + "/compare/"
                        + head
                        + "..."
                        + candidate,
                    }
                )
    except Exception as exc:
        packet["errors"].append(
            {
                "repository": name,
                "error": type(exc).__name__,
                "http_status": getattr(exc, "code", None),
            }
        )
    return packet


def merge_packets(packets, expected_repositories=()):
    merged = {
        "candidates": [],
        "observations": [],
        "branch_observations": [],
        "current_heads": {},
        "errors": [],
    }
    seen_candidates = set()
    for packet in packets:
        merged["current_heads"].update(packet.get("current_heads", {}))
        merged["errors"].extend(packet.get("errors", []))
        merged["branch_observations"].extend(packet.get("branch_observations", []))
        merged["observations"].extend(packet.get("observations", []))
        for candidate in packet.get("candidates", []):
            key = (
                candidate.get("repository"),
                candidate.get("baseline"),
                candidate.get("candidate"),
            )
            if key not in seen_candidates:
                seen_candidates.add(key)
                merged["candidates"].append(candidate)
    for repo in expected_repositories:
        full_name = "footloose9/" + repo
        if full_name not in merged["current_heads"]:
            merged["errors"].append(
                {
                    "repository": full_name,
                    "error": "discovery_artifact_missing",
                    "http_status": None,
                }
            )
    return merged


def discover(fetch=get, repositories=REPOS):
    return merge_packets(
        [discover_repository(repo, fetch=fetch) for repo in repositories],
        expected_repositories=repositories,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    parser.add_argument("--repository", choices=REPOS)
    parser.add_argument("--aggregate-from", type=Path)
    args = parser.parse_args()

    if args.repository:
        packet = discover_repository(args.repository)
    elif args.aggregate_from is not None:
        packets = []
        for path in sorted(args.aggregate_from.glob("**/discovery-*.json")):
            try:
                packets.append(json.loads(path.read_text()))
            except Exception as exc:
                packets.append(
                    {
                        "current_heads": {},
                        "candidates": [],
                        "observations": [],
                        "branch_observations": [],
                        "errors": [
                            {
                                "repository": path.stem,
                                "error": type(exc).__name__,
                                "http_status": None,
                            }
                        ],
                    }
                )
        packet = merge_packets(packets, expected_repositories=REPOS)
    else:
        packet = discover()

    Path(args.output).write_text(json.dumps(packet, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
