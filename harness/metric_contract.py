"""Provider-neutral metric observations with explicit units and missingness.

Legacy numeric metrics remain valid. Typed observations add a unit and an
explicit observed, missing, or not-applicable status without inventing zeros.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Any, Mapping


METRIC_STATUSES = ("observed", "missing", "not-applicable")
_TYPED_FIELDS = frozenset(("value", "unit", "status", "notes"))


@dataclass(frozen=True)
class MetricObservation:
    """One metric value or an explicit non-measurement."""

    value: Real | None
    unit: str | None = None
    status: str = "observed"
    notes: str | None = None

    def as_mapping(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "value": self.value,
            "status": self.status,
        }
        if self.unit is not None:
            result["unit"] = self.unit
        if self.notes is not None:
            result["notes"] = self.notes
        return result


def _finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, Real):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def validate_metric_observation(value: Any, path: str = "metric") -> list[str]:
    if isinstance(value, MetricObservation):
        value = value.as_mapping()
    if not isinstance(value, Mapping):
        return [f"{path} must be a numeric value or typed observation"]

    unknown = sorted(set(value) - _TYPED_FIELDS)
    errors = [f"{path} has unsupported fields: {', '.join(unknown)}"] if unknown else []

    if "value" not in value:
        errors.append(f"{path}.value is required")
    metric_value = value.get("value")
    status = value.get("status", "observed")
    if status not in METRIC_STATUSES:
        errors.append(f"{path}.status is unsupported")
    if status == "observed":
        if not _finite_number(metric_value):
            errors.append(f"{path}.value must be finite when status is observed")
    elif metric_value is not None:
        errors.append(f"{path}.value must be null when status is {status}")

    if "unit" in value and (
        not isinstance(value["unit"], str) or not value["unit"].strip()
    ):
        errors.append(f"{path}.unit must be a nonempty string when supplied")
    if "notes" in value and not isinstance(value["notes"], str):
        errors.append(f"{path}.notes must be a string when supplied")
    return errors


def validate_metric_mapping(
    value: Any,
    path: str = "metrics",
    *,
    allow_nonfinite_legacy: bool = False,
) -> list[str]:
    if not isinstance(value, Mapping):
        return [f"{path} must be a mapping"]

    errors: list[str] = []
    for name, metric in value.items():
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{path} metric names must be nonempty strings")
            continue
        if isinstance(metric, MetricObservation):
            errors.extend(validate_metric_observation(metric, f"{path}.{name}"))
        elif isinstance(metric, Mapping):
            errors.extend(validate_metric_observation(metric, f"{path}.{name}"))
        elif not _finite_number(metric) and not allow_nonfinite_legacy:
            errors.append(f"{path}.{name} must be finite numeric or typed")
    return errors


def serialize_metric_mapping(
    value: Mapping[str, Any],
    *,
    allow_nonfinite_legacy: bool = False,
) -> dict[str, Any]:
    """Return JSON-ready metrics while preserving legacy numeric values."""
    errors = validate_metric_mapping(
        value, allow_nonfinite_legacy=allow_nonfinite_legacy
    )
    if errors:
        raise ValueError("; ".join(errors))

    serialized: dict[str, Any] = {}
    for name, metric in value.items():
        if isinstance(metric, MetricObservation):
            typed = metric.as_mapping()
        elif isinstance(metric, Mapping):
            typed = dict(metric)
        else:
            serialized[name] = metric
            continue

        normalized = {
            "value": typed["value"],
            "status": typed.get("status", "observed"),
        }
        for field in ("unit", "notes"):
            if field in typed:
                normalized[field] = typed[field]
        serialized[name] = normalized
    return serialized
