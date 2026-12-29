#!/usr/bin/env python3
"""Select superseded generated portfolio-promotion PRs.

This module is deliberately side-effect free. The workflow owns the GitHub
comment/close mutations after this selector returns exact, validated targets.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any


REF_RE = re.compile(r"^evidence/portfolio-inference-r001/(\d+)/(\d+)$")
BOT_LOGIN = "github-actions[bot]"


def parse_evidence_ref(value: Any) -> tuple[int, int] | None:
    if not isinstance(value, str):
        return None
    match = REF_RE.fullmatch(value)
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def select_superseded(
    pull_requests: list[dict[str, Any]], new_ref: str
) -> list[dict[str, Any]]:
    """Return only older, same-repository, bot-generated promotion PRs."""
    newest = parse_evidence_ref(new_ref)
    if newest is None:
        raise ValueError("new_ref must be an evidence/portfolio-inference-r001 ref")

    selected: list[dict[str, Any]] = []
    for item in pull_requests:
        if not isinstance(item, dict):
            continue
        head = item.get("headRefName")
        if head is None and isinstance(item.get("head"), dict):
            head = item["head"].get("ref")
        old = parse_evidence_ref(head)
        if old is None or head == new_ref or old >= newest:
            continue

        base = item.get("baseRefName")
        if base is None and isinstance(item.get("base"), dict):
            base = item["base"].get("ref")
        if base is not None and base != "main":
            continue

        cross_repository = item.get("isCrossRepository")
        if cross_repository is None:
            head_repo = item.get("head", {}).get("repo", {}).get("full_name") if isinstance(item.get("head"), dict) else None
            base_repo = item.get("base", {}).get("repo", {}).get("full_name") if isinstance(item.get("base"), dict) else None
            if head_repo is not None and base_repo is not None:
                cross_repository = head_repo != base_repo
        if cross_repository is True:
            continue

        author = item.get("author", item.get("user"))
        login = author.get("login") if isinstance(author, dict) else None
        if login != BOT_LOGIN:
            continue
        number = item.get("number")
        if not isinstance(number, int) or number <= 0:
            continue
        selected.append(
            {
                "number": number,
                "headRefName": head,
                "run_id": old[0],
                "run_attempt": old[1],
                "reason": "superseded_by_newer_portfolio_evidence_ref",
            }
        )
    return sorted(selected, key=lambda row: (row["run_id"], row["run_attempt"], row["number"]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--new-ref", required=True)
    args = parser.parse_args()

    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, list):
            raise ValueError("pull-request input must be an array")
        selected = select_superseded(payload, args.new_ref)
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        print(f"invalid promotion input: {exc}", file=sys.stderr)
        return 2

    json.dump(selected, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
