#!/usr/bin/env python3
"""Read-only, deterministic federation state reconciliation.

The reconciler observes public GitHub refs, compare results, open pull requests,
and the latest Actions receipt.  It never mutates GitHub state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GitHubApiError(RuntimeError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"GitHub API {status}: {message}")
        self.status = status
        self.message = message


class GitHubApi:
    def __init__(self, token: str | None, api_url: str = "https://api.github.com") -> None:
        self.api_url = api_url.rstrip("/")
        self.token = token

    def get(self, path: str) -> Any:
        request = urllib.request.Request(
            self.api_url + path,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                message = json.loads(body).get("message", body)
            except json.JSONDecodeError:
                message = body
            raise GitHubApiError(exc.code, str(message)) from exc

    def branch_sha(self, repository: str, branch: str) -> str:
        encoded = urllib.parse.quote(branch, safe="/")
        payload = self.get(f"/repos/{repository}/git/ref/heads/{encoded}")
        return str(payload["object"]["sha"])

    def compare(self, repository: str, base_sha: str, head_sha: str) -> dict[str, Any]:
        return self.get(f"/repos/{repository}/compare/{base_sha}...{head_sha}")

    def open_pull_requests(self, repository: str, base: str) -> list[dict[str, Any]]:
        encoded_base = urllib.parse.quote(base, safe="")
        payload = self.get(
            f"/repos/{repository}/pulls?state=open&base={encoded_base}&per_page=100"
        )
        return payload if isinstance(payload, list) else []

    def workflow_runs(self, repository: str, branch: str) -> list[dict[str, Any]]:
        encoded_branch = urllib.parse.quote(branch, safe="")
        payload = self.get(
            f"/repos/{repository}/actions/runs?branch={encoded_branch}&per_page=20"
        )
        return payload.get("workflow_runs", []) if isinstance(payload, dict) else []


def stable_key(*parts: Any) -> str:
    material = "|".join(str(part) for part in parts)
    return "sha256:" + hashlib.sha256(material.encode("utf-8")).hexdigest()


def normalize_pr(pr: dict[str, Any]) -> dict[str, Any]:
    head = pr.get("head") or {}
    base = pr.get("base") or {}
    return {
        "number": pr.get("number"),
        "state": pr.get("state"),
        "title": pr.get("title"),
        "url": pr.get("html_url") or pr.get("url"),
        "head_ref": head.get("ref"),
        "head_sha": head.get("sha"),
        "base_ref": base.get("ref"),
        "updated_at": pr.get("updated_at"),
    }


def latest_workflow_receipt(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not runs:
        return None
    run = sorted(
        runs,
        key=lambda item: (item.get("updated_at") or "", item.get("id") or 0),
        reverse=True,
    )[0]
    return {
        "id": run.get("id"),
        "name": run.get("name"),
        "event": run.get("event"),
        "status": run.get("status"),
        "conclusion": run.get("conclusion"),
        "head_sha": run.get("head_sha"),
        "updated_at": run.get("updated_at"),
        "url": run.get("html_url") or run.get("url"),
    }


def classify_compare(compare: dict[str, Any]) -> str:
    status = compare.get("status")
    ahead = int(compare.get("ahead_by") or 0)
    behind = int(compare.get("behind_by") or 0)
    if status == "identical" or (ahead == 0 and behind == 0):
        return "in_sync"
    if status == "ahead" or (ahead > 0 and behind == 0):
        return "candidate_ahead"
    if status == "behind" or (ahead == 0 and behind > 0):
        return "candidate_behind"
    if status == "diverged" or (ahead > 0 and behind > 0):
        return "diverged"
    return "unverified"


def reconcile_repository(config: dict[str, Any], api: Any, observed_at: str) -> dict[str, Any]:
    repository = config["full_name"]
    main_ref = config.get("default_branch", "main")
    tracked_refs = config.get("tracked_refs", [])
    prs = api.open_pull_requests(repository, main_ref)
    normalized_prs = [normalize_pr(pr) for pr in prs]
    try:
        main_sha = api.branch_sha(repository, main_ref)
    except GitHubApiError as exc:
        return {
            "repository": repository,
            "default_branch": main_ref,
            "status": "blocked",
            "error": {"status": exc.status, "message": exc.message},
            "refs": [],
        }

    try:
        runs = api.workflow_runs(repository, main_ref)
        workflow_receipt = latest_workflow_receipt(runs)
    except GitHubApiError as exc:
        workflow_receipt = {
            "status": "unknown",
            "error": {"status": exc.status, "message": exc.message},
        }

    refs: list[dict[str, Any]] = []
    for tracked in sorted(tracked_refs, key=lambda item: item["name"]):
        branch = tracked["name"]
        try:
            head_sha = api.branch_sha(repository, branch)
        except GitHubApiError as exc:
            state = "missing" if exc.status == 404 else "unverified"
            refs.append(
                {
                    "name": branch,
                    "role": tracked.get("role", "unknown"),
                    "state": state,
                    "error": {"status": exc.status, "message": exc.message},
                }
            )
            continue

        try:
            comparison = api.compare(repository, main_sha, head_sha)
            state = classify_compare(comparison)
            comparison_record = {
                "status": comparison.get("status"),
                "ahead_by": comparison.get("ahead_by"),
                "behind_by": comparison.get("behind_by"),
                "total_commits": comparison.get("total_commits"),
                "merge_base": (comparison.get("merge_base_commit") or {}).get("sha"),
            }
        except GitHubApiError as exc:
            state = "unverified"
            comparison_record = {"error": {"status": exc.status, "message": exc.message}}

        matching_prs = [pr for pr in normalized_prs if pr.get("head_ref") == branch]
        receipt_key = stable_key(repository, branch, main_sha, head_sha, state)
        refs.append(
            {
                "name": branch,
                "role": tracked.get("role", "unknown"),
                "head_sha": head_sha,
                "main_sha": main_sha,
                "state": state,
                "comparison": comparison_record,
                "open_pull_requests": matching_prs,
                "idempotence_key": receipt_key,
                "observed_at": observed_at,
            }
        )

    return {
        "repository": repository,
        "default_branch": main_ref,
        "main_sha": main_sha,
        "status": "healthy" if all(ref["state"] == "in_sync" for ref in refs) else "drift_detected",
        "workflow_receipt": workflow_receipt,
        "open_pull_request_count": len(normalized_prs),
        "refs": refs,
    }


def reconcile(config: dict[str, Any], api: Any, observed_at: str) -> dict[str, Any]:
    repositories = [
        reconcile_repository(repository, api, observed_at)
        for repository in sorted(config["repositories"], key=lambda item: item["full_name"])
    ]
    states: dict[str, int] = {}
    for repository in repositories:
        for ref in repository.get("refs", []):
            state = ref.get("state", "unknown")
            states[state] = states.get(state, 0) + 1
    return {
        "schema": "public-integrity.federation-reconciliation.v1",
        "reconciliation_id": stable_key(config.get("version", "v1"), observed_at, "federation"),
        "observed_at": observed_at,
        "mode": "read_only",
        "mutation_authority": False,
        "automatic_merge": False,
        "automatic_deletion": False,
        "repositories": repositories,
        "summary": {
            "repository_count": len(repositories),
            "tracked_ref_count": sum(len(item.get("refs", [])) for item in repositories),
            "states": dict(sorted(states.items())),
        },
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN"))
    parser.add_argument("--api-url", default=os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    parser.add_argument("--observed-at", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    config = json.loads(args.config.read_text(encoding="utf-8"))
    observed_at = args.observed_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    result = reconcile(config, GitHubApi(args.token, args.api_url), observed_at)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
