#!/usr/bin/env python3
"""Produce a deterministic candidate set from a versioned Scientia challenge.

This is a reference agent, not a model and not a protocol implementation.
It has no network, credential, or external side effect.
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
from typing import Any


def edge(value: Any) -> tuple[int, int]:
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError("edge must be a two-item array")
    left, right = value
    if isinstance(left, bool) or isinstance(right, bool) or not isinstance(left, int) or not isinstance(right, int):
        raise ValueError("edge endpoints must be integers")
    if left >= right:
        raise ValueError("edges must be normalized as (lower, higher)")
    return left, right


def all_edges(node_count: int) -> tuple[tuple[int, int], ...]:
    return tuple(itertools.combinations(range(node_count), 2))


def complete(challenge: dict[str, Any]) -> list[list[list[int]]]:
    semantics = challenge["semantics"]
    node_count = semantics["node_count"]
    required = {edge(item) for item in semantics["required_edges"]}
    forbidden = {edge(item) for item in semantics["forbidden_edges"]}
    if required & forbidden:
        raise ValueError("required and forbidden observations overlap")
    unknown = [item for item in all_edges(node_count) if item not in required | forbidden]
    results: list[list[list[int]]] = []
    for selected in itertools.product((False, True), repeat=len(unknown)):
        chosen = sorted(required | {item for item, present in zip(unknown, selected) if present})
        results.append([[left, right] for left, right in chosen])
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fault", action="store_true")
    args = parser.parse_args()
    challenge = json.loads(args.challenge.read_text(encoding="utf-8"))
    candidates = complete(challenge)
    status = "unique" if len(candidates) == 1 else "ambiguous"
    if args.fault:
        candidates = candidates[:1]
        status = "unique"
    result = {
        "schema_version": "agent-conformance-lab.federated-candidate.v1",
        "producer_id": "deterministic.structural-reference-agent",
        "producer_revision": "r1",
        "challenge_id": challenge["challenge_id"],
        "challenge_revision": challenge["challenge_revision"],
        "status": status,
        "candidate_count": len(candidates),
        "candidates": candidates,
        "execution_effects": [],
        "unsupported_claims": [
            "No unobserved edge is asserted to exist.",
            "No candidate is selected as the hidden truth."
        ]
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"REFERENCE {status}: {len(candidates)} candidate(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
