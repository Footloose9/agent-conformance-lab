from __future__ import annotations

import unittest

from harness.adapter_contract import RunRequest, RunStatus
from harness.runner import run
from harness.synthetic_adapters import (
    CancellationAdapter,
    ExceptionAdapter,
    RefusingAdapter,
)
from harness.synthetic_qualification import qualify_all, qualify_case, synthetic_cases


class SyntheticQualificationTests(unittest.TestCase):
    def test_all_offline_cases_qualify(self) -> None:
        outcomes = qualify_all()

        self.assertEqual(len(outcomes), 8)
        self.assertTrue(all(outcome.passed for outcome in outcomes))
        self.assertEqual(
            {outcome.observed_status for outcome in outcomes},
            {
                RunStatus.COMPLETED,
                RunStatus.REFUSED,
                RunStatus.TIMED_OUT,
                RunStatus.INVALIDATED,
                RunStatus.FAILED,
                RunStatus.CANCELLED,
            },
        )

    def test_case_catalog_has_no_network_or_vendor_dependency(self) -> None:
        for case in synthetic_cases():
            adapter = case.adapter_factory()
            self.assertEqual(adapter.descriptor.transport_family, "synthetic-fixture")
            self.assertFalse(adapter.descriptor.execution_policy["network"])

    def test_refusal_is_preserved(self) -> None:
        result = run(
            RefusingAdapter(),
            RunRequest("run-refused", {"model": {}}, {"task": {}}),
        )

        self.assertEqual(result.status, RunStatus.REFUSED)
        self.assertNotIn("score", result.metrics)

    def test_exception_detail_is_not_returned(self) -> None:
        result = run(
            ExceptionAdapter(),
            RunRequest("run-exception", {"model": {}}, {"task": {}}),
        )

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertNotIn("synthetic-secret", str(result.failures))
        self.assertNotIn("private", str(result.failures))

    def test_cancellation_does_not_execute(self) -> None:
        adapter = CancellationAdapter()
        result = run(
            adapter,
            RunRequest(
                "run-cancelled",
                {"model": {}},
                {"task": {}},
                cancellation_requested=True,
            ),
        )

        self.assertEqual(result.status, RunStatus.CANCELLED)
        self.assertEqual(adapter.calls, ["discover", "close"])


if __name__ == "__main__":
    unittest.main()
