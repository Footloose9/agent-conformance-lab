"""Offline adapters used to qualify the neutral runner contract.

These adapters never contact a network, load a model, execute tools, or read
external files. Their behavior is intentionally synthetic and adversarial.
"""

from __future__ import annotations

from harness.adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
)


class SyntheticAdapterBase:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.descriptor = AdapterDescriptor(
            adapter_id="synthetic.adapter",
            adapter_revision="fixture-r1",
            transport_family="synthetic-fixture",
            capabilities=("contract-test",),
            execution_policy={"network": False, "filesystem": False},
        )

    def discover(self) -> AdapterDescriptor:
        self.calls.append("discover")
        return self.descriptor

    def prepare(self, request: RunRequest) -> None:
        self.calls.append("prepare")

    def collect(self, result: RunResult) -> RunResult:
        self.calls.append("collect")
        return result

    def close(self) -> None:
        self.calls.append("close")


class CompletedAdapter(SyntheticAdapterBase):
    def execute(self, request: RunRequest) -> RunResult:
        self.calls.append("execute")
        return RunResult(
            request.run_id,
            self.descriptor.adapter_id,
            self.descriptor.adapter_revision,
            RunStatus.COMPLETED,
        )


class RefusingAdapter(SyntheticAdapterBase):
    def execute(self, request: RunRequest) -> RunResult:
        self.calls.append("execute")
        return RunResult(
            request.run_id,
            self.descriptor.adapter_id,
            self.descriptor.adapter_revision,
            RunStatus.REFUSED,
            failures=({"kind": "synthetic_refusal"},),
        )


class TimedOutAdapter(SyntheticAdapterBase):
    def execute(self, request: RunRequest) -> RunResult:
        self.calls.append("execute")
        return RunResult(
            request.run_id,
            self.descriptor.adapter_id,
            self.descriptor.adapter_revision,
            RunStatus.TIMED_OUT,
            failures=({"kind": "synthetic_timeout"},),
        )


class MismatchedIdentityAdapter(SyntheticAdapterBase):
    def execute(self, request: RunRequest) -> RunResult:
        self.calls.append("execute")
        return RunResult(
            request.run_id + "-wrong",
            "different.adapter",
            "different-revision",
            RunStatus.COMPLETED,
        )


class ExceptionAdapter(SyntheticAdapterBase):
    def execute(self, request: RunRequest) -> RunResult:
        self.calls.append("execute")
        raise RuntimeError("credential=synthetic-secret endpoint=private")


class MalformedDescriptorAdapter(SyntheticAdapterBase):
    def discover(self) -> AdapterDescriptor:
        self.calls.append("discover")
        return AdapterDescriptor(
            adapter_id="synthetic.adapter",
            adapter_revision="fixture-r1",
            transport_family="synthetic-fixture",
            capabilities=None,  # type: ignore[arg-type]
        )


class CleanupFailureAdapter(CompletedAdapter):
    def close(self) -> None:
        self.calls.append("close")
        raise OSError("synthetic cleanup failure")


class CancellationAdapter(CompletedAdapter):
    pass
