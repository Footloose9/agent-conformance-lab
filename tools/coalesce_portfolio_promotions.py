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
        old = parse_evidence_ref(head)
        if old is None or head == new_ref or old >= newest:
            continue
        if item.get("baseRefName", "main") != "main":
            continue
        if item.get("isCrossRepository", False) is not False:
            continue
        author = item.get("author")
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
