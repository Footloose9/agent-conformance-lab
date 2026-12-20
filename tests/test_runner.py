from __future__ import annotations

import unittest

from harness.adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
)
from harness.runner import run


class FakeAdapter:
    def __init__(
        self,
        result: RunResult | None = None,
        *,
        execute_error: Exception | None = None,
        close_error: Exception | None = None,
    ) -> None:
        self.calls: list[str] = []
        self.result = result
        self.execute_error = execute_error
        self.close_error = close_error
        self.descriptor = AdapterDescriptor(
            adapter_id="test.adapter",
            adapter_revision="r1",
            transport_family="future-test-transport",
        )

    def discover(self) -> AdapterDescriptor:
        self.calls.append("discover")
        return self.descriptor

    def prepare(self, request: RunRequest) -> None:
        self.calls.append("prepare")

    def execute(self, request: RunRequest) -> RunResult:
        self.calls.append("execute")
        if self.execute_error is not None:
            raise self.execute_error
        return self.result or RunResult(
            run_id=request.run_id,
            adapter_id=self.descriptor.adapter_id,
            adapter_revision=self.descriptor.adapter_revision,
            status=RunStatus.COMPLETED,
        )

    def collect(self, result: RunResult) -> RunResult:
        self.calls.append("collect")
        return result

    def close(self) -> None:
        self.calls.append("close")
        if self.close_error is not None:
            raise self.close_error


def request(run_id: str = "run-1", **kwargs: object) -> RunRequest:
    return RunRequest(
        run_id=run_id,
        manifest={"model": {"model_id": "m", "revision": "r"}},
        task={"task_id": "t"},
        **kwargs,
    )


class RunnerTests(unittest.TestCase):
    def test_successful_lifecycle_is_neutral(self) -> None:
        adapter = FakeAdapter()
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.COMPLETED)
        self.assertEqual(adapter.calls, ["discover", "prepare", "execute", "collect", "close"])
        self.assertEqual(result.metrics, {})

    def test_cancellation_skips_prepare_and_execute(self) -> None:
        adapter = FakeAdapter()
        result = run(adapter, request(cancellation_requested=True))

        self.assertEqual(result.status, RunStatus.CANCELLED)
        self.assertEqual(adapter.calls, ["discover", "close"])

    def test_invalid_request_is_invalidated(self) -> None:
        adapter = FakeAdapter()
        result = run(adapter, request(run_id=""))

        self.assertEqual(result.status, RunStatus.INVALIDATED)
        self.assertEqual(adapter.calls, ["discover", "close"])
        self.assertEqual(result.failures[0]["kind"], "invalid_request")

    def test_execute_exception_is_failed_and_closes(self) -> None:
        adapter = FakeAdapter(execute_error=RuntimeError("private detail"))
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(adapter.calls, ["discover", "prepare", "execute", "close"])
        self.assertEqual(result.failures[0]["kind"], "adapter_exception")
        self.assertNotIn("private detail", str(result.failures))

    def test_identity_mismatch_is_invalidated(self) -> None:
        adapter = FakeAdapter(
            result=RunResult(
                run_id="other-run",
                adapter_id="wrong.adapter",
                adapter_revision="wrong",
                status=RunStatus.COMPLETED,
            )
        )
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.INVALIDATED)
        self.assertEqual(adapter.calls, ["discover", "prepare", "execute", "close"])
        self.assertEqual(result.failures[0]["kind"], "contract_violation")

    def test_close_failure_is_not_hidden(self) -> None:
        adapter = FakeAdapter(close_error=OSError("cleanup detail"))
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(adapter.calls, ["discover", "prepare", "execute", "collect", "close"])
        self.assertEqual(result.failures[-1]["phase"], "close")
        self.assertNotIn("cleanup detail", str(result.failures))


if __name__ == "__main__":
    unittest.main()
