"""Generic provider-neutral benchmark execution and task evaluation.

The executor accepts any BenchmarkAdapter implementation. It creates one
bounded lifecycle per task, uses only the adapter's transient observation for
task-level evaluation, and never calculates an aggregate or ranking.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .adapter_contract import BenchmarkAdapter, RunRequest, RunResult, RunStatus
from .benchmark_contract import (
    BenchmarkManifest,
    BenchmarkTask,
    EvaluationResult,
    exact_structure_metrics,
)
from .runner import run


@dataclass(frozen=True)
class BenchmarkExecution:
    task: BenchmarkTask
    result: RunResult
    evaluation: EvaluationResult


def evaluate_task(
    manifest: BenchmarkManifest,
    task: BenchmarkTask,
    result: RunResult,
) -> EvaluationResult:
    """Evaluate one task without converting lifecycle failures into scores."""

    if task.expected_status is not None:
        reason = (
            "expected_status_observed"
            if result.status.value == task.expected_status
            else "unexpected_status"
        )
        return EvaluationResult(
            task_id=task.task_id,
            task_revision=task.task_revision,
            scorer_id=manifest.scorer_id,
            scorer_revision=manifest.scorer_revision,
            scoreable=False,
            reason=reason,
        )

    if result.status is not RunStatus.COMPLETED:
        return EvaluationResult(
            task_id=task.task_id,
            task_revision=task.task_revision,
            scorer_id=manifest.scorer_id,
            scorer_revision=manifest.scorer_revision,
            scoreable=False,
            reason="status_not_completed",
        )

    if result.observation is None and result.output_reference is None:
        return EvaluationResult(
            task_id=task.task_id,
            task_revision=task.task_revision,
            scorer_id=manifest.scorer_id,
            scorer_revision=manifest.scorer_revision,
            scoreable=False,
            reason="observation_unavailable",
        )

    return EvaluationResult(
        task_id=task.task_id,
        task_revision=task.task_revision,
        scorer_id=manifest.scorer_id,
        scorer_revision=manifest.scorer_revision,
        scoreable=True,
        metrics=exact_structure_metrics(task.expected_output, result.observation),
    )


def execute_manifest(
    manifest: BenchmarkManifest,
    adapter_factory: Callable[[], BenchmarkAdapter],
) -> tuple[BenchmarkExecution, ...]:
    """Run all tasks through a replaceable adapter factory.

    The factory is invoked once per task so adapter-owned state cannot silently
    leak between task executions. The returned records remain task-level.
    """

    executions: list[BenchmarkExecution] = []
    for task in manifest.tasks:
        adapter = adapter_factory()
        timeout = task.resource_limits.get("timeout_seconds")
        request = RunRequest(
            run_id=f"{manifest.benchmark_id}:{task.task_id}",
            manifest={
                "benchmark_id": manifest.benchmark_id,
                "benchmark_revision": manifest.benchmark_revision,
                "modality": manifest.modality,
                "scoring": {
                    "scorer_id": manifest.scorer_id,
                    "scorer_revision": manifest.scorer_revision,
                },
            },
            task={
                "task_id": task.task_id,
                "task_revision": task.task_revision,
                "input": dict(task.input),
            },
            timeout_seconds=timeout,
        )
        result = run(adapter, request)
        executions.append(
            BenchmarkExecution(
                task=task,
                result=result,
                evaluation=evaluate_task(manifest, task, result),
            )
        )
    return tuple(executions)
