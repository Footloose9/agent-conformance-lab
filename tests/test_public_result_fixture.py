from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import load_source_catalog
from harness.import_results import import_public_payload
from harness.result_store import AppendOnlyResultStore


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "benchmarks" / "source-registry-v1.json"
FIXTURE = (
    ROOT
    / "benchmarks"
    / "public-results"
    / "open-llm-leaderboard-report-20231031"
    / "upstage-solar-0-70b-16bit.json"
)


class PublicResultFixtureTests(unittest.TestCase):
    def test_imports_one_historical_row_without_ranking_fields(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        registry = load_source_catalog(CATALOG)

        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record_id = import_public_payload(payload, store, registry)
            records = list(store.read())

        self.assertEqual(records[0]["record_id"], record_id)
        result = records[0]["result"]
        self.assertEqual(result["subject"]["model_id"], "upstage/SOLAR-0-70b-16bit")
        self.assertEqual(result["metrics"]["average"]["value"], 72.95)
        self.assertEqual(result["metrics"]["mmlu_5_shot"]["value"], 70.6)
        self.assertNotIn("rank", result)
        self.assertNotIn("ranking", result["receipts"])
        self.assertEqual(
            records[0]["provenance"]["classification"],
            "imported-public-historical-result",
        )
        self.assertEqual(
            records[0]["provenance"]["source_revision"],
            "42a5fcd5bbde9bed98f434c495bd63ee8d95a878",
        )


if __name__ == "__main__":
    unittest.main()
