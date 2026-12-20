"""Provider-neutral extension fixture for contract qualification.

This fixture intentionally uses an unregistered transport and future capability
label. It exists to prove that the core accepts declared extensions without a
provider registry, protocol allowlist, or vendor-specific branch.
"""

from __future__ import annotations

from typing import Any, Mapping

from ..adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
)


class NeutralExtensionAdapter:
    """Small offline adapter fixture with no named provider dependency."""

    def __init__(
        self,
        *,
        adapter_id: str = "example.neutral-extension",
        transport_family: str = "unregistered-transport",
        capability: str = "future-capability",
    ) -> None:
        self._descriptor = AdapterDescriptor(
            adapter_id=adapter_id,
            adapter_revision="fixture-r1",
            transport_family=transport_family,
            capabilities=(capability,),
            request_contract="mapping task input",
            response_contract="mapping observation",
            execution_policy={"network": False, "filesystem": False},
            provenance={
                "source": "agent-conformance-lab",
                "source_revision": "fixture-r1",
                "maintenance_status": "test-fixture",
            },
            replacement={"offline": "same-fixture"},
        )
        self.calls: list[str] = []

    def discover(self) -> AdapterDescriptor:
        self.calls.append("discover")
        return self._descriptor

    def prepare(self, request: RunRequest) -> None:
        self.calls.append("prepare")

    def execute(self, request: RunRequest) -> RunResult:
        self.calls.append("execute")
        task_input = request.task.get("input")
        if not isinstance(task_input, Mapping):
            return RunResult(
                request.run_id,
                self._descriptor.adapter_id,
                self._descriptor.adapter_revision,
                RunStatus.INVALIDATED,
                failures=({"kind": "invalid_fixture_input"},),
            )
        return RunResult(
            request.run_id,
            self._descriptor.adapter_id,
            self._descriptor.adapter_revision,
            RunStatus.COMPLETED,
            subject={"declared_subject": "neutral-fixture"},
            observation=dict(task_input),
        )

    def collect(self, result: RunResult) -> RunResult:
        self.calls.append("collect")
        return result

    def close(self) -> None:
        self.calls.append("close")
