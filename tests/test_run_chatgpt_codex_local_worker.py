import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("worker", ROOT.parent / "tools" / "run_chatgpt_codex_local_worker.py")
worker = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(worker)


class LocalWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.challenge = self.root / "challenge.json"
        self.challenge.write_text(json.dumps({
            "challenge_id": "fixture-ambiguous-r001",
            "challenge_revision": "r001",
            "semantics": {"node_count": 1, "required_edges": [], "forbidden_edges": []},
        }, sort_keys=True), encoding="utf-8")
        self.job = {
            "schema": worker.SCHEMA,
            "job_id": "job-001",
            "approved_for_local_inference": True,
            "task": "structural_graph_completion",
            "adapter": {"id": worker.ADAPTER_ID, "revision": worker.ADAPTER_REVISION, "model_id": worker.MODEL_ID, "reasoning_effort": worker.REASONING_EFFORT},
            "source": {
                "repository": worker.SOURCE_REPOSITORY,
                "revision": "a" * 40,
                "challenge_path": str(self.challenge),
                "challenge_sha256": hashlib.sha256(self.challenge.read_bytes()).hexdigest(),
            },
        }
        self.state = self.root / "state"
        self.output = self.root / "output"

    def tearDown(self):
        self.temp.cleanup()

    def fake_runner(self, repo_root, challenge, revision, output, run_id):
        result = {
            "schema_version": "agent-conformance-lab.run-result.v1",
            "run": {"run_id": run_id, "adapter_id": worker.ADAPTER_ID, "adapter_version": worker.ADAPTER_REVISION, "status": "success"},
            "subject": {"source_revision": revision, "model_id": worker.MODEL_ID},
            "provenance": {"run_manifest_digest": "sha256:" + worker.digest_json(json.loads(challenge.read_text(encoding="utf-8")))},
        }
        output.mkdir(parents=True, exist_ok=True)
        (output / "run-result.json").write_text(json.dumps(result, sort_keys=True), encoding="utf-8")

    def test_acceptance_and_duplicate_replay_are_idempotent(self):
        first = worker.process_job(self.job, self.state, self.output, self.root, self.fake_runner)
        self.assertEqual(first["status"], "completed")

        def must_not_run(*args):
            raise AssertionError("duplicate replay invoked inference")

        second = worker.process_job(self.job, self.state, self.output, self.root, must_not_run)
        self.assertEqual(second["replay"], "duplicate")

    def test_interruption_recovers_on_replay(self):
        calls = []

        def interrupted(*args):
            calls.append("interrupted")
            raise worker.WorkerInterrupted("fixture interruption")

        first = worker.process_job(self.job, self.state, self.output, self.root, interrupted)
        self.assertEqual(first["status"], "interrupted")
        self.assertFalse((self.output / "job-001" / "receipt.json").exists())
        second = worker.process_job(self.job, self.state, self.output, self.root, self.fake_runner)
        self.assertEqual(second["status"], "completed")
        self.assertEqual(calls, ["interrupted"])

    def test_unauthorized_job_is_refused_without_runner(self):
        job = dict(self.job)
        job["adapter"] = dict(self.job["adapter"], model_id="unauthorized-model")
        result = worker.process_job(job, self.state, self.output, self.root, self.fake_runner)
        self.assertEqual(result["status"], "refused")
        self.assertEqual(result["reason_code"], "adapter_not_authorized")
        self.assertTrue((self.output / "job-001" / "refusal.json").exists())


if __name__ == "__main__":
    unittest.main()
