#!/usr/bin/env python3
"""Execute the currently supported evidence-matrix mutations.

The harness is deliberately honest about capability. It executes mutations
that the structural validators can falsify and records mutations that require
live GitHub, runtime-effect, runner-registry, or external-runner evidence.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
from pathlib import Path
from typing import Any


def load_module(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load verifier: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def set_cell_field(matrix: dict[str, Any], cell_id: str, field: str, value: Any) -> None:
    for cell in matrix.get("cells", []):
        if cell.get("cell_id") == cell_id:
            cell[field] = value
            return
    raise KeyError(f"cell not found: {cell_id}")


def apply_operations(matrix: dict[str, Any], operations: list[dict[str, Any]]) -> dict[str, Any]:
    mutated = copy.deepcopy(matrix)
    for operation in operations:
        if operation.get("kind") != "set_cell_field":
            raise ValueError(f"unsupported operation: {operation}")
        set_cell_field(
            mutated,
            operation["cell_id"],
            operation["field"],
            operation["value"],
        )
    return mutated


def apply_live_head_operations(
    manifest: dict[str, Any], operations: list[dict[str, Any]]
) -> dict[str, Any]:
    mutated = copy.deepcopy(manifest)
    for operation in operations:
        if operation.get("kind") != "set_repository_field":
            raise ValueError(f"unsupported live-head operation: {operation}")
        repository = operation["repository"]
        branch = operation.get("branch", "main")
        for observation in mutated.get("repositories", []):
            if (
                observation.get("repository") == repository
                and observation.get("branch") == branch
            ):
                observation[operation["field"]] = operation["value"]
                break
        else:
            raise KeyError(f"branch observation not found: {repository}:{branch}")
    return mutated


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--matrix",
        default="portfolio-ledger/portfolio-evidence-matrix-20261227.json",
    )
    parser.add_argument(
        "--fixtures",
        default="portfolio-ledger/portfolio-evidence-matrix-mutation-fixtures-20261227.json",
    )
    parser.add_argument(
        "--reference",
        default="tools/validate_portfolio_evidence_matrix.py",
    )
    parser.add_argument(
        "--independent",
        default="tools/independent_verify_portfolio_evidence_matrix.py",
    )
    parser.add_argument(
        "--live-head-manifest",
        default="portfolio-ledger/portfolio-live-branch-heads-20261227.json",
    )
    parser.add_argument(
        "--runner-registry",
        default="portfolio-ledger/portfolio-runner-registry-20261227.json",
    )
    args = parser.parse_args()

    matrix_path = Path(args.matrix)
    fixtures_path = Path(args.fixtures)
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    fixtures = json.loads(fixtures_path.read_text(encoding="utf-8"))
    live_head_manifest = json.loads(
        Path(args.live_head_manifest).read_text(encoding="utf-8")
    )
    runner_registry_manifest = json.loads(
        Path(args.runner_registry).read_text(encoding="utf-8")
    )

    reference = load_module(Path(args.reference), "reference_verifier")
    independent = load_module(Path(args.independent), "independent_verifier")
    live_head = load_module(Path("tools/verify_live_branch_heads.py"), "live_head_verifier")
    # Mutation fixtures operate on the same expanded scope as the CLI verifier.
    live_head_manifest = live_head.expand_scope(
        live_head_manifest, Path(args.live_head_manifest)
    )
    runtime_effect = load_module(
        Path("tools/m005_runtime_effect_observer.py"),
        "m005_runtime_effect_observer",
    )
    runner_registry_module = load_module(
        Path("tools/verify_portfolio_runner_registry.py"),
        "runner_registry_verifier",
    )

    results: list[dict[str, Any]] = []
    failures: list[str] = []
    for fixture in fixtures.get("mutations", []):
        execution = fixture.get("execution", {})
        support = execution.get("support", "unknown")
        mutation_id = fixture["mutation_id"]

        if support == "live_branch_lookup":
            baseline_errors, baseline_observations = live_head.validate(
                live_head_manifest
            )
            mutated_live_manifest = apply_live_head_operations(
                live_head_manifest,
                execution.get("operations", []),
            )
            mutation_errors, mutation_observations = live_head.validate(
                mutated_live_manifest
            )
            passed = not baseline_errors and bool(mutation_errors)
            results.append({
                "mutation_id": mutation_id,
                "status": "REJECTED_BY_LIVE_BRANCH_VERIFIER",
                "baseline_error_count": len(baseline_errors),
                "mutation_error_count": len(mutation_errors),
                "baseline_observation_count": len(baseline_observations),
                "mutation_observation_count": len(mutation_observations),
            })
            if not passed:
                failures.append(mutation_id)
            continue

        if support == "requires_runtime_effect_observer":
            observation = runtime_effect.observe()
            verdict = observation.get("verdict")
            passed = bool(observation.get("valid")) and verdict == "AGREES"
            results.append({
                "mutation_id": mutation_id,
                "status": (
                    "REPLAY_SAFETY_GUARD_CONFIRMED"
                    if passed
                    else "NOT_REPLAY_SAFE"
                ),
                "observer": observation,
            })
            if not passed:
                failures.append(mutation_id)
            continue

        if support == "requires_runner_registry":
            baseline_errors, baseline_observations = runner_registry_module.validate(
                matrix, runner_registry_manifest
            )
            mutated = apply_operations(matrix, execution.get("operations", []))
            mutation_errors, mutation_observations = runner_registry_module.validate(
                mutated, runner_registry_manifest
            )
            passed = not baseline_errors and bool(mutation_errors)
            results.append({
                "mutation_id": mutation_id,
                "status": (
                    "REJECTED_BY_RUNNER_REGISTRY"
                    if passed
                    else "NOT_REJECTED_BY_RUNNER_REGISTRY"
                ),
                "baseline_error_count": len(baseline_errors),
                "mutation_error_count": len(mutation_errors),
                "baseline_observation_count": len(baseline_observations),
                "mutation_observation_count": len(mutation_observations),
                "mutation_errors": mutation_errors,
            })
            if not passed:
                failures.append(mutation_id)
            continue

        if support != "reference_and_independent":
            results.append({
                "mutation_id": mutation_id,
                "status": "NOT_EXECUTED",
                "required_capability": support,
                "reason": "Current structural verifiers do not claim this capability.",
            })
            continue

        mutated = apply_operations(matrix, execution.get("operations", []))
        reference_errors, _ = reference.validate(mutated)
        independent_errors, _ = independent.validate(mutated)
        passed = bool(reference_errors) and bool(independent_errors)
        results.append({
            "mutation_id": mutation_id,
            "status": "REJECTED_BY_BOTH",
            "reference_error_count": len(reference_errors),
            "independent_error_count": len(independent_errors),
        })
        if not passed:
            failures.append(mutation_id)

    report = {
        "harness_id": "portfolio-evidence-mutation-harness",
        "harness_revision": "1.1",
        "valid": not failures,
        "executed": sum(
            1
            for item in results
            if item["status"]
            in {
                "REJECTED_BY_BOTH",
                "REJECTED_BY_LIVE_BRANCH_VERIFIER",
                "REPLAY_SAFETY_GUARD_CONFIRMED",
                "REJECTED_BY_RUNNER_REGISTRY",
            }
        ),
        "not_executed": sum(1 for item in results if item["status"] == "NOT_EXECUTED"),
        "failures": failures,
        "results": results,
        "limits": [
            "NOT_EXECUTED is an explicit capability boundary, not a pass.",
            "M005 observes the real drain and Inbox path with a synthetic effect sink.",
            "M005 confirms at-most-once behavior by holding an ambiguous delivery; it does not prove completion of the held obligation.",
            "M006 requires exact runner identity/mode membership in the dated registry.",
            "M006 registry rejection does not establish cryptographic attestation.",
        ],
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
