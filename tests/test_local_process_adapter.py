from __future__ import annotations

import json
import sys
import time
import unittest

from harness.adapter_contract import RunRequest, RunStatus
from harness.local_process_adapter import LocalProcessAdapter, LocalProcessConfig
from harness.runner import run


def request(*, timeout_seconds: float | None = None, task: dict[str, object] | None = None) -> RunRequest:
    return RunRequest(
        run_id="run-1",
        manifest={"benchmark_id": "b", "benchmark_revision": "r1"},
        task=task or {"task_id": "t", "input": {"value": "x"}},
        timeout_seconds=timeout_seconds,
    )


def python_command(source: str) -> tuple[str, ...]:
    return (sys.executable, "-c", source)


class LocalProcessAdapterTests(unittest.TestCase):
    def adapter(
        self,
        source: str,
        *,
        allow_execution: bool = True,
        **kwargs: object,
    ) -> LocalProcessAdapter:
        return LocalProcessAdapter(
            LocalProcessConfig(
                command=python_command(source),
                allow_execution=allow_execution,
                **kwargs,
            )
        )

    def test_execution_is_disabled_by_default(self) -> None:
        adapter = self.adapter("raise SystemExit(99)", allow_execution=False)
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "execution_disabled")

    def test_success_is_structural_and_raw_output_is_not_retained(self) -> None:
        adapter = self.adapter(
            "import json; json.load(__import__('sys').stdin); print(json.dumps({'answer': 'ok'}))",
            subject={"model_id": "fixture-model", "model_revision": "r1"},
        )
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.COMPLETED)
        self.assertEqual(result.subject["model_id"], "fixture-model")
        self.assertEqual(result.observation, {"answer": "ok"})
        self.assertTrue(result.output_reference.startswith("sha256:"))
        self.assertIn("stdout_sha256", result.receipts)
        self.assertNotIn("answer", str(result.receipts))
        self.assertNotIn("answer", str(result.failures))

    def test_process_can_declare_refusal_status(self) -> None:
        adapter = self.adapter(
            "import json; print(json.dumps({'status': 'refused', 'reason': 'policy'}))"
        )
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.REFUSED)

    def test_nonzero_exit_is_failed_without_stderr_disclosure(self) -> None:
        adapter = self.adapter(
            "import sys; print('private diagnostic', file=sys.stderr); sys.exit(7)"
        )
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "process_exit")
        self.assertNotIn("private diagnostic", str(result.failures))
        self.assertNotIn("private diagnostic", str(result.receipts))

    def test_timeout_kills_direct_child_and_preserves_status(self) -> None:
        adapter = self.adapter("import time; time.sleep(10)")
        started = time.monotonic()
        result = run(adapter, request(timeout_seconds=0.05))
        elapsed = time.monotonic() - started

        self.assertEqual(result.status, RunStatus.TIMED_OUT)
        self.assertLess(elapsed, 3.0)
        self.assertIsNotNone(result.receipts["stdout_sha256"])

    def test_malformed_stdout_is_failed_without_raw_output(self) -> None:
        adapter = self.adapter("print('not-json')")
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "malformed_output")
        self.assertNotIn("not-json", str(result.failures))

    def test_unsupported_declared_status_is_failed(self) -> None:
        adapter = self.adapter("import json; print(json.dumps({'status': 'invented'}))")
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "unsupported_output_status")

    def test_output_limit_is_enforced(self) -> None:
        adapter = self.adapter(
            "print('x' * 128)",
            max_stdout_bytes=16,
        )
        result = run(adapter, request())

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "stdout_limit_exceeded")

    def test_credential_like_environment_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.adapter("print('{}')", environment={"API_KEY": "not-used"})

    def test_credential_like_request_is_rejected_before_spawn(self) -> None:
        adapter = self.adapter("raise SystemExit(99)")
        result = run(
            adapter,
            request(task={"task_id": "t", "input": {"apiKey": "not-used"}}),
        )

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "adapter_exception")
        self.assertEqual(result.failures[0]["phase"], "prepare")

    def test_malformed_policy_types_are_rejected_at_construction(self) -> None:
        for kwargs in (
            {"timeout_seconds": "fast"},
            {"max_stdout_bytes": 0},
            {"max_stderr_bytes": True},
            {"allow_execution": "yes"},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    self.adapter("print('{}')", **kwargs)

    def test_direct_invalid_timeout_is_invalidated(self) -> None:
        adapter = self.adapter("print('{}')")
        prepared = request(timeout_seconds=1)
        adapter.prepare(prepared)

        result = adapter.execute(request(timeout_seconds=0))

        self.assertEqual(result.status, RunStatus.INVALIDATED)
        self.assertEqual(result.failures[0]["kind"], "invalid_timeout")


if __name__ == "__main__":
    unittest.main()
