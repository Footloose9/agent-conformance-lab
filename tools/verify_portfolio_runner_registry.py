#!/usr/bin/env python3
"""Validate exact runner attribution against the portfolio runner registry.

This is an attribution check, not cryptographic attestation. A matrix cell is
accepted only when its complete runner identity/mode pair is explicitly present
in the registry and the registry entry points back to that exact cell.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

RUNNER_MODES = {
    "manual_observation",
    "repository_runner",
    "independent_replay",
    "independent_implementation",
}
QUALIFICATIONS = {"recorded_attribution", "recorded_observation"}


def runner_key(runner: dict[str, Any]) -> tuple[str, str]:
    return str(runner.get("identity", "")), str(runner.get("mode", ""))


def validate(
    matrix: dict[str, Any], registry: dict[str, Any]
) -> tuple[list[str], list[dict[str, Any]]]:
    errors: list[str] = []
    observations: list[dict[str, Any]] = []

    if registry.get("schema_version") != "portfolio-runner-registry.v1":
        errors.append("registry.schema_version is unsupported")
    if registry.get("registry_id") != "portfolio-runner-registry-20261227":
        errors.append("registry.registry_id is not the expected snapshot")
    entries = registry.get("entries")
    if not isinstance(entries, list) or not entries:
        errors.append("registry.entries must be a non-empty array")
        entries = []

    entry_index: dict[tuple[str, str], dict[str, Any]] = {}
    for index, entry in enumerate(entries):
        prefix = f"registry.entries[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        identity = entry.get("identity")
        mode = entry.get("mode")
        revision = entry.get("revision")
        qualification = entry.get("qualification")
        if not isinstance(identity, str) or not identity:
            errors.append(f"{prefix}.identity must be a non-empty string")
        if mode not in RUNNER_MODES:
            errors.append(f"{prefix}.mode is unsupported: {mode!r}")
        if not isinstance(revision, str) or not revision:
            errors.append(f"{prefix}.revision must be a non-empty string")
        if qualification not in QUALIFICATIONS:
            errors.append(f"{prefix}.qualification is unsupported: {qualification!r}")
        key = (identity if isinstance(identity, str) else "", mode if isinstance(mode, str) else "")
        if key in entry_index:
            errors.append(f"{prefix} duplicates runner key {key!r}")
        else:
            entry_index[key] = entry
        cell_ids = entry.get("cell_ids")
        if not isinstance(cell_ids, list) or not cell_ids or not all(
            isinstance(cell_id, str) and cell_id for cell_id in cell_ids
        ):
            errors.append(f"{prefix}.cell_ids must be a non-empty string array")

    matrix_cells = matrix.get("cells")
    if not isinstance(matrix_cells, list) or not matrix_cells:
        errors.append("matrix.cells must be a non-empty array")
        matrix_cells = []

    matrix_by_id: dict[str, dict[str, Any]] = {}
    for index, cell in enumerate(matrix_cells):
        prefix = f"matrix.cells[{index}]"
        if not isinstance(cell, dict):
            errors.append(f"{prefix} must be an object")
            continue
        cell_id = cell.get("cell_id")
        if not isinstance(cell_id, str) or not cell_id:
            errors.append(f"{prefix}.cell_id must be a non-empty string")
            continue
        if cell_id in matrix_by_id:
            errors.append(f"{prefix} duplicates cell_id {cell_id!r}")
            continue
        matrix_by_id[cell_id] = cell
        runner = cell.get("runner")
        if not isinstance(runner, dict):
            errors.append(f"{cell_id}.runner must be an object")
            continue
        identity, mode = runner_key(runner)
        if not identity:
            errors.append(f"{cell_id}.runner.identity must be a non-empty string")
        if mode not in RUNNER_MODES:
            errors.append(f"{cell_id}.runner.mode is unsupported: {mode!r}")
        entry = entry_index.get((identity, mode))
        if entry is None:
            errors.append(
                f"{cell_id}.runner is not recorded in the runner registry: "
                f"identity={identity!r}, mode={mode!r}"
            )
            continue
        if cell_id not in entry.get("cell_ids", []):
            errors.append(
                f"{cell_id}.runner registry entry does not point back to this cell"
            )
            continue
        observations.append(
            {
                "cell_id": cell_id,
                "identity": identity,
                "mode": mode,
                "revision": entry["revision"],
                "qualification": entry["qualification"],
            }
        )

    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        prefix = f"registry.entries[{index}]"
        for cell_id in entry.get("cell_ids", []):
            cell = matrix_by_id.get(cell_id)
            if cell is None:
                errors.append(f"{prefix} references missing matrix cell {cell_id!r}")
                continue
            runner = cell.get("runner")
            if not isinstance(runner, dict):
                errors.append(f"{prefix} references cell without a runner: {cell_id!r}")
                continue
            if runner_key(runner) != runner_key(entry):
                errors.append(
                    f"{prefix} runner key disagrees with matrix cell {cell_id!r}"
                )

    return errors, observations


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--matrix",
        default="portfolio-ledger/portfolio-evidence-matrix-20261227.json",
    )
    parser.add_argument(
        "--registry",
        default="portfolio-ledger/portfolio-runner-registry-20261227.json",
    )
    args = parser.parse_args()

    matrix = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    errors, observations = validate(matrix, registry)
    report = {
        "verifier_id": "portfolio-runner-registry-verifier",
        "verifier_revision": "1.0",
        "valid": not errors,
        "error_count": len(errors),
        "errors": errors,
        "observed_runner_count": len(observations),
        "observations": observations,
        "limits": [
            "Exact registry membership is attribution evidence, not cryptographic attestation.",
            "A recorded repository runner is not an independent reviewer.",
            "The registry is a dated snapshot and must be refreshed when runner identities change.",
        ],
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
