"""Publish one already-qualified upstream contribution plan as a draft PR.

Publication is an explicit operator action.  The environment switch is an
additional brake so a qualification workflow cannot accidentally become an
outbound writer.  This tool never enables auto-merge and verifies the created
PR's identity before returning success.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable


class PublicationError(ValueError):
    pass


def load_plan(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        value = json.load(handle)
    if value.get("schema") == "public-integrity.upstream-contribution-report.v1":
        plans = value.get("plans", [])
        if len(plans) != 1:
            raise PublicationError("publication requires exactly one qualified plan")
        value = plans[0]
    if value.get("schema") != "public-integrity.upstream-contribution-plan.v1":
        raise PublicationError("unsupported contribution plan schema")
    if value.get("state") != "qualified_for_draft_pr":
        raise PublicationError("plan is not qualified for a draft PR")
    if value.get("policy", {}).get("auto_merge") is not False or not value.get("policy", {}).get("requires_maintainer_review"):
        raise PublicationError("plan policy does not require maintainer-reviewed draft publication")
    publish = value.get("publish", {})
    if publish.get("draft") is not True or publish.get("auto_merge") is not False:
        raise PublicationError("publisher accepts draft-only plans")
    return value


def publish(plan: dict[str, Any], run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run) -> dict[str, Any]:
    if os.environ.get("UPSTREAM_CONTRIBUTION_PUBLISH") != "1":
        raise PublicationError("set UPSTREAM_CONTRIBUTION_PUBLISH=1 for explicit outbound publication")
    target = plan["publish"]["base_repository"]
    source = plan["publish"]["head_repository"]
    head_branch = plan["publish"]["head_branch"]
    base_branch = plan["publish"]["base_branch"]
    owner = source.split("/", 1)[0]
    command = [
        "gh", "pr", "create", "--repo", target,
        "--head", f"{owner}:{head_branch}", "--base", base_branch,
        "--draft", "--title", plan["title"], "--body", plan["summary"],
    ]
    created = run(command, capture_output=True, text=True, check=False)
    if created.returncode:
        raise PublicationError(created.stderr.strip() or "gh pr create failed")
    url = created.stdout.strip().splitlines()[-1] if created.stdout.strip() else ""
    if not url.startswith("https://github.com/"):
        raise PublicationError("gh did not return a pull-request URL")
    verified = run(
        ["gh", "pr", "view", url, "--repo", target, "--json", "isDraft,baseRefName,headRefName,headRepositoryOwner,url"],
        capture_output=True,
        text=True,
        check=False,
    )
    if verified.returncode:
        raise PublicationError(verified.stderr.strip() or "created PR could not be read back")
    try:
        observed = json.loads(verified.stdout)
    except json.JSONDecodeError as exc:
        raise PublicationError("created PR readback was not JSON") from exc
    expected = {
        "isDraft": True,
        "baseRefName": base_branch,
        "headRefName": head_branch,
        "headRepositoryOwner": owner,
    }
    if any(observed.get(key) != value for key, value in expected.items()):
        raise PublicationError("created PR identity does not match the qualified plan")
    return {"status": "draft_pr_opened", "candidate_id": plan["candidate_id"], "url": observed.get("url", url), "repository": target}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    args = parser.parse_args(argv)
    try:
        result = publish(load_plan(args.plan))
    except (PublicationError, OSError, json.JSONDecodeError) as exc:
        print(f"upstream draft publication rejected: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
