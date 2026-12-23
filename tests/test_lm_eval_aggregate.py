import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import load_source_catalog, BenchmarkSourceRegistry
from harness.import_results import ResultImportError
from harness.lm_eval_aggregate import (
    BENCHMARK_ID,
    BENCHMARK_REVISION,
    SCORER_ID,
    SCORER_REVISION,
    SOURCE_REVISION,
    import_synthetic_aggregate,
)
from harness.result_store import AppendOnlyResultStore


def fixture():
    task = "fixture-logic"
    return {
        "git_hash": SOURCE_REVISION,
        "model_name": "fixture-model",
        "config": {"model": "fixture-backend", "model_revision": "fixture-weights-r1",
                   "limit": None, "model_args": "not preserved"},
        "results": {task: {"name": task, "alias": "Fixture", "sample_len": 4,
                           "acc,none": 0.75, "acc_stderr,none": "N/A",
                           "acc,strict": 0.5, "acc_stderr,strict": 0.25}},
        "versions": {task: 1.0}, "n-shot": {task: 0},
        "n-samples": {task: {"original": 4, "effective": 4}},
        "higher_is_better": {task: {"acc": True}},
    }


class AggregateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "results.jsonl"
        self.store = AppendOnlyResultStore(self.path)
        self.registry = load_source_catalog(
            Path(__file__).resolve().parents[1] / "benchmarks/source-registry-v1.json"
        )

    def ingest(self, value=None, raw=None, registry=None):
        if raw is None:
            raw = json.dumps(fixture() if value is None else value).encode()
        return import_synthetic_aggregate(
            raw, self.store, self.registry if registry is None else registry,
            task="fixture-logic", run_id="fixture-001",
            observed_at="2026-12-21T00:00:00Z", recorded_at="2026-12-21T00:00:01Z",
        )

    def test_preserves_filtered_scores_and_counts(self):
        raw = json.dumps(fixture()).encode()
        record_id = self.ingest(raw=raw)
        record = list(self.store.read())[0]
        self.assertEqual(record_id, record["record_id"])
        result = record["result"]
        self.assertEqual(result["metrics"], {
            "acc,none": 0.75, "acc,strict": 0.5, "acc_stderr,strict": 0.25})
        self.assertEqual(result["subject"]["effective_sample_count"], 4)
        self.assertEqual(result["subject"]["model_revision"], "fixture-weights-r1")
        self.assertEqual(result["receipts"]["benchmark_id"], BENCHMARK_ID)
        self.assertEqual(result["receipts"]["benchmark_revision"], BENCHMARK_REVISION)
        self.assertEqual(result["receipts"]["scorer_id"], SCORER_ID)
        self.assertEqual(result["receipts"]["scorer_revision"], SCORER_REVISION)
        self.assertEqual(result["receipts"]["uncertainty_unavailable"], ["acc_stderr,none"])
        self.assertFalse(result["receipts"]["comparable"])
        self.assertFalse(result["receipts"]["historical_execution_verified"])
        self.assertEqual(result["output_reference"], "sha256:" + hashlib.sha256(raw).hexdigest())
        self.assertEqual(record["provenance"]["classification"], "synthetic-format-fixture")
        self.assertNotIn("not preserved", self.path.read_text())

    def test_invalid_shapes_do_not_write(self):
        mutations = [
            lambda v: v.update(git_hash="main"),
            lambda v: v.update(model_name="real-model"),
            lambda v: v.update(samples={}),
            lambda v: v.update(groups={"group": {}}),
            lambda v: v.update(apiKey="not-allowed"),
            lambda v: v["config"].update(model_args={"apiKey": "not-allowed"}),
            lambda v: v["results"].pop("fixture-logic"),
            lambda v: v["results"].update({"fixture-alias": {"name": "fixture-logic"}}),
            lambda v: v["results"]["fixture-logic"].update(name="fixture-other"),
            lambda v: v["config"].update(limit=1),
            lambda v: v["n-samples"]["fixture-logic"].update(effective=0),
            lambda v: v["n-samples"]["fixture-logic"].update(effective=1),
            lambda v: v["n-samples"]["fixture-logic"].update(effective=True),
            lambda v: v["results"]["fixture-logic"].update(sample_len=3),
            lambda v: v["results"]["fixture-logic"].update({"acc,none": True}),
            lambda v: v["results"]["fixture-logic"].update({"acc,none": float("inf")}),
            lambda v: v["results"]["fixture-logic"].update({"bad": 1}),
            lambda v: v["results"]["fixture-logic"].update({"orphan_stderr,none": 1}),
            lambda v: v["results"]["fixture-logic"].update({"acc_stderr,none": -1}),
            lambda v: v["higher_is_better"]["fixture-logic"].update(acc=1),
            lambda v: v["versions"].update({"fixture-logic": None}),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                value = copy.deepcopy(fixture())
                mutate(value)
                with self.assertRaises(ResultImportError):
                    self.ingest(value)
                self.assertFalse(self.path.exists())

    def test_duplicate_json_key_rejected(self):
        with self.assertRaises(ResultImportError):
            self.ingest(raw=b'{"results": {}, "results": {}}')
        self.assertFalse(self.path.exists())

    def test_unregistered_format_rejected(self):
        with self.assertRaises(ResultImportError):
            self.ingest(registry=BenchmarkSourceRegistry())
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
