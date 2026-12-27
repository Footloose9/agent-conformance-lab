import json
import tempfile
import unittest
from pathlib import Path

from tools.build_orchestration_receipt import build_receipt, write_outputs


class OrchestrationReceiptTests(unittest.TestCase):
    def test_receipt_hashes_all_stage_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "integration-census.json").write_text(
                json.dumps({"schema": "integration-census-v1", "complete": True}),
                encoding="utf-8",
            )
            (root / "integration-work.json").write_text(
                json.dumps({"schema": "integration-work-v1", "census_complete": True}),
                encoding="utf-8",
            )
            discovery = root / "discovery-import"
            discovery.mkdir()
            (discovery / "rara-discovery-acpx").mkdir()
            (discovery / "rara-discovery-acpx" / "discovery-acpx.json").write_text(
                json.dumps({"schema": "rara.discovery.v1"}), encoding="utf-8"
            )
            reconciliation = root / "reconciliation-evidence"
            reconciliation.mkdir()
            (reconciliation / ("a" * 64 + ".json")).write_text(
                json.dumps({"schema": "retained-reconciliation-v1"}), encoding="utf-8"
            )
            restoration = root / "rara-restoration-artifacts"
            restoration.mkdir()
            (restoration / "trial.json").write_text(
                json.dumps({"schema": "rara.restoration.v1"}), encoding="utf-8"
            )
            qualification = root / "qualification-import"
            qualification.mkdir()
            (qualification / "rara-qualification-acpx").mkdir()
            (qualification / "rara-qualification-acpx" / "record.json").write_text(
                json.dumps({"schema": "rara.qualification.v1"}), encoding="utf-8"
            )

            receipt, digests = build_receipt(
                repository="Footloose9/agent-conformance-lab",
                workflow="integration-census",
                run_id="123",
                run_attempt="1",
                head_sha="a" * 40,
                event="push",
                needs={"rara-reconcile": {"result": "success"}},
                census_files=[
                    root / "integration-census.json",
                    root / "integration-work.json",
                ],
                discovery_root=discovery,
                reconciliation_roots=[reconciliation, restoration],
                qualification_root=qualification,
            )
            self.assertEqual(receipt["schema"], "public-integrity.orchestration-receipt.v1")
            self.assertEqual(receipt["digest_count"], 6)
            self.assertEqual(
                {item["stage"] for item in receipt["digests"]},
                {"census", "discovery", "reconciliation", "qualification"},
            )
            self.assertEqual(digests["receipt_schema"], receipt["schema"])

            output = root / "orchestration-receipt.json"
            digest_output = root / "orchestration-digests.json"
            write_outputs(output, digest_output, receipt, digests)
            self.assertTrue(json.loads(output.read_text())["digests"])
            self.assertEqual(json.loads(digest_output.read_text())["receipt_sha256"], digests["receipt_sha256"])

    def test_missing_stage_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt, _ = build_receipt(
                repository="Footloose9/agent-conformance-lab",
                workflow="integration-census",
                run_id="123",
                run_attempt="1",
                head_sha="a" * 40,
                event="push",
                needs={},
                census_files=[],
                discovery_root=root / "missing-discovery",
                reconciliation_roots=[root / "missing-reconciliation"],
                qualification_root=root / "missing-qualification",
            )
            self.assertEqual(receipt["stages"]["discovery"]["artifacts"]["status"], "missing")
            self.assertEqual(receipt["stages"]["reconciliation"]["artifacts"]["missing-reconciliation"]["status"], "missing")
            self.assertEqual(receipt["stages"]["qualification"]["artifacts"]["status"], "missing")


if __name__ == "__main__":
    unittest.main()
