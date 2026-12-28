import json
import unittest
from pathlib import Path


FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "hermes_windows_runtime_conformance_r001.json"
)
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


class HermesWindowsRuntimeConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with FIXTURE.open(encoding="utf-8") as handle:
            cls.fixture = json.load(handle)

    def test_fixture_preserves_environment_and_is_not_a_resolution_claim(self):
        environment = self.fixture["environment"]
        self.assertEqual(environment["os"], "Windows")
        self.assertEqual(environment["statement_cache_mode"], "disabled")
        self.assertEqual(environment["pragma_quick_check"], "ok")
        self.assertFalse(environment["crash_resolution_claimed"])
        self.assertGreater(environment["worker_count"], 1)
        self.assertGreater(environment["profile_count"], 0)

    def test_events_are_monotonic_and_causally_linked(self):
        previous = None
        for sequence, event in enumerate(self.fixture["events"], start=1):
            self.assertEqual(event["sequence"], sequence)
            self.assertTrue(REQUIRED_FIELDS.issubset(event))
            self.assertEqual(event["causal_parent"], previous)
            self.assertEqual(
                event["route_identity"], self.fixture["run"]["route_identity"]
            )
            previous = event["event_id"]

    def test_worker_handoff_does_not_reuse_ended_cursor(self):
        ended = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "connection.lease_ended"
        )
        handoff = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "worker.handoff"
        )
        self.assertEqual(ended["lease_id"], handoff["previous_lease_id"])
        self.assertFalse(handoff["cursor_reused"])
        self.assertNotEqual(
            handoff["previous_lease_id"], handoff["next_lease_id"]
        )
        self.assertEqual(handoff["statement_cache_mode"], "disabled")

    def test_interruption_becomes_durable_unknown_and_recovery_holds(self):
        interrupted = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "run.interrupted"
        )
        held = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "recovery.held"
        )
        self.assertEqual(interrupted["status"], "unknown_execution")
        self.assertEqual(interrupted["side_effect_state"], "unknown")
        self.assertEqual(interrupted["error_class"], "native_gateway_crash")
        self.assertEqual(
            interrupted["execution_receipt_id"], held["execution_receipt_id"]
        )
        self.assertFalse(held["replayed"])
        self.assertFalse(held["admission_retried"])
        self.assertTrue(held["operator_resolution_required"])

    def test_negative_cases_reject_false_runtime_assurances(self):
        for case in self.fixture["negative_cases"]:
            self.assertFalse(case["completion_allowed"], case["case_id"])
        quick_check = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "quick-check-is-not-crash-resolution"
        )
        self.assertEqual(quick_check["pragma_quick_check"], "ok")
        self.assertTrue(quick_check["crash_resolution_claimed"])


if __name__ == "__main__":
    unittest.main()
