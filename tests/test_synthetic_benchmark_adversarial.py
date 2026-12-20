from __future__ import annotations

import unittest

from harness.benchmark_contract import validate_manifest_mapping


def manifest(task: dict[str, object]) -> dict[str, object]:
    return {
        "benchmark_id": "b",
        "benchmark_revision": "r1",
        "modality": "structured",
        "scoring": {"scorer_id": "s", "scorer_revision": "r1"},
        "tasks": [task],
    }


class SyntheticBenchmarkAdversarialTests(unittest.TestCase):
    def base_task(self) -> dict[str, object]:
        return {
            "task_id": "task-1",
            "task_revision": "r1",
            "input": {"value": "x"},
            "expected_output": {"answer": "x"},
            "resource_limits": {"timeout_seconds": 1},
        }

    def assert_invalid(self, value: dict[str, object]) -> None:
        self.assertTrue(validate_manifest_mapping(value))

    def test_unsupported_expected_status_is_rejected(self) -> None:
        task = self.base_task()
        task.pop("expected_output")
        task["expected_status"] = "made-up"
        self.assert_invalid(manifest(task))

    def test_output_and_status_are_mutually_exclusive(self) -> None:
        task = self.base_task()
        task["expected_status"] = "refused"
        self.assert_invalid(manifest(task))

    def test_missing_expectation_is_rejected(self) -> None:
        task = self.base_task()
        task.pop("expected_output")
        self.assert_invalid(manifest(task))

    def test_malformed_timeout_is_rejected(self) -> None:
        task = self.base_task()
        task["resource_limits"] = {"timeout_seconds": "fast"}
        self.assert_invalid(manifest(task))

    def test_credential_like_input_is_rejected(self) -> None:
        task = self.base_task()
        task["input"] = {"apiKey": "secret"}
        self.assert_invalid(manifest(task))

    def test_duplicate_task_ids_are_rejected(self) -> None:
        first = self.base_task()
        value = manifest(first)
        value["tasks"] = [first, dict(first)]
        self.assert_invalid(value)


if __name__ == "__main__":
    unittest.main()
