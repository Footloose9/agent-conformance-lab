"""Deterministic synthetic benchmark execution.

This module exercises the neutral runner and evaluator with public fixtures
only. It never contacts a provider, loads a model, or computes an aggregate
score.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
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
from .benchmark_executor import (
    _digest, append_execution_evidence, execute_manifest, verify_execution_evidence,
)
from .result_store import AppendOnlyResultStore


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


@dataclass(frozen=True)
class SyntheticReplayVerification:
    """Bounded reproduction of a known, offline fixture; never a model score."""

    record_id: str
    fixture_digest: str
    scoreable: bool
    metrics: Mapping[str, float]
    scope: str = "synthetic-fixture-only"


@dataclass(frozen=True)
class SyntheticComparisonDecision:
    comparable: bool
    reasons: tuple[str, ...] = ()
    left: SyntheticReplayVerification | None = None
    right: SyntheticReplayVerification | None = None
    scope: str = "synthetic-fixture-only"


def _fixture_snapshot(task_behaviors: Mapping[str, tuple[RunStatus, Any]] | None
                      ) -> tuple[dict[str, tuple[RunStatus, Any]], str]:
    # Snapshot the declared fixture, preserving the adapter's default semantics.
    raw = dict(task_behaviors or _DEFAULT_BEHAVIORS)
    canonical: dict[str, list[Any]] = {}
    for key, behavior in raw.items():
        if (not isinstance(key, str) or not key.strip()
                or not isinstance(behavior, (tuple, list)) or len(behavior) != 2
                or not isinstance(behavior[0], RunStatus)):
            raise ValueError("malformed synthetic fixture behavior")
        canonical[key] = [behavior[0].value, behavior[1]]
    digest = _digest(canonical)
    copy = json.loads(json.dumps(canonical, allow_nan=False))
    return {key: (RunStatus(value[0]), value[1]) for key, value in copy.items()}, digest


def _single_task(manifest: BenchmarkManifest, task_id: str) -> BenchmarkManifest:
    if (manifest.scorer_id, manifest.scorer_revision) != ("exact-structure-match", "r1"):
        raise ValueError("synthetic replay scorer is not independently qualified")
    tasks = tuple(task for task in manifest.tasks if task.task_id == task_id)
    if len(tasks) != 1:
        raise ValueError("synthetic replay task is absent or ambiguous")
    return replace(manifest, tasks=tasks)


def append_synthetic_fixture_evidence(
    store: AppendOnlyResultStore, manifest: BenchmarkManifest, task_id: str,
    provenance: Mapping[str, Any], *, recorded_at: str,
    task_behaviors: Mapping[str, tuple[RunStatus, Any]] | None = None,
) -> str:
    """Execute only the built-in data-driven fixture and pin its declaration."""
    if "synthetic_fixture_digest" in provenance:
        raise ValueError("synthetic_fixture_digest is a reserved provenance field")
    single = _single_task(manifest, task_id)
    behaviors, digest = _fixture_snapshot(task_behaviors)
    execution = execute_manifest(single, lambda: SyntheticBenchmarkAdapter(behaviors))[0]
    return append_execution_evidence(
        store, single, execution, {**provenance, "synthetic_fixture_digest": digest},
        recorded_at=recorded_at,
    )


def verify_synthetic_replay(
    store: AppendOnlyResultStore, record_id: str, manifest: BenchmarkManifest,
    task_id: str, *, task_behaviors: Mapping[str, tuple[RunStatus, Any]] | None = None,
) -> SyntheticReplayVerification:
    """Re-execute a pinned fixture and independently cross-check its task oracle."""
    single = _single_task(manifest, task_id)
    task = single.tasks[0]
    behaviors, digest = _fixture_snapshot(task_behaviors)
    verification = verify_execution_evidence(
        store, record_id, single, task_id,
        expected_provenance_fields={"synthetic_fixture_digest": digest},
    )
    replay = execute_manifest(single, lambda: SyntheticBenchmarkAdapter(behaviors))[0]
    if replay.binding is None or asdict(replay.binding) != verification["binding_digests"]:
        raise ValueError("synthetic replay differs from pinned execution binding")

    # Independent fixture oracle: compare the known declarative outcome against
    # the actual scorer and status. Strict JSON identity catches Python's
    # coercive equality (e.g. True == 1) without changing the existing scorer.
    expected_status, fixture_output = behaviors.get(task_id, (RunStatus.INVALIDATED, None))
    if replay.result.status is not expected_status:
        raise ValueError("synthetic replay status differs from fixture oracle")
    scoreable = (task.expected_status is None and
                 expected_status is RunStatus.COMPLETED and fixture_output is not None)
    if replay.evaluation.scoreable is not scoreable:
        raise ValueError("synthetic replay scoreability differs from fixture oracle")
    if task.expected_status is not None:
        expected_reason = ("expected_status_observed" if expected_status.value == task.expected_status
                           else "unexpected_status")
    elif expected_status is not RunStatus.COMPLETED:
        expected_reason = "status_not_completed"
    elif fixture_output is None:
        expected_reason = "observation_unavailable"
    else:
        expected_reason = None
    if replay.evaluation.reason != expected_reason:
        raise ValueError("synthetic replay evaluation reason differs from fixture oracle")
    oracle_metrics = (
        {"exact_structure_match": float(_digest(task.expected_output) == _digest(fixture_output))}
        if scoreable else {}
    )
    if _digest(replay.evaluation.metrics) != _digest(oracle_metrics):
        raise ValueError("synthetic scorer differs from strict fixture oracle")
    return SyntheticReplayVerification(record_id, digest, scoreable, oracle_metrics)


def compare_synthetic_fixtures(
    store: AppendOnlyResultStore, left_record_id: str, right_record_id: str,
    manifest: BenchmarkManifest, task_id: str, *,
    left_behaviors: Mapping[str, tuple[RunStatus, Any]] | None = None,
    right_behaviors: Mapping[str, tuple[RunStatus, Any]] | None = None,
) -> SyntheticComparisonDecision:
    """Compare two independently retained records of the same synthetic task.

    This narrowly qualified path explicitly excludes provider, runtime,
    latency, cost, general capability, and external-result comparisons.
    """
    if left_record_id == right_record_id:
        return SyntheticComparisonDecision(False, ("two distinct records required",))
    try:
        left = verify_synthetic_replay(store, left_record_id, manifest, task_id,
                                       task_behaviors=left_behaviors)
        right = verify_synthetic_replay(store, right_record_id, manifest, task_id,
                                        task_behaviors=right_behaviors)
    except (ValueError, TypeError, RecursionError):
        return SyntheticComparisonDecision(False, ("pinned fixture replay did not qualify",))
    if not left.scoreable or not right.scoreable:
        return SyntheticComparisonDecision(False, ("non-scoreable outcome",), left, right)
    return SyntheticComparisonDecision(True, (), left, right)
