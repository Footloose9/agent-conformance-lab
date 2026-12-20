"""Neutral benchmark-task and evaluation primitives.

The contract defines task identity and named metrics without selecting a model,
provider, runtime, transport, or universal aggregate score.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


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

    expected_status = value.get("expected_status")
    if expected_status is not None:
        errors.extend(_required_string(expected_status, "expected_status"))

    if not isinstance(value.get("resource_limits", {}), Mapping):
        errors.append("resource_limits must be an object")

    if "expected_output" not in value and expected_status is None:
        errors.append("task must declare expected_output or expected_status")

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
        for index, task in enumerate(tasks):
            errors.extend(
                f"tasks[{index}].{error}"
                for error in validate_task_mapping(task)
            )

    return errors


def exact_structure_metrics(expected: Any, observed: Any) -> dict[str, float]:
    return {"exact_structure_match": 1.0 if expected == observed else 0.0}
