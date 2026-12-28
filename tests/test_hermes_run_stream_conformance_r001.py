import json
import unittest
from pathlib import Path


FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "hermes_run_stream_conformance_r001.json"
)
REQUIRED_FIELDS = {
    "event_id",
    "sse_id",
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
    "persisted_before_emit",
}


class HermesRunStreamConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with FIXTURE.open(encoding="utf-8") as handle:
            cls.fixture = json.load(handle)

    def test_stream_is_offline_and_monotonic(self):
        self.assertEqual(
            self.fixture["schema"],
            "agent_conformance.hermes_run_stream.v1",
        )
        self.assertFalse(self.fixture["run"]["provider_calls"])
        self.assertFalse(self.fixture["run"]["external_side_effects"])
        previous = None
        for sequence, event in enumerate(self.fixture["events"], start=1):
            self.assertEqual(event["sequence"], sequence)
            self.assertEqual(int(event["sse_id"]), sequence)
            self.assertTrue(REQUIRED_FIELDS.issubset(event))
            self.assertEqual(event["causal_parent"], previous)
            self.assertTrue(event["persisted_before_emit"])
            self.assertEqual(
                event["route_identity"], self.fixture["run"]["route_identity"]
            )
            previous = event["event_id"]

    def test_last_event_id_replays_only_unseen_events(self):
        events = self.fixture["events"]
        by_id = {event["event_id"]: event for event in events}
        by_sse_id = {event["sse_id"]: event for event in events}
        for subscriber in self.fixture["subscribers"]:
            cursor = int(subscriber["last_event_id"])
            replayed = [
                event for event in events if int(event["sse_id"]) > cursor
            ]
            self.assertEqual(
                [event["event_id"] for event in replayed],
                subscriber["expected_event_ids"],
            )
            self.assertTrue(
                all(int(event["sse_id"]) > cursor for event in replayed)
            )
            self.assertEqual(
                len({event["event_id"] for event in replayed}),
                len(replayed),
            )
            self.assertIn(subscriber["last_event_id"], by_sse_id)
            self.assertIn(
                subscriber["expected_event_ids"][-1], by_id
            )

    def test_subscribers_converge_on_same_terminal_event(self):
        terminal_id = self.fixture["stream"]["terminal_event_id"]
        self.assertEqual(
            self.fixture["events"][-1]["event_id"], terminal_id
        )
        self.assertTrue(self.fixture["events"][-1]["data"]["terminal"])
        for subscriber in self.fixture["subscribers"]:
            self.assertIn(terminal_id, subscriber["expected_event_ids"])

    def test_approval_retry_is_idempotent(self):
        for case in self.fixture["retry_cases"]:
            self.assertEqual(
                case["first_receipt_id"], case["retry_receipt_id"]
            )
            self.assertEqual(case["new_events"], 0)
            self.assertEqual(case["new_side_effects"], 0)

    def test_negative_cases_reject_unsafe_stream_claims(self):
        for case in self.fixture["negative_cases"]:
            self.assertFalse(case["completion_allowed"], case["case_id"])
        cursor_case = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "cursor-replay-must-not-duplicate-seen-event"
        )
        self.assertIn("stream-evt-003", cursor_case["replayed_event_ids"])
        terminal_case = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "terminal-event-must-remain-replayable"
        )
        self.assertTrue(terminal_case["reconnect_replay_excludes_terminal"])


if __name__ == "__main__":
    unittest.main()
