import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "validate_run_result", ROOT / "tools" / "validate_run_result.py"
)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


def result(**overrides):
    value = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": "example-run-0001",
            "adapter_id": "example.adapter",
            "adapter_version": "0.1.0",
            "status": "success",
        },
        "subject": {
            "subject_id": "example.subject",
            "source_revision": "abc1234",
            "source_refs": ["https://example.com/source"],
        },
        "cohort": {
            "id": "example-cohort",
            "definition": "Exact fixture and evaluator cohort.",
        },
        "evaluator": {
            "kind": "deterministic",
            "id": "example-evaluator",
            "revision": "r1",
        },
        "outcomes": {
            "metrics": [
                {"name": "cases_passed", "value": 1, "status": "observed"}
            ],
            "failures": [],
            "artifacts": [],
        },
        "provenance": {
            "generated_by": "example-runner",
            "created_at": "2026-12-20T00:00:00Z",
            "replay_status": "replayable",
        },
    }
    value.update(overrides)
    return value


class RunResultValidatorTests(unittest.TestCase):
    def write_result(self, value):
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name) / "result.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        self.addCleanup(directory.cleanup)
        return path

    def test_success_result_passes(self):
        validator.validate_result(self.write_result(result()))

    def test_failure_requires_typed_failure(self):
        value = result()
        value["run"]["status"] = "timeout"
        with self.assertRaises(validator.ResultError):
            validator.validate_result(self.write_result(value))

    def test_failure_is_preserved_as_distinct_outcome(self):
        value = result()
        value["run"]["status"] = "timeout"
        value["outcomes"]["failures"] = [{
            "code": "EXECUTION_TIMEOUT",
            "class": "environment",
            "message": "The bounded execution window expired.",
        }]
        value["outcomes"]["metrics"] = []
        validator.validate_result(self.write_result(value))

    def test_success_requires_metric_or_artifact(self):
        value = result()
        value["outcomes"]["metrics"] = []
        with self.assertRaises(validator.ResultError):
            validator.validate_result(self.write_result(value))

    def test_source_reference_must_be_http(self):
        value = result()
        value["subject"]["source_refs"] = ["local/path"]
        with self.assertRaises(validator.ResultError):
            validator.validate_result(self.write_result(value))

    def test_secret_marker_fails(self):
        value = result()
        value["provenance"]["notes"] = "ghp_" + "A" * 40
        with self.assertRaises(validator.ResultError):
            validator.validate_result(self.write_result(value))


    def test_observation_receipts_are_validated(self):
        value = result()
        value["provenance"]["observation_receipts"] = [{
            "schema_version": "agent-conformance-lab.observation-receipt.v1",
            "source": "https://xrplcluster.com/",
            "source_method": "ledger",
            "captured_at_utc": "2026-12-29T03:45:00Z",
            "raw_response_sha256": "A" * 64,
            "pagination": "NOT_APPLICABLE",
            "ledger_index": 123,
            "ledger_hash": "B" * 64,
            "provider_reports_validated": True,
        }]
        validator.validate_result(self.write_result(value))

    def test_malformed_observation_receipt_fails_closed(self):
        value = result()
        value["provenance"]["observation_receipts"] = [{
            "schema_version": "agent-conformance-lab.observation-receipt.v1",
            "source": "https://xrplcluster.com/",
            "source_method": "ledger",
            "captured_at_utc": "2026-12-29T03:45:00Z",
            "raw_response_sha256": "not-a-digest",
            "pagination": "NOT_APPLICABLE",
        }]
        with self.assertRaises(validator.ResultError):
            validator.validate_result(self.write_result(value))


if __name__ == "__main__":
    unittest.main()
