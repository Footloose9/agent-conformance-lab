import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import BenchmarkSourceRegistry, load_source_catalog
from harness.import_results import ResultImportError
from harness.lighteval_aggregate import SOURCE_REVISION, import_synthetic_aggregate
from harness.result_store import AppendOnlyResultStore

TASK = "fixture-arithmetic|0"


def fixture():
    return {
        "config_general": {"lighteval_sha": SOURCE_REVISION, "model_name": "fixture-model",
                           "model_config": {"model_name": "fixture-model", "system_prompt": "discard"},
                           "max_samples": None, "num_fewshot_seeds": 1},
        "results": {TASK: {"exact_match": 0.75, "exact_match_stderr": 0.25, "maj@4": 0.5},
                    "all": {"exact_match": 0.99}, "fixture-arithmetic:_average|0": {"exact_match": 0.98}},
        "versions": {TASK: 1},
        "config_tasks": {TASK: {"name": "fixture-arithmetic", "num_fewshots": 0,
                                "version": 1, "original_num_docs": 4, "effective_num_docs": 4,
                                "metrics": [
                                    {"metric_name": "exact_match", "higher_is_better": True,
                                     "sample_level_fn": "compute", "corpus_level_fn": "mean"},
                                    {"metric_name": "maj@4", "higher_is_better": True,
                                     "sample_level_fn": "compute", "corpus_level_fn": "mean"},
                                ]}},
        "summary_tasks": {TASK: {"padded": 0, "non_padded": 99, "hashes": {"hash_full_prompts": "unverified"}}},
        "summary_general": {},
    }


class LightEvalAggregateTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "results.jsonl"
        self.store = AppendOnlyResultStore(self.path)
        self.registry = load_source_catalog(Path(__file__).resolve().parents[1] / "benchmarks/source-registry-v1.json")

    def ingest(self, value=None, *, raw=None, task=TASK, registry=None):
        if raw is None:
            raw = json.dumps(fixture() if value is None else value).encode()
        return import_synthetic_aggregate(
            raw, self.store, self.registry if registry is None else registry, task=task,
            run_id="fixture-001", observed_at="2026-12-21T00:00:00Z",
            recorded_at="2026-12-21T00:00:01Z", model_revision="fixture-r1", backend="fixture-backend",
        )

    def test_selects_only_task_metrics(self):
        raw = json.dumps(fixture()).encode()
        record_id = self.ingest(raw=raw)
        record = list(self.store.read())[0]
        result = record["result"]
        self.assertEqual(record_id, record["record_id"])
        self.assertEqual(result["metrics"], {"exact_match": 0.75, "exact_match_stderr": 0.25, "maj@4": 0.5})
        self.assertEqual(result["subject"]["task_result_key"], TASK)
        self.assertEqual(result["subject"]["effective_sample_count"], 4)
        self.assertEqual(result["receipts"]["uncertainty_unavailable"], ["maj@4_stderr"])
        self.assertFalse(result["receipts"]["comparable"])
        self.assertFalse(result["receipts"]["historical_execution_verified"])
        self.assertEqual(result["output_reference"], "sha256:" + hashlib.sha256(raw).hexdigest())
        self.assertNotIn("discard", self.path.read_text())
        self.assertNotIn("unverified", json.dumps(result))

    def test_unknown_counts_and_config_only_version(self):
        value = fixture()
        value["config_tasks"][TASK].update(original_num_docs=-1, effective_num_docs=-1)
        value["versions"] = {}
        self.ingest(value)
        result = list(self.store.read())[0]["result"]
        self.assertIsNone(result["subject"]["original_sample_count"])
        self.assertIsNone(result["subject"]["effective_sample_count"])
        self.assertEqual(result["receipts"]["sample_count_status"], "incomplete-declaration")
        self.assertEqual(result["receipts"]["task_version_origin"], "config-only")

    def test_suite_and_group_averages_cannot_be_selected(self):
        for key in ("all", "fixture-arithmetic:_average|0"):
            with self.subTest(key=key), self.assertRaises(ResultImportError):
                self.ingest(task=key)
        self.assertFalse(self.path.exists())

    def test_invalid_declarations_never_write(self):
        mutations = [
            lambda v: v["config_general"].update(lighteval_sha="?"),
            lambda v: v["config_general"].update(model_name="real-model"),
            lambda v: v["config_general"]["model_config"].update(model_name="fixture-other"),
            lambda v: v.update(apiKey="not-allowed"),
            lambda v: v["config_general"]["model_config"].update(apiKey="not-allowed"),
            lambda v: v["results"].pop(TASK),
            lambda v: v["config_tasks"].pop(TASK),
            lambda v: v["config_general"].update(max_samples=4),
            lambda v: v["config_general"].update(num_fewshot_seeds=2),
            lambda v: v["config_tasks"][TASK].update(num_fewshots=1),
            lambda v: v["versions"].update({TASK: 2}),
            lambda v: v["config_tasks"][TASK].update(effective_num_docs=3),
            lambda v: v["config_tasks"][TASK].update(original_num_docs=-2),
            lambda v: v["config_tasks"][TASK].update(effective_num_docs=True),
            lambda v: v["config_tasks"][TASK]["metrics"][0].update(higher_is_better=1),
            lambda v: v["results"][TASK].update(exact_match=True),
            lambda v: v["results"][TASK].update(exact_match_stderr=-1),
            lambda v: v["results"][TASK].update(orphan_stderr=0),
            lambda v: v["results"][TASK].update(exact_match=float("nan")),
            lambda v: v["results"][TASK].update(other=0),
            lambda v: v["results"][TASK].pop("maj@4"),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                value = copy.deepcopy(fixture())
                mutate(value)
                with self.assertRaises(ResultImportError):
                    self.ingest(value)
                self.assertFalse(self.path.exists())

    def test_duplicate_and_unregistered_source_rejected(self):
        with self.assertRaises(ResultImportError):
            self.ingest(raw=b'{"results": {}, "results": {}}')
        with self.assertRaises(ResultImportError):
            self.ingest(registry=BenchmarkSourceRegistry())
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
