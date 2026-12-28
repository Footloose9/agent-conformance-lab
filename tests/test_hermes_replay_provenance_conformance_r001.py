import json
import unittest
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "hermes_replay_provenance_conformance_r001.json"
REQUIRED_EVENT_FIELDS = {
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


class HermesReplayProvenanceConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with FIXTURE.open(encoding="utf-8") as handle:
            cls.fixture = json.load(handle)

    def test_fixture_is_offline_and_versioned(self):
        self.assertEqual(
            self.fixture["schema"],
            "agent_conformance.hermes_replay_provenance.v1",
        )
        self.assertEqual(self.fixture["schema_version"], "1.0.0")
        self.assertFalse(self.fixture["run"]["provider_calls"])
        self.assertFalse(self.fixture["run"]["external_side_effects"])

    def test_event_envelopes_are_monotonic_and_causally_linked(self):
        events = self.fixture["events"]
        self.assertTrue(events)
        self.assertEqual(
            [event["sequence"] for event in events],
            list(range(1, len(events) + 1)),
        )
        self.assertEqual(len({event["event_id"] for event in events}), len(events))

        previous_id = None
        for event in events:
            self.assertTrue(REQUIRED_EVENT_FIELDS.issubset(event))
            self.assertEqual(event["route_identity"], self.fixture["run"]["route_identity"])
            self.assertEqual(event["schema_version"], self.fixture["schema_version"])
            self.assertEqual(event["causal_parent"], previous_id)
            previous_id = event["event_id"]

    def test_replay_cursor_returns_only_unseen_events(self):
        events = self.fixture["events"]
        replay = self.fixture["replay"]
        cursor_index = next(
            index for index, event in enumerate(events)
            if event["event_id"] == replay["cursor_event_id"]
        )
        replayed = events[cursor_index + 1 :]
        self.assertEqual(
            [event["event_id"] for event in replayed],
            replay["expected_event_ids"],
        )
        self.assertEqual(
            [event["sequence"] for event in replayed],
            replay["expected_sequences"],
        )
        self.assertGreater(replayed[0]["sequence"], replay["after_sequence"])
        self.assertEqual(
            len({event["event_id"] for event in replayed}),
            len(replayed),
        )

    def test_durable_receipts_anchor_side_effect_and_artifact(self):
        tool_event = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "tool.completed"
        )
        artifact_event = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "artifact.uploaded"
        )
        completed_event = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "run.completed"
        )
        self.assertTrue(tool_event["side_effect_receipt_id"])
        self.assertEqual(tool_event["delivery_state"], "durable")
        self.assertRegex(artifact_event["content_sha256"], r"^[0-9a-f]{64}$")
        self.assertGreater(artifact_event["content_size_bytes"], 0)
        self.assertTrue(artifact_event["artifact_identity"])
        self.assertEqual(artifact_event["delivery_state"], "durable")
        self.assertIn(artifact_event["event_id"], completed_event["evidence_refs"])
        self.assertEqual(
            completed_event["artifact_identity"],
            artifact_event["artifact_identity"],
        )

    def test_retries_are_idempotent(self):
        for case in self.fixture["retry_cases"]:
            if case["operation"] == "approval.submit":
                self.assertEqual(
                    case["first_receipt_id"], case["retry_receipt_id"]
                )
                self.assertEqual(case["new_side_effects"], 0)
            elif case["operation"] == "artifact.upload":
                self.assertEqual(
                    case["first_artifact_identity"],
                    case["retry_artifact_identity"],
                )
                self.assertEqual(case["new_artifacts"], 0)
            else:
                self.fail(f"unrecognized retry operation: {case['operation']}")

    def test_negative_cases_cannot_claim_completion(self):
        for case in self.fixture["negative_cases"]:
            self.assertFalse(case["completion_allowed"], case["case_id"])
        failed_tool = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "failed-tool-response-cannot-unlock-follow-up-anchor"
        )
        self.assertFalse(failed_tool["evidence_anchor_present"])
        local_only = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "local-only-file-cannot-satisfy-completion"
        )
        self.assertIsNone(local_only["artifact_identity"])
        self.assertEqual(local_only["delivery_state"], "undelivered")


if __name__ == "__main__":
    unittest.main()
