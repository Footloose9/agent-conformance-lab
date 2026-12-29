import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "tools"))
WORKER_SPEC = importlib.util.spec_from_file_location(
    "run_chatgpt_codex_local_worker",
    ROOT.parent / "tools" / "run_chatgpt_codex_local_worker.py",
)
worker = importlib.util.module_from_spec(WORKER_SPEC)
assert WORKER_SPEC.loader is not None
WORKER_SPEC.loader.exec_module(worker)

BRIDGE_SPEC = importlib.util.spec_from_file_location(
    "run_chatgpt_codex_federation_bridge",
    ROOT.parent / "tools" / "run_chatgpt_codex_federation_bridge.py",
)
bridge = importlib.util.module_from_spec(BRIDGE_SPEC)
assert BRIDGE_SPEC.loader is not None
BRIDGE_SPEC.loader.exec_module(bridge)


class FederationBridgeTests(unittest.TestCase):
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
            "job_id": "job-bridge-001",
            "approved_for_local_inference": True,
            "task": "structural_graph_completion",
            "adapter": {
                "id": worker.ADAPTER_ID,
                "revision": worker.ADAPTER_REVISION,
                "model_id": worker.MODEL_ID,
                "reasoning_effort": worker.REASONING_EFFORT,
            },
            "source": {
                "repository": worker.SOURCE_REPOSITORY,
                "revision": "a" * 40,
                "challenge_path": str(self.challenge),
                "challenge_sha256": hashlib.sha256(self.challenge.read_bytes()).hexdigest(),
            },
        }
        self.state = self.root / "state"
        self.output = self.root / "output"
        self.handoff = self.root / "handoff"

    def tearDown(self):
        self.temp.cleanup()

    def fake_runner(self, repo_root, challenge, revision, output, run_id):
        result = {
            "schema_version": "agent-conformance-lab.run-result.v1",
            "run": {
                "run_id": run_id,
                "adapter_id": worker.ADAPTER_ID,
                "adapter_version": worker.ADAPTER_REVISION,
                "status": "success",
            },
            "subject": {"source_revision": revision, "model_id": worker.MODEL_ID},
            "provenance": {
                "run_manifest_digest": "sha256:" + hashlib.sha256(challenge.read_bytes()).hexdigest(),
            },
        }
        output.mkdir(parents=True, exist_ok=True)
        (output / "run-result.json").write_text(json.dumps(result, sort_keys=True), encoding="utf-8")

    def test_completed_receipt_becomes_sanitized_handoff(self):
        result = bridge.process_job(
            self.job, self.state, self.output, self.handoff, self.root, self.fake_runner
        )
        self.assertEqual(result["status"], "handed_off")
        handoff = json.loads((self.handoff / "job-bridge-001.json").read_text())
        self.assertEqual(handoff["schema"], bridge.HANDOFF_SCHEMA)
        self.assertEqual(handoff["publication"], "pending")
        self.assertEqual(handoff["raw_output"], "excluded")
        self.assertEqual(handoff["credentials"], "excluded")
        self.assertEqual(handoff["github_writes"], [])
        self.assertEqual(handoff["receipt"]["status"], "completed")

    def test_duplicate_replay_does_not_invoke_runner_or_change_handoff(self):
        first = bridge.process_job(
            self.job, self.state, self.output, self.handoff, self.root, self.fake_runner
        )
        before = (self.handoff / "job-bridge-001.json").read_bytes()

        def must_not_run(*args):
            raise AssertionError("duplicate replay invoked inference")

        second = bridge.process_job(
            self.job, self.state, self.output, self.handoff, self.root, must_not_run
        )
        self.assertEqual(second["replay"], "duplicate")
        self.assertEqual(before, (self.handoff / "job-bridge-001.json").read_bytes())
        self.assertEqual(first["receipt_sha256"], second["receipt_sha256"])

    def test_interrupted_or_refused_job_produces_no_handoff(self):
        def interrupted(*args):
            raise worker.WorkerInterrupted("fixture interruption")

        interrupted_result = bridge.process_job(
            self.job, self.state, self.output, self.handoff, self.root, interrupted
        )
        self.assertEqual(interrupted_result["status"], "interrupted")
        self.assertFalse((self.handoff / "job-bridge-001.json").exists())

        refused = dict(self.job)
        refused["adapter"] = dict(self.job["adapter"], model_id="unauthorized-model")
        refused_result = bridge.process_job(
            refused, self.state, self.output, self.handoff, self.root, self.fake_runner
        )
        self.assertEqual(refused_result["status"], "refused")
        self.assertFalse((self.handoff / "job-bridge-001.json").exists())

    def test_conflicting_existing_handoff_fails_closed(self):
        bridge.process_job(
            self.job, self.state, self.output, self.handoff, self.root, self.fake_runner
        )
        path = self.handoff / "job-bridge-001.json"
        path.write_text(json.dumps({"schema": "conflict"}), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            bridge.process_job(
                self.job, self.state, self.output, self.handoff, self.root, self.fake_runner
            )


if __name__ == "__main__":
    unittest.main()
