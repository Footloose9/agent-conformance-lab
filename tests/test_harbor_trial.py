import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import BenchmarkSourceRegistry, load_source_catalog
from harness.harbor_trial import import_synthetic_trial, SOURCE_REVISION
from harness.import_results import ResultImportError
from harness.result_store import AppendOnlyResultStore
from harness.scorecard import build_scorecard

DIGEST = "sha256:" + "a" * 64
CHECKSUM = "b" * 64


def fixture():
    agent = {"name": "fixture-agent", "model_name": "fixture-provider/fixture-model"}
    result = {
        "schema_version": 1, "id": "9aa46c31-eb44-4fe1-b2db-30fe604c277c",
        "task_name": "fixture-task", "trial_name": "fixture-trial",
        "task_id": {"org": "fixture-org", "name": "fixture-task", "ref": DIGEST},
        "task_checksum": CHECKSUM, "trial_uri": "discard",
        "config": {"schema_version": 1, "trial_name": "fixture-trial",
                   "task": {"name": "fixture-org/fixture-task", "ref": DIGEST},
                   "agent": dict(agent, env={"secret": "discard"}), "verifier": {}},
        "agent_info": {"name": "fixture-agent", "version": "fixture-agent-r1",
                       "model_info": {"name": "fixture-model", "provider": "fixture-provider"}},
        "agent_result": {"n_input_tokens": 100, "n_cache_tokens": 40, "n_output_tokens": 0,
                         "cost_usd": None, "metadata": {"detail": "discard"}},
        "verifier_result": {"rewards": {"reward": .75, "cost_usd": 0}},
        "verifier_environment_mode": "separate",
        "reward_valid": True, "exception_info": None,
        "started_at": "2026-12-21T00:00:00Z", "finished_at": "2026-12-21T00:00:01Z",
    }
    lock = {
        "schema_version": 2, "task": {"name": "fixture-org/fixture-task",
            "type": "package", "version": "fixture-v1", "digest": DIGEST},
        "agent": agent, "environment": {"type": "fixture-environment"},
        "verifier": {"environment_mode": "separate"}, "extra_instructions": [],
    }
    return result, lock


class HarborTrialTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "results.jsonl"
        self.store = AppendOnlyResultStore(self.path)
        self.registry = load_source_catalog(Path(__file__).resolve().parents[1] /
                                            "benchmarks/source-registry-v1.json")

    def ingest(self, result=None, lock=None, *, registry=None, raw_result=None):
        defaults = fixture()
        r = json.dumps(defaults[0] if result is None else result).encode() if raw_result is None else raw_result
        l = json.dumps(defaults[1] if lock is None else lock).encode()
        return import_synthetic_trial(r, l, self.store, self.registry if registry is None else registry,
             run_id="fixture-import", observed_at="t1", recorded_at="t2",
             model_revision="fixture-r1", backend="fixture-backend")

    def test_projection_distinguishes_rewards_usage_and_task_identifiers(self):
        r, l = fixture()
        record_id = self.ingest(r, l)
        record = list(self.store.read())[0]
        result = record["result"]
        self.assertEqual(record_id, record["record_id"])
        self.assertEqual(record["provenance"]["source_revision"], SOURCE_REVISION)
        self.assertEqual(result["subject"]["task_revision"], DIGEST)
        self.assertEqual(result["receipts"]["legacy_task_checksum"], CHECKSUM)
        self.assertEqual(result["metrics"], {"reward.reward": .75, "reward.cost_usd": 0,
            "usage.n_input_tokens": 100, "usage.n_cache_tokens": 40, "usage.n_output_tokens": 0})
        self.assertEqual(result["receipts"]["missing_usage_fields"], ["cost_usd"])
        self.assertTrue(result["receipts"]["input_tokens_include_cache"])
        self.assertEqual(result["receipts"]["lock_document_sha256"],
                         "sha256:" + hashlib.sha256(json.dumps(l).encode()).hexdigest())
        self.assertEqual(result["output_reference"],
                         "sha256:" + hashlib.sha256(json.dumps(r).encode()).hexdigest())
        self.assertNotIn("discard", self.path.read_text())
        report = build_scorecard(self.path)
        row = report["records"][0]
        self.assertEqual(row["subject"]["task_revision"], DIGEST)
        self.assertEqual(row["subject"]["agent_id"], "fixture-agent")
        self.assertEqual(row["subject"]["agent_revision"], "fixture-agent-r1")
        self.assertEqual(row["subject"]["verifier_environment_mode"], "separate")
        self.assertFalse(report["comparison_qualified"])

    def test_usage_zero_and_unknown_are_not_interchanged(self):
        r, l = fixture()
        r["agent_result"] = {"cost_usd": 0}
        self.ingest(r, l)
        result = list(self.store.read())[0]["result"]
        self.assertEqual(result["metrics"]["usage.cost_usd"], 0)
        self.assertNotIn("usage.n_input_tokens", result["metrics"])

    def test_incomplete_regrade_and_invalid_rewards_fail_closed(self):
        for mutate in (
            lambda r, l: r.update(reward_valid=False),
            lambda r, l: r.update(exception_info={"exception_type": "CancelledError"}),
            lambda r, l: r.update(step_results=[{}]),
            lambda r, l: r.update(finished_at=None),
            lambda r, l: r.update(finished_at="2026-12-20T00:00:00Z"),
            lambda r, l: r["config"].update(install_only=True),
            lambda r, l: l.update(source_trial={}),
            lambda r, l: r["config"]["verifier"].update(disable=True),
            lambda r, l: r["verifier_result"].update(rewards={}),
        ):
            r, l = fixture()
            mutate(r, l)
            with self.assertRaises(ResultImportError):
                self.ingest(r, l)
        self.assertFalse(self.path.exists())

    def test_lock_identity_mismatch_and_wrong_versions_fail_closed(self):
        for mutate in (
            lambda r, l: l["task"].update(digest="sha256:" + "c" * 64),
            lambda r, l: r["config"]["task"].update(ref="latest"),
            lambda r, l: l["agent"].update(model_name="fixture-other"),
            lambda r, l: l["verifier"].update(environment_mode="shared"),
            lambda r, l: r["task_id"].update(org="terminal-bench"),
            lambda r, l: r.update(schema_version=True),
            lambda r, l: l.update(schema_version=1),
        ):
            r, l = fixture()
            mutate(r, l)
            with self.assertRaises(ResultImportError):
                self.ingest(r, l)
        self.assertFalse(self.path.exists())

    def test_invalid_numeric_types_and_registry(self):
        for mutate in (
            lambda r, l: r["agent_result"].update(n_cache_tokens=101),
            lambda r, l: r["agent_result"].update(cost_usd=-1),
            lambda r, l: r["agent_result"].update(n_output_tokens=True),
            lambda r, l: r["verifier_result"]["rewards"].update(reward=float("inf")),
        ):
            r, l = fixture()
            mutate(r, l)
            with self.assertRaises(ResultImportError):
                self.ingest(r, l)
        with self.assertRaises(ResultImportError):
            self.ingest(registry=BenchmarkSourceRegistry())
        with self.assertRaises(ResultImportError):
            self.ingest(raw_result=b'{"schema_version":1,"schema_version":2}')
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
