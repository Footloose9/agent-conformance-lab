from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import load_source_catalog
from harness.import_results import ResultImportError, import_public_payload
from harness.result_store import AppendOnlyResultStore


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "benchmarks" / "source-registry-v1.json"
FIXTURE = ROOT / "benchmarks" / "synthetic-results" / "importer-contract-v1.json"


class SyntheticPublicResultFixtureTests(unittest.TestCase):
    def test_imports_registered_synthetic_payload_without_comparability(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        registry = load_source_catalog(CATALOG)

        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record_id = import_public_payload(payload, store, registry)
            records = list(store.read())

        self.assertEqual(records[0]["record_id"], record_id)
        result = records[0]["result"]
        self.assertEqual(result["subject"]["model_id"], "synthetic.fixture")
        self.assertEqual(result["metrics"]["quality"]["value"], 0.75)
        self.assertNotIn("rank", result)
        self.assertNotIn("ranking", result["receipts"])
        self.assertEqual(
            records[0]["provenance"]["classification"],
            "synthetic-local-result",
        )
        self.assertEqual(
            records[0]["provenance"]["source_id"],
            "agent-conformance-lab.synthetic-importer",
        )

    def test_rejects_an_unlisted_source_reference(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        payload["provenance"]["source_ref"] = "synthetic://not-registered"

        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            with self.assertRaises(ResultImportError):
                import_public_payload(
                    payload,
                    store,
                    load_source_catalog(CATALOG),
                )
            self.assertFalse(Path(directory, "results.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
