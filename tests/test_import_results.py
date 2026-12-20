from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import BenchmarkSourceRegistry
from harness.import_results import (
    ResultImportError,
    import_json_file,
    import_payload,
    import_public_payload,
)
from harness.result_store import AppendOnlyResultStore


def payload(status: str = "completed") -> dict[str, object]:
    return {
        "recorded_at": "2026-12-20T00:02:00Z",
        "result": {
            "run_id": "run-imported",
            "adapter_id": "adapter.imported",
            "adapter_revision": "r1",
            "status": status,
            "subject": {
                "model_id": "public-model",
                "model_revision": "weights-r1",
            },
            "metrics": {"quality": 0.75},
            "failures": [],
            "receipts": {"source_hash": "sha256:source"},
            "output_reference": "sha256:output",
        },
        "provenance": {
            "source": "https://example.invalid/public-result",
            "source_revision": "release-1",
            "observed_at": "2026-12-19T00:00:00Z",
            "classification": "imported-public-result",
            "method": "manual source review",
            "limitations": ["not independently rerun"],
        },
    }


def source_registry() -> BenchmarkSourceRegistry:
    return BenchmarkSourceRegistry(
        [
            {
                "source_id": "source.example",
                "source_revision": "release-1",
                "title": "Example public result source",
                "source_kind": "public-result-collection",
                "source_refs": ["https://example.invalid/public-result"],
                "license": "review-required",
                "scope": {"task_family": "declared"},
                "evidence_status": "UNREVIEWED",
                "limitations": ["not independently rerun"],
                "extension": {},
            }
        ]
    )


def public_payload() -> dict[str, object]:
    value = payload()
    value["provenance"] = {
        **value["provenance"],
        "source_id": "source.example",
        "source_ref": "https://example.invalid/public-result",
    }
    return value


class ImportTests(unittest.TestCase):
    def test_imports_declared_payload(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record_id = import_payload(payload(), store)

            records = list(store.read())
            self.assertEqual(records[0]["record_id"], record_id)
            self.assertEqual(records[0]["result"]["run_id"], "run-imported")

    def test_import_preserves_subject_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            import_payload(payload(), store)

            imported_subject = list(store.read())[0]["result"]["subject"]
            self.assertEqual(
                imported_subject,
                {
                    "model_id": "public-model",
                    "model_revision": "weights-r1",
                },
            )

    def test_public_import_preserves_registered_source_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            import_public_payload(public_payload(), store, source_registry())

            imported_provenance = list(store.read())[0]["provenance"]
            self.assertEqual(imported_provenance["source_id"], "source.example")
            self.assertEqual(
                imported_provenance["source_ref"],
                "https://example.invalid/public-result",
            )

    def test_public_import_rejects_unregistered_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            value = public_payload()
            value["provenance"] = {
                **value["provenance"],
                "source_id": "source.not-registered",
            }

            with self.assertRaises(ResultImportError):
                import_public_payload(value, store, source_registry())

            self.assertFalse(Path(directory, "results.jsonl").exists())

    def test_public_import_rejects_unlisted_source_reference(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            value = public_payload()
            value["provenance"] = {
                **value["provenance"],
                "source_ref": "https://example.invalid/not-listed",
            }

            with self.assertRaises(ResultImportError):
                import_public_payload(value, store, source_registry())

    def test_public_import_requires_explicit_source_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            with self.assertRaises(ResultImportError):
                import_public_payload(payload(), store, source_registry())

    def test_import_preserves_non_success_status(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            import_payload(payload("refused"), store)

            self.assertEqual(list(store.read())[0]["result"]["status"], "refused")

    def test_invalid_status_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            with self.assertRaises(ResultImportError):
                import_payload(payload("score"), store)

    def test_missing_provenance_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            value = payload()
            value.pop("provenance")
            with self.assertRaises(ResultImportError):
                import_payload(value, store)

    def test_json_file_import_is_local(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.json"
            store = root / "results.jsonl"
            source.write_text(json.dumps(payload()), encoding="utf-8")

            import_json_file(source, store)

            self.assertEqual(len(list(AppendOnlyResultStore(store).read())), 1)


if __name__ == "__main__":
    unittest.main()
