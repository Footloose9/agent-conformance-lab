"""Generic provider-neutral benchmark execution and task evaluation.

The executor accepts any BenchmarkAdapter implementation. It creates one
bounded lifecycle per task, uses only the adapter's transient observation for
task-level evaluation, and never calculates an aggregate or ranking.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re
from typing import Any, Callable, Mapping

from .adapter_contract import BenchmarkAdapter, RunRequest, RunResult, RunStatus
from .benchmark_contract import (
    BenchmarkManifest,
    BenchmarkTask,
    EvaluationResult,
    exact_structure_metrics,
)
from .runner import run
from .provenance import find_secret_paths
from .result_store import AppendOnlyResultStore, result_snapshot


@dataclass(frozen=True)
class ExecutionBinding:
    """Content binding of what the harness requested, observed, and evaluated."""

    request_digest: str
    task_digest: str
    result_digest: str
    evaluation_digest: str
    observation_digest: str | None


@dataclass(frozen=True)
class BenchmarkExecution:
    task: BenchmarkTask
    result: RunResult
    evaluation: EvaluationResult
    binding: ExecutionBinding | None = None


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


def _digest(value: Any) -> str:
    """Finite, string-keyed JSON content identity, not a signature."""
    def string_keys(node: Any) -> bool:
        if isinstance(node, Mapping):
            return all(isinstance(key, str) and string_keys(item)
                       for key, item in node.items())
        if isinstance(node, (list, tuple)):
            return all(string_keys(item) for item in node)
        return True

    if not string_keys(value) or find_secret_paths(value):
        raise ValueError("execution evidence has non-string or credential-like fields")
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _request_for_task(manifest: BenchmarkManifest, task: BenchmarkTask) -> RunRequest:
    return RunRequest(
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
        task={"task_id": task.task_id, "task_revision": task.task_revision,
              "input": dict(task.input)},
        timeout_seconds=task.resource_limits.get("timeout_seconds"),
    )


def _input_digests(request: RunRequest, task: BenchmarkTask) -> tuple[str, str]:
    return _digest(asdict(request)), _digest(asdict(task))


def _manifest_task(manifest: BenchmarkManifest, task_id: str) -> BenchmarkTask:
    matches = [task for task in manifest.tasks if task.task_id == task_id]
    if len(matches) != 1:
        raise ValueError("expected task identity is absent or ambiguous")
    return matches[0]


def _bind_execution(request: RunRequest, task: BenchmarkTask, result: RunResult,
                    evaluation: EvaluationResult,
                    captured: tuple[str, str] | None) -> ExecutionBinding | None:
    try:
        if captured is None or _input_digests(request, task) != captured:
            return None
        if result.run_id != request.run_id:
            return None
        return ExecutionBinding(
            request_digest=captured[0],
            task_digest=captured[1],
            result_digest=_digest(result_snapshot(result)),
            evaluation_digest=_digest(asdict(evaluation)),
            observation_digest=(None if result.observation is None else
                                _digest(result.observation)),
        )
    except (TypeError, ValueError, RecursionError):
        # Retain the execution outcome; malformed/non-JSON evidence is unbound.
        return None


def append_execution_evidence(store: AppendOnlyResultStore,
                              manifest: BenchmarkManifest,
                              execution: BenchmarkExecution,
                              provenance: Mapping[str, Any], *,
                              recorded_at: str) -> str:
    """Persist the captured binding with the existing hash-linked result record.

    No raw task input or transient observation is copied into this metadata.
    This is a local content binding, not proof of authentic execution.
    """
    binding = execution.binding
    if binding is None:
        raise ValueError("execution has no captured content binding")
    task = _manifest_task(manifest, execution.task.task_id)
    request = _request_for_task(manifest, task)
    captured = _input_digests(request, task)
    if _digest(asdict(execution.task)) != captured[1]:
        raise ValueError("execution task differs from expected manifest")
    if _bind_execution(request, task, execution.result,
                       execution.evaluation, captured) != binding:
        raise ValueError("execution content differs from captured binding")
    if "execution_binding" in provenance:
        raise ValueError("execution_binding is reserved for captured evidence")
    metadata = {
        "revision": "content-v1",
        **asdict(binding),
        "evaluation": asdict(execution.evaluation),
    }
    return store.append(execution.result, {**provenance, "execution_binding": metadata},
                        recorded_at=recorded_at)


def verify_execution_evidence(store: AppendOnlyResultStore, expected_record_id: str,
                              manifest: BenchmarkManifest, task_id: str, *,
                              expected_provenance_fields: Mapping[str, Any] | None = None
                              ) -> Mapping[str, Any]:
    """Verify stored content against independently supplied record and task pins.

    A matching hash chain does not authenticate an adapter, provider, scorer,
    observation, execution environment, or the person who retained the pin.
    """
    task = _manifest_task(manifest, task_id)
    request = _request_for_task(manifest, task)
    request_digest, task_digest = _input_digests(request, task)
    records = list(store.read())  # Validate the entire existing chain.
    matches = [record for record in records if record["record_id"] == expected_record_id]
    if len(matches) != 1:
        raise ValueError("expected result record absent or ambiguous")
    record = matches[0]
    result = record["result"]
    for key, value in (expected_provenance_fields or {}).items():
        if key not in record["provenance"] or _digest(record["provenance"][key]) != _digest(value):
            raise ValueError("record provenance differs from independently supplied pin")
    binding = record["provenance"].get("execution_binding")
    if not isinstance(binding, Mapping) or binding.get("revision") != "content-v1":
        raise ValueError("record has no supported execution binding")
    evaluation = binding.get("evaluation")
    if not isinstance(evaluation, Mapping):
        raise ValueError("record has no evaluation")
    expected_evaluation = {
        "task_id": task.task_id,
        "task_revision": task.task_revision,
        "scorer_id": manifest.scorer_id,
        "scorer_revision": manifest.scorer_revision,
    }
    if any(evaluation.get(key) != value for key, value in expected_evaluation.items()):
        raise ValueError("evaluation identity differs from expected manifest")
    if (result.get("run_id") != request.run_id
            or binding.get("request_digest") != request_digest
            or binding.get("task_digest") != task_digest
            or binding.get("result_digest") != _digest(result)
            or binding.get("evaluation_digest") != _digest(evaluation)):
        raise ValueError("result, request, task or evaluation content differs from binding")
    observation_digest = binding.get("observation_digest")
    if observation_digest is not None and (not isinstance(observation_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", observation_digest) is None):
        raise ValueError("invalid observation digest")
    if (not isinstance(evaluation.get("scoreable"), bool)
            or not isinstance(evaluation.get("metrics"), Mapping)
            or any(not isinstance(name, str) or not name.strip()
                   or isinstance(value, bool) or not isinstance(value, (int, float))
                   or (isinstance(value, float) and not math.isfinite(value))
                   for name, value in evaluation.get("metrics", {}).items())
            or (evaluation["scoreable"] and
                (not evaluation["metrics"]
                 or result.get("status") != RunStatus.COMPLETED.value
                 or task.expected_status is not None))
            or (not evaluation["scoreable"] and evaluation["metrics"])):
        raise ValueError("evaluation scoreability does not match result or task")
    return {
        "record_id": expected_record_id,
        "content_binding_verified": True,
        "execution_authenticity_verified": False,
        "comparable": False,
        "observation_digest": observation_digest,
        "binding_digests": {key: binding.get(key) for key in (
            "request_digest", "task_digest", "result_digest",
            "evaluation_digest", "observation_digest",
        )},
    }


def execute_manifest(
    manifest: BenchmarkManifest,
    adapter_factory: Callable[[], BenchmarkAdapter],
    evaluator: Callable[[BenchmarkManifest, BenchmarkTask, RunResult], EvaluationResult]
    = evaluate_task,
) -> tuple[BenchmarkExecution, ...]:
    """Run all tasks through a replaceable adapter factory and evaluator.

    The factory is invoked once per task so adapter-owned state cannot silently
    leak between task executions. The default evaluator preserves the original
    generic behavior; a bounded fixture may supply a deterministic projection
    without changing the neutral result or binding schemas.
    """

    executions: list[BenchmarkExecution] = []
    for task in manifest.tasks:
        adapter = adapter_factory()
        request = _request_for_task(manifest, task)
        try:
            captured = _input_digests(request, task)
        except (TypeError, ValueError, RecursionError):
            captured = None
        result = run(adapter, request)
        evaluation = evaluator(manifest, task, result)
        executions.append(
            BenchmarkExecution(
                task=task,
                result=result,
                evaluation=evaluation,
                binding=_bind_execution(request, task, result, evaluation, captured),
            )
        )
    return tuple(executions)
