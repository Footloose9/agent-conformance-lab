#!/usr/bin/env python3
"""Independently evaluate a federated structural candidate set."""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
from typing import Any


def normalized_edges(values: Any) -> set[tuple[int, int]]:
    if not isinstance(values, list):
        raise ValueError("edge collection must be an array")
    result: set[tuple[int, int]] = set()
    for item in values:
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError("edge must be a two-item array")
        left, right = item
        if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
            raise ValueError("edge endpoints must be integers")
        if left >= right:
            raise ValueError("edge endpoints must be normalized")
        if (left, right) in result:
            raise ValueError("duplicate edge")
        result.add((left, right))
    return result


def expected_candidates(challenge: dict[str, Any]) -> list[list[list[int]]]:
    semantics = challenge["semantics"]
    node_count = semantics["node_count"]
    if type(node_count) is not int or node_count < 0:
        raise ValueError("node_count must be a nonnegative integer")
    required = normalized_edges(semantics["required_edges"])
    forbidden = normalized_edges(semantics["forbidden_edges"])
    if required & forbidden:
        raise ValueError("required and forbidden observations overlap")
    possible = {(left, right) for left in range(node_count) for right in range(left + 1, node_count)}
    if not (required | forbidden) <= possible:
        raise ValueError("observation outside declared node universe")
    unknown = sorted(possible - required - forbidden)
    expected: list[list[list[int]]] = []
    for mask in range(1 << len(unknown)):
        selected = set(required)
        for index, item in enumerate(unknown):
            if mask & (1 << index):
                selected.add(item)
        expected.append([[left, right] for left, right in sorted(selected)])
    return sorted(expected)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    challenge = json.loads(args.challenge.read_text(encoding="utf-8"))
    candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
    expected = expected_candidates(challenge)
    observed = candidate.get("candidates")
    reasons: list[str] = []
    if candidate.get("challenge_id") != challenge["challenge_id"]:
        reasons.append("challenge identity mismatch")
    if candidate.get("challenge_revision") != challenge["challenge_revision"]:
        reasons.append("challenge revision mismatch")
    if not isinstance(observed, list):
        reasons.append("candidate list is not an array")
    else:
        try:
            canonical_observed = sorted(
                [[left, right] for left, right in sorted(normalized_edges(graph))]
                for graph in observed
            )
            if canonical_observed != expected:
                reasons.append("candidate set differs from independently recomputed set")
        except ValueError as exc:
            reasons.append("invalid candidate edges: " + str(exc))
        if type(candidate.get("candidate_count")) is not int or len(observed) != candidate.get("candidate_count"):
            reasons.append("candidate_count does not match candidate list")
    expected_status = "unique" if len(expected) == 1 else "ambiguous"
    if candidate.get("status") != expected_status:
        reasons.append(f"status must be {expected_status}")
    result = {
        "schema_version": "agent-conformance-lab.federated-evaluation.v1",
        "evaluator_id": "independent.structural-completion-evaluator",
        "evaluator_revision": "r1",
        "challenge_id": challenge["challenge_id"],
        "challenge_revision": challenge["challenge_revision"],
        "expected_status": expected_status,
        "expected_candidate_count": len(expected),
        "accepted": not reasons,
        "reasons": reasons,
        "side_effects_observed": []
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if reasons:
        print("EVALUATOR REJECTED: " + "; ".join(reasons))
        return 1
    print(f"EVALUATOR ACCEPTED: {expected_status}, {len(expected)} candidate(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
