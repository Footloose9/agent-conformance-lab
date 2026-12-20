from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.adapter_contract import RunResult, RunStatus
from harness.provenance import Provenance, validate_provenance
from harness.result_store import AppendOnlyResultStore, ResultStoreError


def result(status: RunStatus = RunStatus.COMPLETED) -> RunResult:
    return RunResult(
        run_id="run-1",
        adapter_id="adapter.test",
        adapter_revision="r1",
        status=status,
        subject={"model_id": "fixture-model", "model_revision": "r1"},
        observation={"private_output": "must-not-persist"},
        metrics={"latency_ms": 12.5},
        failures=({"kind": "example"},) if status is RunStatus.FAILED else (),
        receipts={"receipt": "sha256:abc"},
        output_reference="sha256:output",
    )


def provenance() -> Provenance:
    return Provenance(
        source="https://example.invalid/result",
        source_revision="commit-1",
        observed_at="2026-12-20T00:00:00Z",
        classification="reproduced",
        method="offline fixture",
        limitations=("synthetic input",),
    )


class ProvenanceTests(unittest.TestCase):
    def test_required_fields_are_open_ended_but_present(self) -> None:
        self.assertEqual(validate_provenance(provenance()), [])

    def test_secret_like_fields_are_rejected(self) -> None:
        errors = validate_provenance({**provenance().as_mapping(), "api_key": "redacted"})
        self.assertTrue(any("credential-like" in error for error in errors))


class ResultStoreTests(unittest.TestCase):
    def test_append_and_read_preserves_status_and_no_score(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            store = AppendOnlyResultStore(path)

            record_id = store.append(
                result(RunStatus.REFUSED),
                provenance(),
                recorded_at="2026-12-20T00:01:00Z",
            )
            records = list(store.read())

            self.assertTrue(record_id.startswith("sha256:"))
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["result"]["status"], "refused")
            self.assertEqual(records[0]["result"]["subject"]["model_id"], "fixture-model")
            self.assertNotIn("observation", records[0]["result"])
            self.assertNotIn("must-not-persist", path.read_text(encoding="utf-8"))
            self.assertNotIn("score", records[0]["result"])

    def test_append_is_additive(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            store = AppendOnlyResultStore(path)

            first = store.append(result(), provenance(), recorded_at="t1")
            second = store.append(
                result(RunStatus.TIMED_OUT),
                provenance(),
                recorded_at="t2",
            )

            records = list(store.read())
            self.assertEqual([item["record_id"] for item in records], [first, second])
            self.assertEqual([item["result"]["status"] for item in records], ["completed", "timed_out"])
            self.assertEqual(path.read_text(encoding="utf-8").count("\n"), 2)

    def test_missing_provenance_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            with self.assertRaises(ResultStoreError):
                store.append(result(), {}, recorded_at="t1")

    def test_tampered_record_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            store = AppendOnlyResultStore(path)
            store.append(result(), provenance(), recorded_at="t1")

            record = json.loads(path.read_text(encoding="utf-8"))
            record["result"]["status"] = "completed"
            record["record_id"] = "sha256:tampered"
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")

            with self.assertRaises(ResultStoreError):
                list(store.read())


if __name__ == "__main__":
    unittest.main()
