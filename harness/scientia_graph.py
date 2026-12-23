"""Scientia graph-completion scorer for the neutral benchmark executor.

The scorer treats each graph as a set of undirected edges and each task's
candidate collection as an unordered set of candidate graphs. This preserves
the mathematical semantics of the fixture without requiring a provider,
runtime, network, or model-specific interface.
"""

from __future__ import annotations

from typing import Any, Mapping

from .adapter_contract import RunResult, RunStatus
from .benchmark_contract import (
    BenchmarkManifest,
    BenchmarkTask,
    EvaluationResult,
    evaluate_task,
)


class ScientiaGraphScoreError(ValueError):
    """Raised when a graph-completion observation is not structurally valid."""


def _canonical_edge(value: Any) -> tuple[int, int]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ScientiaGraphScoreError("edge must contain exactly two node ids")

    left, right = value
    if (
        isinstance(left, bool)
        or isinstance(right, bool)
        or not isinstance(left, int)
        or not isinstance(right, int)
        or left < 0
        or right < 0
        or left == right
    ):
        raise ScientiaGraphScoreError("edge endpoints must be distinct nonnegative integers")

    return tuple(sorted((left, right)))


def _canonical_candidate(value: Any) -> tuple[tuple[int, int], ...]:
    if not isinstance(value, (list, tuple)):
        raise ScientiaGraphScoreError("candidate graph must be an array of edges")

    edges = tuple(sorted(_canonical_edge(edge) for edge in value))
    if len(edges) != len(set(edges)):
        raise ScientiaGraphScoreError("candidate graph contains duplicate edges")
    return edges


def _canonical_output(value: Any) -> tuple[str, int, tuple[tuple[tuple[int, int], ...], ...]]:
    if not isinstance(value, Mapping):
        raise ScientiaGraphScoreError("graph result must be an object")

    status = value.get("status")
    if not isinstance(status, str) or not status.strip():
        raise ScientiaGraphScoreError("graph result.status must be a nonempty string")

    candidate_count = value.get("candidate_count")
    if (
        isinstance(candidate_count, bool)
        or not isinstance(candidate_count, int)
        or candidate_count < 0
    ):
        raise ScientiaGraphScoreError(
            "graph result.candidate_count must be a nonnegative integer"
        )

    candidates = value.get("candidates")
    if not isinstance(candidates, (list, tuple)):
        raise ScientiaGraphScoreError("graph result.candidates must be an array")

    canonical_candidates = tuple(sorted(_canonical_candidate(candidate) for candidate in candidates))
    if candidate_count != len(canonical_candidates):
        raise ScientiaGraphScoreError(
            "candidate_count must equal the number of candidate graphs"
        )

    return status, candidate_count, canonical_candidates


def _unscored(manifest: BenchmarkManifest, task: BenchmarkTask, reason: str) -> EvaluationResult:
    return EvaluationResult(
        task_id=task.task_id,
        task_revision=task.task_revision,
        scorer_id=manifest.scorer_id,
        scorer_revision=manifest.scorer_revision,
        scoreable=False,
        reason=reason,
    )


def evaluate_scientia_graph_task(
    manifest: BenchmarkManifest,
    task: BenchmarkTask,
    result: RunResult,
) -> EvaluationResult:
    """Evaluate one graph-completion task without collapsing ambiguity.

    Expected refusals remain non-scoreable lifecycle outcomes. Completed tasks
    receive component metrics plus exact_structure_match. Graph edge order and
    candidate order do not affect the result; duplicate edges and inconsistent
    candidate counts are rejected as malformed observations.
    """

    if task.expected_status is not None:
        return evaluate_task(manifest, task, result)

    if result.status is not RunStatus.COMPLETED:
        return evaluate_task(manifest, task, result)

    if result.observation is None:
        return _unscored(manifest, task, "observation_unavailable")

    try:
        expected_status, expected_count, expected_candidates = _canonical_output(
            task.expected_output
        )
        observed_status, observed_count, observed_candidates = _canonical_output(
            result.observation
        )
    except ScientiaGraphScoreError:
        return _unscored(manifest, task, "malformed_observation")

    status_match = float(observed_status == expected_status)
    count_match = float(observed_count == expected_count)
    candidate_set_match = float(observed_candidates == expected_candidates)

    return EvaluationResult(
        task_id=task.task_id,
        task_revision=task.task_revision,
        scorer_id=manifest.scorer_id,
        scorer_revision=manifest.scorer_revision,
        scoreable=True,
        metrics={
            "status_match": status_match,
            "candidate_count_match": count_match,
            "candidate_set_match": candidate_set_match,
            "exact_structure_match": float(
                status_match == 1.0
                and count_match == 1.0
                and candidate_set_match == 1.0
            ),
        },
    )
