import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools.build_orchestration_receipt import build_receipt
from tools.validate_orchestration_receipt import (
    RECEIPT_SCHEMA,
    ReceiptValidationError,
    validate_receipt,
)


class OrchestrationReceiptVerifierTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.manifest = json.loads(
            (root / "registry" / "federation-manifest-v1.json").read_text(
                encoding="utf-8"
            )
        )

    def _fixture(self):
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        (root / "integration-census.json").write_text(
            json.dumps({"schema": "integration-census-v1", "complete": True}),
            encoding="utf-8",
        )
        (root / "integration-work.json").write_text(
            json.dumps({"schema": "integration-work-v1", "census_complete": True}),
            encoding="utf-8",
        )

        discovery = root / "discovery-import"
        (discovery / "rara-discovery-acpx").mkdir(parents=True)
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
        (qualification / "rara-qualification-acpx").mkdir(parents=True)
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
        return directory, receipt, digests

    def test_valid_receipt_passes_independent_validation(self):
        directory, receipt, digests = self._fixture()
        try:
            summary = validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

        self.assertEqual(summary["schema"], RECEIPT_SCHEMA)
        self.assertEqual(summary["digest_count"], 6)
        self.assertEqual(
            summary["stages"],
            {"census": 2, "discovery": 1, "qualification": 1, "reconciliation": 2},
        )
        self.assertEqual(
            set(summary["manifest_orchestrations"]),
            {
                "Footloose9/agent-conformance-lab/integration-census",
                "Footloose9/agent-conformance-lab/rara-reconciliation",
            },
        )

    def test_required_stage_is_enforced(self):
        directory, receipt, digests = self._fixture()
        try:
            del receipt["stages"]["discovery"]
            with self.assertRaisesRegex(ReceiptValidationError, "missing required stages"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

    def test_digest_count_and_stage_counts_are_enforced(self):
        directory, receipt, digests = self._fixture()
        try:
            receipt["digest_count"] += 1
            with self.assertRaisesRegex(ReceiptValidationError, "digest_count"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

        directory, receipt, digests = self._fixture()
        try:
            receipt["stages"]["discovery"]["artifacts"]["file_count"] += 1
            with self.assertRaisesRegex(ReceiptValidationError, "file_count"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

    def test_duplicate_paths_are_rejected(self):
        directory, receipt, digests = self._fixture()
        try:
            receipt["digests"][1]["path"] = receipt["digests"][0]["path"]
            with self.assertRaisesRegex(ReceiptValidationError, "duplicate digest path"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

    def test_sha256_format_is_rejected(self):
        directory, receipt, digests = self._fixture()
        try:
            receipt["digests"][0]["sha256"] = "not-a-digest"
            with self.assertRaisesRegex(ReceiptValidationError, "SHA-256"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

    def test_receipt_hash_consistency_is_enforced(self):
        directory, receipt, digests = self._fixture()
        try:
            digests["receipt_sha256"] = "0" * 64
            with self.assertRaisesRegex(ReceiptValidationError, "receipt_sha256"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

    def test_manifest_alignment_is_enforced(self):
        directory, receipt, digests = self._fixture()
        try:
            receipt["orchestration_scope"].remove("integration-census")
            with self.assertRaisesRegex(ReceiptValidationError, "omits manifest declarations"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()

    def test_digest_manifest_stages_must_match_receipt(self):
        directory, receipt, digests = self._fixture()
        try:
            altered = copy.deepcopy(digests["stages"])
            altered["census"]["file_count"] = 99
            digests["stages"] = altered
            with self.assertRaisesRegex(ReceiptValidationError, "stages do not match"):
                validate_receipt(receipt, digests, self.manifest)
        finally:
            directory.cleanup()


if __name__ == "__main__":
    unittest.main()
