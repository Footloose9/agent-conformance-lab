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

    if errors:
        return errors

    value = context.as_mapping()
    try:
        # Refuse non-finite values, cycles, and unsupported JSON objects.
        json.dumps(value, allow_nan=False, sort_keys=True)
    except (TypeError, ValueError, RecursionError):
        return ["comparison context must be finite JSON-serializable data"]

    def string_keys(node: Any) -> bool:
        if isinstance(node, Mapping):
            return all(isinstance(key, str) and string_keys(item)
                       for key, item in node.items())
        if isinstance(node, (list, tuple)):
            return all(string_keys(item) for item in node)
        return True

    try:
        if not string_keys(value):
            return ["comparison context object keys must be strings"]
        secret_paths = find_secret_paths(value)
    except RecursionError:
        return ["comparison context nesting exceeds validation limits"]
    if secret_paths:
        errors.append(
            "credential-like comparison fields are not permitted: "
            + ", ".join(secret_paths)
        )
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

    if reasons:
        return ComparisonDecision(False, tuple(reasons), _COMPARISON_FIELDS)

    if not left.subject:
        reasons.append("left result has no subject identity")
    if not right.subject:
        reasons.append("right result has no subject identity")

    left_values = left_context.as_mapping()
    right_values = right_context.as_mapping()
    for field_name in _COMPARISON_FIELDS:
        # Python equality conflates booleans and numbers. Compare canonical
        # JSON representations rather than Python's coercive equality.
        if json.dumps(left_values[field_name], sort_keys=True, allow_nan=False) != json.dumps(
            right_values[field_name], sort_keys=True, allow_nan=False
        ):
            reasons.append(f"{field_name} mismatch")

    return ComparisonDecision(
        comparable=not reasons,
        reasons=tuple(reasons),
        compared_fields=_COMPARISON_FIELDS,
    )
