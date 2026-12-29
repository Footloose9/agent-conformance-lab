import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "validate_observation_receipt", ROOT / "tools" / "validate_observation_receipt.py"
)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


def receipt(**overrides):
    value = {
        "schema_version": "agent-conformance-lab.observation-receipt.v1",
        "source": "https://xrplcluster.com/",
        "source_method": "account_lines",
        "captured_at_utc": "2026-12-29T03:45:00Z",
        "raw_response_sha256": "A" * 64,
        "pagination": "COMPLETE",
        "ledger_index": 123,
        "ledger_hash": "B" * 64,
        "provider_reports_validated": True,
    }
    value.update(overrides)
    return value


class ObservationReceiptValidatorTests(unittest.TestCase):
    def write_receipt(self, value):
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name) / "receipt.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        self.addCleanup(directory.cleanup)
        return path

    def test_provider_receipt_passes(self):
        validator.validate_receipt(receipt())

    def test_ledger_binding_is_all_or_nothing(self):
        value = receipt()
        del value["ledger_hash"]
        with self.assertRaises(validator.ReceiptError):
            validator.validate_receipt(value)

    def test_boolean_ledger_index_is_not_an_integer(self):
        value = receipt(ledger_index=True)
        with self.assertRaises(validator.ReceiptError):
            validator.validate_receipt(value)

    def test_digest_shape_is_strict(self):
        value = receipt(raw_response_sha256="not-a-digest")
        with self.assertRaises(validator.ReceiptError):
            validator.validate_receipt(value)

    def test_capture_must_be_explicit_utc(self):
        value = receipt(captured_at_utc="2026-12-29T03:45:00-05:00")
        with self.assertRaises(validator.ReceiptError):
            validator.validate_receipt(value)

    def test_source_userinfo_is_rejected(self):
        value = receipt(source="https://user:password@example.com/observation")
        with self.assertRaises(validator.ReceiptError):
            validator.validate_receipt(value)

    def test_unknown_or_credential_fields_are_rejected(self):
        value = receipt(api_key="redacted")
        with self.assertRaises(validator.ReceiptError):
            validator.validate_receipt(value)

    def test_high_confidence_secret_marker_is_rejected(self):
        value = receipt(source_method="-----BEGIN PRIVATE KEY-----")
        with self.assertRaises(validator.ReceiptError):
            validator.validate_receipt(value)

    def test_file_entrypoint_passes(self):
        validator.validate_receipt_file(self.write_receipt(receipt()))


if __name__ == "__main__":
    unittest.main()
