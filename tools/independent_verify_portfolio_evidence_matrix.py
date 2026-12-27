#!/usr/bin/env python3
"""Independent structural verifier for the portfolio evidence matrix.

This implementation deliberately does not import the reference validator.
It checks the same public contract through a separate code path. It remains
repository-produced until an external runner executes and publishes it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

VERDICTS = {"AGREES", "CONTRADICTED", "CANNOT_TELL", "UNSUPPORTED", "NOT_RUN"}
RELATIONSHIPS = {"author_produced", "independent_produced", "mixed", "unknown"}
MODES = {
    "manual_observation",
    "repository_runner",
    "independent_replay",
    "independent_implementation",
}
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def validate(matrix: Any) -> tuple[list[str], Counter[str]]:
    errors: list[str] = []
    counts: Counter[str] = Counter()

    if not isinstance(matrix, dict):
        return ["matrix must be an object"], counts

    if matrix.get("schema_version") != "1.0":
        errors.append("schema_version must equal 1.0")
    if matrix.get("manifest_type") != "portfolio_evidence_matrix":
        errors.append("manifest_type must equal portfolio_evidence_matrix")

    vocabulary = matrix.get("verdict_vocabulary")
    if not isinstance(vocabulary, list) or set(vocabulary) != VERDICTS:
        errors.append("verdict_vocabulary does not equal the supported vocabulary")

    cells = matrix.get("cells")
    if not isinstance(cells, list) or not cells:
        errors.append("cells must be a non-empty array")
        return errors, counts

    ids: set[str] = set()
    for index, cell in enumerate(cells):
        prefix = f"cells[{index}]"
        if not isinstance(cell, dict):
            errors.append(f"{prefix} must be an object")
            continue

        cell_id = cell.get("cell_id")
        if not isinstance(cell_id, str) or not cell_id:
            errors.append(f"{prefix}.cell_id must be non-empty")
        elif cell_id in ids:
            errors.append(f"duplicate cell_id: {cell_id}")
        else:
            ids.add(cell_id)

        head_sha = cell.get("head_sha")
        if not isinstance(head_sha, str) or not SHA_RE.fullmatch(head_sha):
            errors.append(f"{prefix}.head_sha is not a lowercase 40-character SHA")

        verdict = cell.get("verdict")
        if verdict not in VERDICTS:
            errors.append(f"{prefix}.verdict is unsupported")
        else:
            counts[verdict] += 1

        relationship = cell.get("producer_relationship")
        if relationship not in RELATIONSHIPS:
            errors.append(f"{prefix}.producer_relationship is unsupported")

        runner = cell.get("runner")
        if not isinstance(runner, dict):
            errors.append(f"{prefix}.runner must be an object")
            runner = {}
        mode = runner.get("mode")
        if mode not in MODES:
            errors.append(f"{prefix}.runner.mode is unsupported")

        evidence_refs = cell.get("evidence_refs")
        if not isinstance(evidence_refs, list):
            errors.append(f"{prefix}.evidence_refs must be an array")
            evidence_refs = []

        replay = cell.get("replay_command")
        if not isinstance(replay, str) or not replay.strip():
            errors.append(f"{prefix}.replay_command must be non-empty")

        limits = cell.get("limits")
        if not isinstance(limits, list) or not all(isinstance(item, str) for item in limits):
            errors.append(f"{prefix}.limits must be an array of strings")

        if verdict == "AGREES" and not evidence_refs:
            errors.append(f"{prefix}: AGREES requires evidence_refs")
        if verdict == "CONTRADICTED":
            basis = cell.get("basis")
            if not isinstance(basis, list) or not basis:
                errors.append(f"{prefix}: CONTRADICTED requires basis")
        if relationship == "independent_produced" and mode not in {
            "independent_replay",
            "independent_implementation",
        }:
            errors.append(f"{prefix}: independent_produced needs an independent mode")

    return errors, counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "matrix",
        nargs="?",
        default="portfolio-ledger/portfolio-evidence-matrix-20261227.json",
    )
    args = parser.parse_args()

    try:
        matrix = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(json.dumps({"valid": False, "errors": ["matrix not found"]}, indent=2))
        return 1
    except json.JSONDecodeError as exc:
        print(json.dumps({"valid": False, "errors": [f"invalid JSON: {exc}"]}, indent=2))
        return 1

    errors, counts = validate(matrix)
    result = {
        "verifier_id": "portfolio-independent-verifier",
        "verifier_revision": "1.0",
        "valid": not errors,
        "cell_count": len(matrix.get("cells", [])),
        "verdict_counts": dict(sorted(counts.items())),
        "errors": errors,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
