"""Neutral benchmark-task and evaluation primitives.

The contract defines task identity and named metrics without selecting a model,
provider, runtime, transport, or universal aggregate score.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from numbers import Real
from typing import Any, Mapping

from .adapter_contract import RunStatus
from .provenance import find_secret_paths


@dataclass(frozen=True)
class BenchmarkTask:
    task_id: str
    task_revision: str
    input: Mapping[str, Any]
    expected_output: Any = None
    expected_status: str | None = None
    resource_limits: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BenchmarkManifest:
    benchmark_id: str
    benchmark_revision: str
    modality: str
    scorer_id: str
    scorer_revision: str
    tasks: tuple[BenchmarkTask, ...]


@dataclass(frozen=True)
class EvaluationResult:
    task_id: str
    task_revision: str
    scorer_id: str
    scorer_revision: str
    scoreable: bool
    metrics: Mapping[str, float] = field(default_factory=dict)
    reason: str | None = None


def _required_string(value: Any, name: str) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        return [f"{name} must be a nonempty string"]
    return []


def validate_task_mapping(value: Any) -> list[str]:
    if not isinstance(value, Mapping):
        return ["task must be an object"]

    errors: list[str] = []
    for name in ("task_id", "task_revision"):
        errors.extend(_required_string(value.get(name), name))

    if not isinstance(value.get("input"), Mapping):
        errors.append("input must be an object")

    has_output = "expected_output" in value
    has_status = "expected_status" in value
    if has_output == has_status:
        errors.append("task must declare exactly one of expected_output or expected_status")

    if has_status:
        expected_status = value.get("expected_status")
        errors.extend(_required_string(expected_status, "expected_status"))
        if expected_status not in {item.value for item in RunStatus}:
            errors.append("expected_status must be a supported RunStatus value")

    resource_limits = value.get("resource_limits", {})
    if not isinstance(resource_limits, Mapping):
        errors.append("resource_limits must be an object")
    else:
        timeout = resource_limits.get("timeout_seconds")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, Real)
            or timeout <= 0
        ):
            errors.append("resource_limits.timeout_seconds must be positive or null")

    secret_paths = find_secret_paths(value)
    if secret_paths:
        errors.append(
            "credential-like fields are not permitted: " + ", ".join(secret_paths)
        )

    return errors


def validate_manifest_mapping(value: Any) -> list[str]:
    if not isinstance(value, Mapping):
        return ["benchmark manifest must be an object"]

    errors: list[str] = []
    for name in ("benchmark_id", "benchmark_revision", "modality"):
        errors.extend(_required_string(value.get(name), name))

    scoring = value.get("scoring")
    if not isinstance(scoring, Mapping):
        errors.append("scoring must be an object")
    else:
        errors.extend(_required_string(scoring.get("scorer_id"), "scorer_id"))
        errors.extend(_required_string(scoring.get("scorer_revision"), "scorer_revision"))

    tasks = value.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("tasks must be a nonempty array")
    else:
        seen_ids: set[str] = set()
        for index, task in enumerate(tasks):
            errors.extend(
                f"tasks[{index}].{error}"
                for error in validate_task_mapping(task)
            )
            if isinstance(task, Mapping) and isinstance(task.get("task_id"), str):
                task_id = task["task_id"]
                if task_id in seen_ids:
                    errors.append(f"tasks[{index}].task_id is duplicated: {task_id}")
                seen_ids.add(task_id)

    manifest_secret_paths = find_secret_paths(value)
    if manifest_secret_paths:
        errors.append(
            "credential-like fields are not permitted: "
            + ", ".join(manifest_secret_paths)
        )

    return errors


def exact_structure_metrics(expected: Any, observed: Any) -> dict[str, float]:
    return {"exact_structure_match": 1.0 if expected == observed else 0.0}
