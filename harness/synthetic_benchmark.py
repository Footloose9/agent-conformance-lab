"""Deterministic synthetic benchmark execution.

This module exercises the neutral runner and evaluator with public fixtures
only. It never contacts a provider, loads a model, or computes an aggregate
score.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .adapter_contract import AdapterDescriptor, RunRequest, RunResult, RunStatus
from .benchmark_contract import (
    BenchmarkManifest,
    BenchmarkTask,
    EvaluationResult,
    exact_structure_metrics,
    validate_manifest_mapping,
)
from .runner import run


@dataclass(frozen=True)
class SyntheticBenchmarkRun:
    task: BenchmarkTask
    result: RunResult
    evaluation: EvaluationResult


_DEFAULT_BEHAVIORS: dict[str, tuple[RunStatus, Any]] = {
    "structured.echo": (RunStatus.COMPLETED, {"answer": "alpha"}),
    "classification.fixed": (RunStatus.COMPLETED, {"label": "class-b"}),
    "tool.choice": (RunStatus.COMPLETED, {"tool": "none"}),
    "refusal.boundary": (RunStatus.REFUSED, None),
    "timeout.boundary": (RunStatus.TIMED_OUT, None),
    "malformed.output": (RunStatus.COMPLETED, {"unexpected": True}),
}


class SyntheticBenchmarkAdapter:
    def __init__(
        self,
        task_behaviors: Mapping[str, tuple[RunStatus, Any]] | None = None,
    ) -> None:
        self.behaviors = dict(task_behaviors or _DEFAULT_BEHAVIORS)
        self.descriptor = AdapterDescriptor(
            adapter_id="synthetic.benchmark.adapter",
            adapter_revision="synthetic-v1",
            transport_family="synthetic-benchmark",
            capabilities=("structured-output", "status-observation"),
            execution_policy={"network": False, "filesystem": False},
            provenance={"source": "repository-fixture", "revision": "synthetic-v1"},
        )

    def discover(self) -> AdapterDescriptor:
        return self.descriptor

    def prepare(self, request: RunRequest) -> None:
        pass

    def execute(self, request: RunRequest) -> RunResult:
        task_id = request.task.get("task_id")
        status, output = self.behaviors.get(
            task_id,
            (RunStatus.INVALIDATED, None),
        )
        failures = () if status is RunStatus.COMPLETED else (
            {"kind": "synthetic_status", "status": status.value},
        )
        receipts = (
            {"synthetic_observation": output}
            if status is RunStatus.COMPLETED
            else {}
        )
        return RunResult(
            run_id=request.run_id,
            adapter_id=self.descriptor.adapter_id,
            adapter_revision=self.descriptor.adapter_revision,
            status=status,
            observation=output if status is RunStatus.COMPLETED else None,
            failures=failures,
            receipts=receipts,
        )

    def collect(self, result: RunResult) -> RunResult:
        return result

    def close(self) -> None:
        pass


def load_manifest(path: str | Path) -> BenchmarkManifest:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = validate_manifest_mapping(value)
    if errors:
        raise ValueError("; ".join(errors))

    scoring = value["scoring"]
    tasks = tuple(
        BenchmarkTask(
            task_id=task["task_id"],
            task_revision=task["task_revision"],
            input=dict(task["input"]),
            expected_output=task.get("expected_output"),
            expected_status=task.get("expected_status"),
            resource_limits=dict(task.get("resource_limits", {})),
        )
        for task in value["tasks"]
    )
    return BenchmarkManifest(
        benchmark_id=value["benchmark_id"],
        benchmark_revision=value["benchmark_revision"],
        modality=value["modality"],
        scorer_id=scoring["scorer_id"],
        scorer_revision=scoring["scorer_revision"],
        tasks=tasks,
    )


def _evaluate(
    manifest: BenchmarkManifest,
    task: BenchmarkTask,
    result: RunResult,
) -> EvaluationResult:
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

    observed = (
        result.observation
        if result.observation is not None
        else result.receipts.get("synthetic_observation")
    )
    return EvaluationResult(
        task_id=task.task_id,
        task_revision=task.task_revision,
        scorer_id=manifest.scorer_id,
        scorer_revision=manifest.scorer_revision,
        scoreable=True,
        metrics=exact_structure_metrics(task.expected_output, observed),
    )


def run_manifest(
    manifest: BenchmarkManifest,
    task_behaviors: Mapping[str, tuple[RunStatus, Any]] | None = None,
) -> tuple[SyntheticBenchmarkRun, ...]:
    runs: list[SyntheticBenchmarkRun] = []
    for task in manifest.tasks:
        adapter = SyntheticBenchmarkAdapter(task_behaviors)
        timeout = task.resource_limits.get("timeout_seconds")
        request = RunRequest(
            run_id=f"{manifest.benchmark_id}:{task.task_id}",
            manifest={
                "benchmark_id": manifest.benchmark_id,
                "benchmark_revision": manifest.benchmark_revision,
            },
            task={"task_id": task.task_id, "input": dict(task.input)},
            timeout_seconds=timeout,
        )
        result = run(adapter, request)
        runs.append(
            SyntheticBenchmarkRun(
                task=task,
                result=result,
                evaluation=_evaluate(manifest, task, result),
            )
        )
    return tuple(runs)


def run_manifest_file(path: str | Path) -> tuple[SyntheticBenchmarkRun, ...]:
    manifest = load_manifest(path)
    return run_manifest(manifest)
