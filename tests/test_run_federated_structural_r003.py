import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.validate_run_result import validate_result
from tools.validate_trace_event import validate_trace


ROOT = Path(__file__).resolve().parents[1]
REVISION = "3be8a49193938bedd26a24c72869d8109d7f63d2"


class FederatedStructuralR003RunnerTests(unittest.TestCase):
    def test_r003_acceptance_sequence_and_typed_evidence(self):
        challenge = {
            "schema_version": "scientia-universalis.structural-challenge.v1",
            "challenge_id": "scientia.graph-completion.federated-r003",
            "challenge_revision": "r3",
            "semantics": {
                "node_count": 4,
                "required_edges": [
                    [0, 1],
                    [0, 2],
                    [0, 3],
                    [1, 2],
                    [1, 3],
                ],
                "forbidden_edges": [],
                "unknown_edges": [[2, 3]],
                "expected_status": "ambiguous",
                "expected_candidate_count": 2,
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            challenge_path = root / "challenge.json"
            output = root / "artifacts"
            challenge_path.write_text(
                json.dumps(challenge), encoding="utf-8"
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    "tools/run_federated_structural_r003.py",
                    "--challenge",
                    str(challenge_path),
                    "--scientia-revision",
                    REVISION,
                    "--output",
                    str(output),
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("FEDERATED R003 PASS", completed.stdout)
            result = json.loads(
                (output / "run-result.json").read_text(encoding="utf-8")
            )
            self.assertEqual(result["run"]["run_id"], "federated-structural-r003")
            self.assertEqual(
                result["subject"]["source_revision"], REVISION
            )
            self.assertEqual(
                result["outcomes"]["metrics"][0]["value"], 2
            )
            self.assertEqual(
                result["outcomes"]["metrics"][1]["value"], 1
            )
            validate_result(output / "run-result.json")
            validate_trace(output / "trace-event.json")


if __name__ == "__main__":
    unittest.main()
