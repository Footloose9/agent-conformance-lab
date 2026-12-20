"""Provider-agnostic adapter protocol primitives.

This module defines data-only boundaries. It performs no network access, process
execution, credential lookup, model loading, or benchmark scoring.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from numbers import Real
from typing import Any, Mapping, Protocol

from .provenance import find_secret_paths


class RunStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    REFUSED = "refused"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"
    INVALIDATED = "invalidated"


@dataclass(frozen=True)
class AdapterDescriptor:
    adapter_id: str
    adapter_revision: str
    transport_family: str
    capabilities: tuple[str, ...] = ()
    request_contract: str = ""
    response_contract: str = ""
    execution_policy: Mapping[str, Any] = field(default_factory=dict)
    provenance: Mapping[str, Any] = field(default_factory=dict)
    replacement: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RunRequest:
    run_id: str
    manifest: Mapping[str, Any]
    task: Mapping[str, Any]
    timeout_seconds: float | None = None
    cancellation_requested: bool = False


@dataclass(frozen=True)
class RunResult:
    run_id: str
    adapter_id: str
    adapter_revision: str
    status: RunStatus
    subject: Mapping[str, Any] = field(default_factory=dict)
    # In-memory scorer input only. Result stores intentionally omit it.
    observation: Any = field(default=None, repr=False, compare=False)
    metrics: Mapping[str, float] = field(default_factory=dict)
    failures: tuple[Mapping[str, Any], ...] = ()
    receipts: Mapping[str, Any] = field(default_factory=dict)
    output_reference: str | None = None


class BenchmarkAdapter(Protocol):
    def discover(self) -> AdapterDescriptor:
        ...

    def prepare(self, request: RunRequest) -> None:
        ...

    def execute(self, request: RunRequest) -> RunResult:
        ...

    def collect(self, result: RunResult) -> RunResult:
        ...

    def close(self) -> None:
        ...


def _nonempty_string(value: Any, field_name: str) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        return [f"{field_name} must be a nonempty string"]
    return []


def validate_descriptor(descriptor: AdapterDescriptor) -> list[str]:
    if not isinstance(descriptor, AdapterDescriptor):
        return ["descriptor must be an AdapterDescriptor"]

    errors: list[str] = []
    for name in ("adapter_id", "adapter_revision", "transport_family"):
        errors.extend(_nonempty_string(getattr(descriptor, name, None), name))

    capabilities = descriptor.capabilities
    if not isinstance(capabilities, (tuple, list)):
        errors.append("capabilities must be a sequence")
    else:
        for index, item in enumerate(capabilities):
            errors.extend(_nonempty_string(item, f"capabilities[{index}]"))

    for name in ("execution_policy", "provenance", "replacement"):
        if not isinstance(getattr(descriptor, name, None), Mapping):
            errors.append(f"{name} must be a mapping")

    return errors


def validate_request(request: RunRequest) -> list[str]:
    if not isinstance(request, RunRequest):
        return ["request must be a RunRequest"]

    errors: list[str] = []
    errors.extend(_nonempty_string(request.run_id, "run_id"))
    if not isinstance(request.manifest, Mapping):
        errors.append("manifest must be a mapping")
    if not isinstance(request.task, Mapping):
        errors.append("task must be a mapping")
    if request.timeout_seconds is not None:
        if isinstance(request.timeout_seconds, bool) or not isinstance(
            request.timeout_seconds, Real
        ):
            errors.append("timeout_seconds must be a number or null")
        elif request.timeout_seconds <= 0:
            errors.append("timeout_seconds must be positive or null")
    if not isinstance(request.cancellation_requested, bool):
        errors.append("cancellation_requested must be boolean")
    return errors


def validate_result_mapping(value: Any) -> list[str]:
    if not isinstance(value, Mapping):
        return ["result must be a mapping"]

    errors: list[str] = []
    for name in ("run_id", "adapter_id", "adapter_revision"):
        errors.extend(_nonempty_string(value.get(name), name))

    status = value.get("status")
    if not isinstance(status, str) or status not in {item.value for item in RunStatus}:
        errors.append("status must be a supported RunStatus value")

    subject = value.get("subject", {})
    if not isinstance(subject, Mapping):
        errors.append("subject must be a mapping")
    else:
        secret_paths = find_secret_paths(subject, "subject")
        if secret_paths:
            errors.append(
                "credential-like subject fields are not permitted: "
                + ", ".join(secret_paths)
            )

    metrics = value.get("metrics", {})
    if not isinstance(metrics, Mapping):
        errors.append("metrics must be a mapping")
    else:
        for key, metric in metrics.items():
            errors.extend(_nonempty_string(key, "metric name"))
            if isinstance(metric, bool) or not isinstance(metric, Real):
                errors.append(f"metric {key!r} must be numeric")

    failures = value.get("failures", ())
    if not isinstance(failures, (tuple, list)) or any(
        not isinstance(item, Mapping) for item in failures
    ):
        errors.append("failures must be a sequence of mappings")

    receipts = value.get("receipts", {})
    if not isinstance(receipts, Mapping):
        errors.append("receipts must be a mapping")

    output_reference = value.get("output_reference")
    if output_reference is not None and not isinstance(output_reference, str):
        errors.append("output_reference must be a string or null")

    return errors


def validate_result(result: RunResult) -> list[str]:
    if not isinstance(result, RunResult):
        return ["result must be a RunResult"]

    return validate_result_mapping(
        {
            "run_id": result.run_id,
            "adapter_id": result.adapter_id,
            "adapter_revision": result.adapter_revision,
            "status": result.status.value if isinstance(result.status, RunStatus) else result.status,
            "subject": result.subject,
            "metrics": result.metrics,
            "failures": result.failures,
            "receipts": result.receipts,
            "output_reference": result.output_reference,
        }
    )
