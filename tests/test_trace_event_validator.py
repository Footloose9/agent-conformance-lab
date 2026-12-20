import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "validate_trace_event", ROOT / "tools" / "validate_trace_event.py"
)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


def trace(**overrides):
    value = {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": "trace-0001",
            "run_id": "run-0001",
            "publication_status": "public-sanitized",
            "redaction_policy": "credentials and private content excluded",
        },
        "events": [
            {
                "event_id": "evt-001",
                "sequence": 1,
                "kind": "run-start",
                "timestamp": "2026-12-20T00:00:00Z",
                "status": "emitted",
                "actor": {"kind": "runner", "id": "example-runner"},
                "visibility": "public",
                "data": {"adapter_id": "example.adapter"},
            },
            {
                "event_id": "evt-002",
                "sequence": 2,
                "kind": "run-end",
                "timestamp": "2026-12-20T00:00:01Z",
                "status": "emitted",
                "actor": {"kind": "runner", "id": "example-runner"},
                "visibility": "public",
                "parent_event_id": "evt-001",
                "data": {"outcome": "success"},
            },
        ],
    }
    value.update(overrides)
    return value


class TraceValidatorTests(unittest.TestCase):
    def write_trace(self, value):
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name) / "trace.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        self.addCleanup(directory.cleanup)
        return path

    def test_valid_trace_passes(self):
        validator.validate_trace(self.write_trace(trace()))

    def test_sequences_must_be_contiguous(self):
        value = trace()
        value["events"][1]["sequence"] = 3
        with self.assertRaises(validator.TraceError):
            validator.validate_trace(self.write_trace(value))

    def test_parent_must_precede_child(self):
        value = trace()
        value["events"][0]["parent_event_id"] = "evt-002"
        with self.assertRaises(validator.TraceError):
            validator.validate_trace(self.write_trace(value))

    def test_public_trace_rejects_private_event(self):
        value = trace()
        value["events"][1]["visibility"] = "private"
        with self.assertRaises(validator.TraceError):
            validator.validate_trace(self.write_trace(value))

    def test_sensitive_key_fails(self):
        value = trace()
        value["events"][0]["data"]["api_key"] = "redacted"
        with self.assertRaises(validator.TraceError):
            validator.validate_trace(self.write_trace(value))

    def test_duplicate_event_id_fails(self):
        value = trace()
        value["events"][1]["event_id"] = "evt-001"
        with self.assertRaises(validator.TraceError):
            validator.validate_trace(self.write_trace(value))


if __name__ == "__main__":
    unittest.main()
