import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.validate_run_result import validate_result
from tools.validate_trace_event import validate_trace


ROOT = Path(__file__).resolve().parents[1]
REVISION = "6a091c31d3b359204d70f24195179874f45de19c"


class FederatedStructuralR003CorpusRunnerTests(unittest.TestCase):
    def test_corpus_acceptance_sequence_and_typed_evidence(self):
        cases = []
        required_sets = [
            ([[0, 1], [0, 2], [0, 3], [1, 2], [1, 3]], 2),
            ([[0, 1], [0, 2], [0, 3], [1, 2]], 4),
            ([[0, 1], [0, 2], [0, 3]], 8),
        ]
        for index, (required, count) in enumerate(required_sets, start=1):
            cases.append(
                {
                    "case_id": f"case-{index}",
                    "challenge_revision": f"r3-corpus-0{index}",
                    "semantics": {
                        "node_count": 4,
                        "required_edges": required,
                        "forbidden_edges": [],
                        "expected_status": "ambiguous",
                        "expected_candidate_count": count,
                    },
                    "limits": {"max_nodes": 6, "max_candidates": 1024},
                }
            )
        corpus = {
            "schema_version": (
                "scientia-universalis.structural-challenge-corpus.v1"
            ),
            "corpus_id": "synthetic.r003-corpus",
            "corpus_revision": "r1",
            "title": "Synthetic R003 corpus",
            "cases": cases,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus_path = root / "corpus.json"
            output = root / "artifacts"
            corpus_path.write_text(
                json.dumps(corpus), encoding="utf-8"
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    "tools/run_federated_structural_r003_corpus.py",
                    "--corpus",
                    str(corpus_path),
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
            self.assertIn("FEDERATED R003 CORPUS PASS", completed.stdout)
            result = json.loads(
                (output / "run-result.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                result["run"]["run_id"],
                "federated-structural-r003-corpus",
            )
            metrics = {
                metric["name"]: metric["value"]
                for metric in result["outcomes"]["metrics"]
            }
            self.assertEqual(metrics["corpus_cases"], 3)
            self.assertEqual(metrics["accepted_cases"], 6)
            self.assertEqual(metrics["adversarial_rejections"], 3)
            self.assertEqual(metrics["minimum_completion_count"], 2)
            self.assertEqual(metrics["maximum_completion_count"], 8)
            validate_result(output / "run-result.json")
            validate_trace(output / "trace-event.json")


if __name__ == "__main__":
    unittest.main()
