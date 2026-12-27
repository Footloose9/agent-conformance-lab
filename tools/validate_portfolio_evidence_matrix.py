#!/usr/bin/env python3
"""Validate the portfolio evidence matrix's bounded-claim invariants.

This is intentionally dependency-free. JSON Schema remains the structural
contract; this validator adds cross-field and semantic checks that JSON Schema
alone cannot express conveniently.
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
RUNNER_MODES = {
    "manual_observation",
    "repository_runner",
    "independent_replay",
    "independent_implementation",
}
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def add_error(errors: list[str], message: str) -> None:
    errors.append(message)


def validate(matrix: Any) -> tuple[list[str], Counter[str]]:
    errors: list[str] = []
    counts: Counter[str] = Counter()

    if not isinstance(matrix, dict):
        return ["matrix must be a JSON object"], counts

    if matrix.get("schema_version") != "1.0":
        add_error(errors, "schema_version must equal 1.0")
    if matrix.get("manifest_type") != "portfolio_evidence_matrix":
        add_error(errors, "manifest_type must equal portfolio_evidence_matrix")

    vocabulary = matrix.get("verdict_vocabulary")
    if not isinstance(vocabulary, list) or set(vocabulary) != VERDICTS or len(vocabulary) != len(VERDICTS):
        add_error(errors, "verdict_vocabulary must contain exactly the five supported verdicts")

    cells = matrix.get("cells")
    if not isinstance(cells, list) or not cells:
        add_error(errors, "cells must be a non-empty array")
        return errors, counts

    seen_ids: set[str] = set()
    for index, cell in enumerate(cells):
        prefix = f"cells[{index}]"
        if not isinstance(cell, dict):
            add_error(errors, f"{prefix} must be an object")
            continue

        cell_id = cell.get("cell_id")
        if not isinstance(cell_id, str) or not cell_id:
            add_error(errors, f"{prefix}.cell_id must be a non-empty string")
        elif cell_id in seen_ids:
            add_error(errors, f"duplicate cell_id: {cell_id}")
        else:
            seen_ids.add(cell_id)

        head = cell.get("head_sha")
        if not isinstance(head, str) or not SHA_RE.fullmatch(head):
            add_error(errors, f"{prefix}.head_sha must be a 40-character lowercase SHA")

        verdict = cell.get("verdict")
        if verdict not in VERDICTS:
            add_error(errors, f"{prefix}.verdict is unsupported: {verdict!r}")
        else:
            counts[verdict] += 1

        relationship = cell.get("producer_relationship")
        if relationship not in RELATIONSHIPS:
            add_error(errors, f"{prefix}.producer_relationship is unsupported: {relationship!r}")

        runner = cell.get("runner")
        if not isinstance(runner, dict):
            add_error(errors, f"{prefix}.runner must be an object")
            runner = {}

        mode = runner.get("mode")
        if mode not in RUNNER_MODES:
            add_error(errors, f"{prefix}.runner.mode is unsupported: {mode!r}")

        evidence_refs = cell.get("evidence_refs")
        if not isinstance(evidence_refs, list):
            add_error(errors, f"{prefix}.evidence_refs must be an array")
            evidence_refs = []

        replay_command = cell.get("replay_command")
        if not isinstance(replay_command, str) or not replay_command.strip():
            add_error(errors, f"{prefix}.replay_command must be non-empty")

        limits = cell.get("limits")
        if not isinstance(limits, list) or not all(isinstance(item, str) for item in limits):
            add_error(errors, f"{prefix}.limits must be an array of strings")

        if verdict == "AGREES" and not evidence_refs:
            add_error(errors, f"{prefix}: AGREES requires at least one evidence reference")

        if verdict == "CONTRADICTED":
            basis = cell.get("basis")
            if not isinstance(basis, list) or not basis or not all(isinstance(item, str) for item in basis):
                add_error(errors, f"{prefix}: CONTRADICTED requires a non-empty textual basis")

        if relationship == "independent_produced" and mode not in {
            "independent_replay",
            "independent_implementation",
        }:
            add_error(
                errors,
                f"{prefix}: independent_produced requires an independent runner mode",
            )

        if mode == "manual_observation" and relationship == "independent_produced":
            add_error(
                errors,
                f"{prefix}: manual observation cannot be labeled independent_produced",
            )

    return errors, counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "matrix",
        nargs="?",
        default="portfolio-ledger/portfolio-evidence-matrix-20261227.json",
    )
    args = parser.parse_args()

    path = Path(args.matrix)
    try:
        matrix = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        result = {"valid": False, "errors": [f"file not found: {path}"]}
        print(json.dumps(result, indent=2))
        return 1
    except json.JSONDecodeError as exc:
        result = {"valid": False, "errors": [f"invalid JSON: {exc}"]}
        print(json.dumps(result, indent=2))
        return 1

    errors, counts = validate(matrix)
    result = {
        "valid": not errors,
        "cell_count": len(matrix.get("cells", [])) if isinstance(matrix, dict) else 0,
        "verdict_counts": dict(sorted(counts.items())),
        "errors": errors,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
