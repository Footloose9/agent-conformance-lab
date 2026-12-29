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


class FederatedStructuralR003NegativeMatrixTests(unittest.TestCase):
    def test_independent_fault_classes_fail_closed(self):
        required_sets = [
            ([[0, 1], [0, 2], [0, 3], [1, 2], [1, 3]], 2),
            ([[0, 1], [0, 2], [0, 3], [1, 2]], 4),
            ([[0, 1], [0, 2], [0, 3]], 8),
        ]
        cases = []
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
            "corpus_id": "synthetic.r003-negative-matrix",
            "corpus_revision": "r1",
            "title": "Synthetic R003 negative-control matrix",
            "cases": cases,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus_path = root / "corpus.json"
            output = root / "artifacts"
            corpus_path.write_text(json.dumps(corpus), encoding="utf-8")
            completed = subprocess.run(
                [
                    sys.executable,
                    "tools/run_federated_structural_r003_negative_matrix.py",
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
            self.assertIn(
                "FEDERATED R003 NEGATIVE MATRIX PASS", completed.stdout
            )
            result = json.loads(
                (output / "run-result.json").read_text(encoding="utf-8")
            )
            metrics = {
                metric["name"]: metric["value"]
                for metric in result["outcomes"]["metrics"]
            }
            self.assertEqual(metrics["corpus_cases"], 3)
            self.assertEqual(metrics["independent_fault_classes"], 6)
            self.assertEqual(metrics["baseline_acceptances"], 3)
            self.assertEqual(metrics["fault_variants"], 18)
            self.assertEqual(metrics["fault_rejections"], 18)
            self.assertEqual(len(result["provenance"]["cases"]), 21)
            validate_result(output / "run-result.json")
            validate_trace(output / "trace-event.json")


if __name__ == "__main__":
    unittest.main()
