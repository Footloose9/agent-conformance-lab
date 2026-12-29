import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.verify_federated_structural_evidence_index import verify


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "portfolio-ledger/federated-structural-evidence-index-20261229.json"


class FederatedStructuralEvidenceIndexTests(unittest.TestCase):
    def setUp(self):
        self.index = json.loads(INDEX.read_text(encoding="utf-8"))

    def test_exact_cross_family_index_passes(self):
        verify(self.index)

    def test_source_revision_mutation_fails_closed(self):
        mutated = copy.deepcopy(self.index)
        mutated["source"]["revision"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "source revision mismatch"):
            verify(mutated)

    def test_workflow_conclusion_mutation_fails_closed(self):
        mutated = copy.deepcopy(self.index)
        mutated["entries"][0]["workflow"]["conclusion"] = "failure"
        with self.assertRaisesRegex(ValueError, "workflow conclusion"):
            verify(mutated)

    def test_metric_mutation_fails_closed(self):
        mutated = copy.deepcopy(self.index)
        mutated["entries"][1]["metrics"]["fault_rejections"] = 17
        with self.assertRaisesRegex(ValueError, "metric invariant"):
            verify(mutated)

    def test_cli_reads_durable_index(self):
        completed = subprocess.run(
            [
                sys.executable,
                "tools/verify_federated_structural_evidence_index.py",
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertIn("FEDERATED EVIDENCE INDEX VALID", completed.stdout)


if __name__ == "__main__":
    unittest.main()
