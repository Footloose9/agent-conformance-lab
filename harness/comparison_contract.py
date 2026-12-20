"""Provider-neutral compatibility checks for direct result comparison.

This module decides whether two observations have aligned comparison context. It
does not calculate scores, averages, ranks, winners, or universal metrics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any, Mapping

from .adapter_contract import RunResult, validate_result
from .provenance import find_secret_paths


@dataclass(frozen=True)
class ComparisonContext:
    """The declared conditions that must match for direct comparison."""

    benchmark_id: str
    benchmark_revision: str
    task_id: str
    task_revision: str
    modality: str
    scorer_id: str
    scorer_revision: str
    prompt_settings: Mapping[str, Any] = field(default_factory=dict)
    generation_settings: Mapping[str, Any] = field(default_factory=dict)
    tool_policy: Mapping[str, Any] = field(default_factory=dict)
    adapter_behavior: Mapping[str, Any] = field(default_factory=dict)
    execution_environment: Mapping[str, Any] = field(default_factory=dict)
    aggregation_policy: Mapping[str, Any] = field(default_factory=dict)

    def as_mapping(self) -> dict[str, Any]:
        return {
            "benchmark_id": self.benchmark_id,
            "benchmark_revision": self.benchmark_revision,
            "task_id": self.task_id,
            "task_revision": self.task_revision,
            "modality": self.modality,
            "scorer_id": self.scorer_id,
            "scorer_revision": self.scorer_revision,
            "prompt_settings": dict(self.prompt_settings),
            "generation_settings": dict(self.generation_settings),
            "tool_policy": dict(self.tool_policy),
            "adapter_behavior": dict(self.adapter_behavior),
            "execution_environment": dict(self.execution_environment),
            "aggregation_policy": dict(self.aggregation_policy),
        }


@dataclass(frozen=True)
class ComparisonDecision:
    comparable: bool
    reasons: tuple[str, ...] = ()
    compared_fields: tuple[str, ...] = ()


_COMPARISON_FIELDS = (
    "benchmark_id",
    "benchmark_revision",
    "task_id",
    "task_revision",
    "modality",
    "scorer_id",
    "scorer_revision",
    "prompt_settings",
    "generation_settings",
    "tool_policy",
    "adapter_behavior",
    "execution_environment",
    "aggregation_policy",
)


def validate_context(context: ComparisonContext) -> list[str]:
    if not isinstance(context, ComparisonContext):
        return ["context must be a ComparisonContext"]

    errors: list[str] = []
    for name in (
        "benchmark_id",
        "benchmark_revision",
        "task_id",
        "task_revision",
        "modality",
        "scorer_id",
        "scorer_revision",
    ):
        value = getattr(context, name)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{name} must be a nonempty string")

    for name in _COMPARISON_FIELDS[7:]:
        value = getattr(context, name)
        if not isinstance(value, Mapping):
            errors.append(f"{name} must be a mapping")

    value = context.as_mapping()
    secret_paths = find_secret_paths(value)
    if secret_paths:
        errors.append(
            "credential-like comparison fields are not permitted: "
            + ", ".join(secret_paths)
        )
    try:
        json.dumps(value)
    except (TypeError, ValueError):
        errors.append("comparison context must be JSON-serializable")

    return errors


def compare_results(
    left: RunResult,
    right: RunResult,
    left_context: ComparisonContext,
    right_context: ComparisonContext,
) -> ComparisonDecision:
    """Return compatibility only; never produce a score or ranking."""

    reasons: list[str] = []
    for label, value in (
        ("left_result", left),
        ("right_result", right),
    ):
        errors = validate_result(value)
        reasons.extend(f"{label}:{error}" for error in errors)

    for label, value in (
        ("left_context", left_context),
        ("right_context", right_context),
    ):
        errors = validate_context(value)
        reasons.extend(f"{label}:{error}" for error in errors)

    if not isinstance(left, RunResult) or not isinstance(right, RunResult):
        return ComparisonDecision(False, tuple(reasons), _COMPARISON_FIELDS)
    if not isinstance(left_context, ComparisonContext) or not isinstance(
        right_context, ComparisonContext
    ):
        return ComparisonDecision(False, tuple(reasons), _COMPARISON_FIELDS)

    if not left.subject:
        reasons.append("left result has no subject identity")
    if not right.subject:
        reasons.append("right result has no subject identity")

    left_values = left_context.as_mapping()
    right_values = right_context.as_mapping()
    for field_name in _COMPARISON_FIELDS:
        if left_values[field_name] != right_values[field_name]:
            reasons.append(f"{field_name} mismatch")

    return ComparisonDecision(
        comparable=not reasons,
        reasons=tuple(reasons),
        compared_fields=_COMPARISON_FIELDS,
    )
