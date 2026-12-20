from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
)
from harness.import_results import ResultImportError, import_payload
from harness.provenance import Provenance
from harness.result_store import AppendOnlyResultStore, ResultStoreError
from harness.runner import run


def provenance() -> Provenance:
    return Provenance(
        source="https://example.invalid/source",
        source_revision="r1",
        observed_at="2026-12-20T00:00:00Z",
        classification="adversarial-test",
    )


def payload(run_id: str = "run-1") -> dict[str, object]:
    return {
        "recorded_at": "2026-12-20T00:00:00Z",
        "result": {
            "run_id": run_id,
            "adapter_id": "adapter.test",
            "adapter_revision": "r1",
            "status": "completed",
            "metrics": {},
            "failures": [],
            "receipts": {},
        },
        "provenance": provenance().as_mapping(),
    }


class ValidAdapter:
    def __init__(self, descriptor: AdapterDescriptor | None = None) -> None:
        self.descriptor = descriptor or AdapterDescriptor("a", "r1", "test")
        self.closed = False

    def discover(self) -> AdapterDescriptor:
        return self.descriptor

    def prepare(self, request: RunRequest) -> None:
        pass

    def execute(self, request: RunRequest) -> RunResult:
        return RunResult(request.run_id, "a", "r1", RunStatus.COMPLETED)

    def collect(self, result: RunResult) -> RunResult:
        return result

    def close(self) -> None:
        self.closed = True


class AdversarialHardeningTests(unittest.TestCase):
    def test_malformed_descriptor_becomes_invalidated_result(self) -> None:
        adapter = ValidAdapter(
            AdapterDescriptor("a", "r1", "test", capabilities=None)  # type: ignore[arg-type]
        )

        result = run(adapter, RunRequest("run-1", {}, {}))

        self.assertEqual(result.status, RunStatus.INVALIDATED)
        self.assertTrue(adapter.closed)

    def test_malformed_request_becomes_invalidated_result(self) -> None:
        adapter = ValidAdapter()

        result = run(adapter, RunRequest(None, {}, {}))  # type: ignore[arg-type]

        self.assertEqual(result.status, RunStatus.INVALIDATED)
        self.assertTrue(adapter.closed)

    def test_result_secret_fields_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            result = RunResult(
                "run-1",
                "adapter.test",
                "r1",
                RunStatus.COMPLETED,
                receipts={"apiKey": "secret"},
            )

            with self.assertRaises(ResultStoreError):
                store.append(result, provenance(), recorded_at="t1")

    def test_import_empty_identity_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")

            with self.assertRaises(ResultImportError):
                import_payload(payload(""), store)

    def test_hash_chain_detects_deleted_first_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            store = AppendOnlyResultStore(path)
            store.append(
                RunResult("run-1", "a", "r1", RunStatus.COMPLETED),
                provenance(),
                recorded_at="t1",
            )
            store.append(
                RunResult("run-2", "a", "r1", RunStatus.COMPLETED),
                provenance(),
                recorded_at="t2",
            )

            lines = path.read_text(encoding="utf-8").splitlines()
            path.write_text(lines[1] + "\n", encoding="utf-8")

            with self.assertRaises(ResultStoreError):
                list(store.read())

    def test_hash_chain_detects_reordered_records(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            store = AppendOnlyResultStore(path)
            store.append(
                RunResult("run-1", "a", "r1", RunStatus.COMPLETED),
                provenance(),
                recorded_at="t1",
            )
            store.append(
                RunResult("run-2", "a", "r1", RunStatus.COMPLETED),
                provenance(),
                recorded_at="t2",
            )

            lines = path.read_text(encoding="utf-8").splitlines()
            path.write_text("\n".join(reversed(lines)) + "\n", encoding="utf-8")

            with self.assertRaises(ResultStoreError):
                list(store.read())


if __name__ == "__main__":
    unittest.main()
