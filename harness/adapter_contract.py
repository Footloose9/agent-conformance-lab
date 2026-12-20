"""Provider-agnostic adapter protocol primitives.

This module defines data-only boundaries. It performs no network access, process
execution, credential lookup, model loading, or benchmark scoring.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol, Sequence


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


def validate_descriptor(descriptor: AdapterDescriptor) -> list[str]:
    errors: list[str] = []
    for name in ("adapter_id", "adapter_revision", "transport_family"):
        if not getattr(descriptor, name).strip():
            errors.append(f"{name} must be nonempty")
    if any(not item.strip() for item in descriptor.capabilities):
        errors.append("capabilities cannot contain empty labels")
    return errors


def validate_request(request: RunRequest) -> list[str]:
    errors: list[str] = []
    if not request.run_id.strip():
        errors.append("run_id must be nonempty")
    if not isinstance(request.manifest, Mapping):
        errors.append("manifest must be a mapping")
    if not isinstance(request.task, Mapping):
        errors.append("task must be a mapping")
    if request.timeout_seconds is not None and request.timeout_seconds <= 0:
        errors.append("timeout_seconds must be positive or null")
    return errors
