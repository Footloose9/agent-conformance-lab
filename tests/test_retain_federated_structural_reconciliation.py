import json
import tempfile
import unittest
from pathlib import Path

from tools.retain_federated_structural_reconciliation import retain


class FederatedStructuralReconciliationRetentionTests(unittest.TestCase):
    def report(self):
        return {
            "schema_version": (
                "public-integrity.federated-structural-artifact-reconciliation.v1"
            ),
            "status": "reconciled",
            "promotion_status": "not-promoted",
            "index_id": "synthetic",
            "source_revision": "a" * 40,
            "destination_revision": "b" * 40,
            "summary": {
                "entry_count": 2,
                "reconciled_count": 2,
                "failed_count": 0,
            },
        }

    def test_first_write_and_identical_replay_are_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "report.json"
            destination = root / "evidence"
            report.write_text(
                json.dumps(self.report(), indent=2) + "\n",
                encoding="utf-8",
            )
            first = retain(report, destination)
            second = retain(report, destination)
            self.assertEqual(first["status"], "created")
            self.assertEqual(second["status"], "reused")
            self.assertEqual(
                Path(first["report_path"]).read_bytes(), report.read_bytes()
            )

    def test_content_collision_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "report.json"
            destination = root / "evidence"
            report.write_text(
                json.dumps(self.report(), indent=2) + "\n",
                encoding="utf-8",
            )
            first = retain(report, destination)
            Path(first["report_path"]).write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "collision"):
                retain(report, destination)

    def test_unreconciled_report_is_not_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "report.json"
            value = self.report()
            value["summary"]["failed_count"] = 1
            report.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "failures"):
                retain(report, root / "evidence")


if __name__ == "__main__":
    unittest.main()
