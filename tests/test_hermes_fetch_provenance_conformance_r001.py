import json
import unittest
from datetime import datetime
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "hermes_fetch_provenance_conformance_r001.json"
REQUIRED_FIELDS = {
    "event_id",
    "sequence",
    "event_type",
    "causal_parent",
    "route_identity",
    "schema_version",
    "status",
    "error_class",
    "content_sha256",
    "artifact_identity",
    "delivery_state",
}


class HermesFetchProvenanceConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with FIXTURE.open(encoding="utf-8") as handle:
            cls.fixture = json.load(handle)

    def test_fixture_is_offline_and_monotonic(self):
        self.assertEqual(
            self.fixture["schema"],
            "agent_conformance.hermes_fetch_provenance.v1",
        )
        self.assertFalse(self.fixture["run"]["provider_calls"])
        self.assertFalse(self.fixture["run"]["external_side_effects"])
        events = self.fixture["events"]
        self.assertEqual(
            [event["sequence"] for event in events],
            list(range(1, len(events) + 1)),
        )
        previous = None
        for event in events:
            self.assertTrue(REQUIRED_FIELDS.issubset(event))
            self.assertEqual(event["causal_parent"], previous)
            self.assertEqual(
                event["route_identity"], self.fixture["run"]["route_identity"]
            )
            previous = event["event_id"]

    def test_fetch_evidence_is_provider_honest_and_hash_bound(self):
        call = next(event for event in self.fixture["events"] if event["event_type"] == "tool.call")
        evidence = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "tool.evidence"
        )
        finding = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "finding.emitted"
        )
        self.assertEqual(evidence["tool_call_id"], call["tool_call_id"])
        self.assertEqual(evidence["url"], call["url"])
        self.assertIsNone(evidence["http_status"])
        self.assertEqual(evidence["provider_status"], "reported_success")
        self.assertRegex(evidence["content_sha256"], r"^[0-9a-f]{64}$")
        datetime.fromisoformat(evidence["retrieved_at"].replace("Z", "+00:00"))
        self.assertEqual(evidence["delivery_state"], "durable")
        self.assertIn(finding["finding_id"], evidence["finding_references"])
        self.assertIn(evidence["event_id"], finding["evidence_event_ids"])

    def test_completion_references_the_fetch_evidence(self):
        evidence = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "tool.evidence"
        )
        completed = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "run.completed"
        )
        self.assertIn(evidence["event_id"], completed["evidence_refs"])

    def test_negative_cases_reject_unverifiable_provenance(self):
        for case in self.fixture["negative_cases"]:
            self.assertFalse(case["completion_allowed"], case["case_id"])
        fabricated = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "provider-status-must-not-be-fabricated"
        )
        self.assertEqual(fabricated["http_status"], 200)
        self.assertFalse(fabricated["provider_exposes_http_status"])


if __name__ == "__main__":
    unittest.main()
