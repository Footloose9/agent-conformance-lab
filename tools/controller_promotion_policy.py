#!/usr/bin/env python3
"""Independent static contract for promoting the Public Integrity auto-merge controller."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_FRAGMENTS = (
    "cancel-in-progress: false",
    "types: [opened, synchronize, reopened, ready_for_review]",
    "pull-requests: write",
    "repos/$REPOSITORY/pulls/$pr_number/update-branch",
    "expected_head_sha=\"$head_sha\"",
    "decision=update_base",
    "updated_head_sha",
    "public-integrity.auto-merge-decision.v3",
    "high-risk path requires human review",
    "required workflow is not completed successfully",
)


def validate(workflow: str, changed_files: list[str]) -> None:
    expected = [".github/workflows/auto-merge-qualified-pr.yml"]
    if changed_files != expected:
        raise SystemExit(f"unexpected controller promotion paths: {changed_files!r}")
    text = Path(workflow).read_text(encoding="utf-8")
    missing = [fragment for fragment in REQUIRED_FRAGMENTS if fragment not in text]
    if missing:
        raise SystemExit(f"controller policy fragments missing: {missing!r}")
    forbidden = ("--admin", "--force", "github.ref --delete", "delete-ref")
    present = [fragment for fragment in forbidden if fragment in text]
    if present:
        raise SystemExit(f"controller policy contains forbidden mutation: {present!r}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workflow", required=True)
    parser.add_argument("--changed-files-json", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--base-sha", required=True)
    args = parser.parse_args()
    if len(args.head_sha) != 40 or len(args.base_sha) != 40:
        raise SystemExit("head and base must be full commit SHAs")
    validate(args.workflow, json.loads(args.changed_files_json))


if __name__ == "__main__":
    main()
