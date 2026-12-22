import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import BenchmarkSourceRegistry, load_source_catalog
from harness.import_results import ResultImportError
from harness.inspect_ai_aggregate import SOURCE_REVISION, import_synthetic_aggregate
from harness.result_store import AppendOnlyResultStore


def fixture():
    return {
        "version": 2, "status": "success", "invalidated": False, "total_samples": 4,
        "eval": {"eval_id": "fixture-eval", "run_id": "fixture-source-run",
                 "task": "fixture-arithmetic", "task_id": "fixture-task", "task_version": 1,
                 "model": "fixture-model", "config": {}, "task_file": "discard",
                 "model_args": {"api_key": "discard"}},
        "results": {"total_samples": 4, "completed_samples": 4, "logged_samples": 4,
                    "scores": [
                        {"name": "match", "scorer": "match", "reducer": "mean",
                         "scored_samples": 4, "unscored_samples": 0,
                         "params": {"private": "discard"},
                         "metrics": {"accuracy": {"name": "accuracy", "value": .75},
                                     "stderr": {"name": "stderr", "value": .25},
                                     "group/yes": {"name": "yes", "group": "frequency", "value": .5}}},
                        {"name": "other", "scorer": "other",
                         "metrics": {"accuracy": {"name": "accuracy", "value": .99}}},
                    ], "headline": {"value": .99}},
        "samples": [{"input": "discard", "output": "discard"}],
    }


class InspectAggregateTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "results.jsonl"
        self.store = AppendOnlyResultStore(self.path)
        self.registry = load_source_catalog(Path(__file__).resolve().parents[1] /
                                            "benchmarks/source-registry-v1.json")

    def ingest(self, data=None, *, raw=None, score="match", registry=None):
        raw = json.dumps(fixture() if data is None else data).encode() if raw is None else raw
        return import_synthetic_aggregate(raw, self.store,
             self.registry if registry is None else registry,
             score_name=score, run_id="fixture-import", observed_at="t1", recorded_at="t2",
             model_revision="fixture-r1", backend="fixture-backend")

    def test_selected_score_and_no_raw_fields(self):
        raw = json.dumps(fixture()).encode()
        record_id = self.ingest(raw=raw)
        record = list(self.store.read())[0]
        result = record["result"]
        self.assertEqual(record["record_id"], record_id)
        self.assertEqual(record["provenance"]["source_revision"], SOURCE_REVISION)
        self.assertEqual(result["metrics"], {"accuracy": .75, "stderr": .25, "group/yes": .5})
        self.assertEqual(result["subject"]["score_name"], "match")
        self.assertEqual(result["subject"]["reducer"], "mean")
        self.assertEqual(result["receipts"]["metric_declarations"]["group/yes"],
                         {"name": "yes", "group": "frequency"})
        self.assertEqual(result["output_reference"], "sha256:" + hashlib.sha256(raw).hexdigest())
        self.assertFalse(result["receipts"]["historical_execution_verified"])
        self.assertNotIn("discard", self.path.read_text())
        self.assertNotIn("0.99", self.path.read_text())

    def test_scorecard_preserves_declared_task_and_score_identity(self):
        from harness.scorecard import build_scorecard
        self.ingest()
        report = build_scorecard(self.path)
        row = report["records"][0]
        subject = row["subject"]
        self.assertEqual(row["source_id"], "upstream.ukgovernment.inspect-ai")
        self.assertEqual(subject["task_id"], "fixture-task")
        self.assertEqual(subject["task_version"], 1)
        self.assertEqual(subject["score_name"], "match")
        self.assertEqual(subject["scorer_id"], "match")
        self.assertEqual(subject["reducer"], "mean")
        self.assertEqual(subject["completed_sample_count"], 4)
        self.assertIsNone(subject["fewshot_count"])
        self.assertFalse(report["comparison_qualified"])

    def test_unknown_counts_remain_unknown(self):
        data = fixture()
        del data["total_samples"]
        del data["results"]["logged_samples"]
        del data["results"]["scores"][0]["scored_samples"]
        del data["results"]["scores"][0]["unscored_samples"]
        self.ingest(data)
        subject = list(self.store.read())[0]["result"]["subject"]
        for key in ("logged_sample_count", "accepted_sample_count", "scored_sample_count",
                    "unscored_sample_count"):
            self.assertIsNone(subject[key])

    def test_rejects_incomplete_or_ambiguous_logs(self):
        for mutation in (
            lambda d: d.update(status="cancelled"),
            lambda d: d.update(invalidated=True),
            lambda d: d.update(config_updates=[{}]),
            lambda d: d.update(total_samples=3),
            lambda d: d["results"].update(completed_samples=3),
            lambda d: d["results"].update(logged_samples=3),
            lambda d: d["results"].update(early_stopping={}),
            lambda d: d["results"]["scores"][0].update(scored_samples=3),
            lambda d: d["results"]["scores"][0].update(unscored_samples=1),
            lambda d: d["results"]["scores"].append(d["results"]["scores"][0]),
            lambda d: d["eval"]["config"].update(limit=4),
            lambda d: d["eval"].update(model="real-model"),
        ):
            data = fixture()
            mutation(data)
            with self.subTest(data=data), self.assertRaises(ResultImportError):
                self.ingest(data)
        self.assertFalse(self.path.exists())

    def test_rejects_legacy_version_invalid_metric_and_missing_score(self):
        for value in (True, float("inf"), "1"):
            data = fixture()
            data["results"]["scores"][0]["metrics"]["accuracy"]["value"] = value
            with self.assertRaises(ResultImportError):
                self.ingest(data)
        with self.assertRaises(ResultImportError):
            self.ingest(score="absent")
        data = fixture()
        data["version"] = 1
        with self.assertRaises(ResultImportError):
            self.ingest(data)
        with self.assertRaises(ResultImportError):
            self.ingest(raw=b'{"version":2,"version":1}')
        self.assertFalse(self.path.exists())

    def test_registry_pin_required(self):
        with self.assertRaises(ResultImportError):
            self.ingest(registry=BenchmarkSourceRegistry())
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
