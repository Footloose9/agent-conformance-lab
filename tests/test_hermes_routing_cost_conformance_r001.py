import json
import unittest
from decimal import Decimal
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "hermes_routing_cost_conformance_r001.json"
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


class HermesRoutingCostConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with FIXTURE.open(encoding="utf-8") as handle:
            cls.fixture = json.load(handle)

    def test_fixture_is_offline_and_monotonic(self):
        self.assertEqual(
            self.fixture["schema"],
            "agent_conformance.hermes_routing_cost.v1",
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

    def test_provider_and_alias_resolution_are_explicit(self):
        request = self.fixture["route_request"]
        resolved = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "route.resolved"
        )
        self.assertEqual(request["requested_model"], resolved["requested_model"])
        self.assertIsNone(request["requested_provider"])
        self.assertEqual(resolved["inferred_provider"], "anthropic")
        self.assertEqual(resolved["canonical_model"], "claude-opus-4-20250514")
        self.assertEqual(
            resolved["resolution_source"],
            "provider_inference+model_alias",
        )
        self.assertTrue(resolved["pricing_snapshot_id"])

    def test_usage_and_budget_reconcile_exactly(self):
        usage = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "usage.recorded"
        )
        budget = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "budget.reconciled"
        )
        input_cost = (
            Decimal(usage["input_tokens"])
            * Decimal(usage["input_rate_usd_per_token"])
        )
        output_cost = (
            Decimal(usage["output_tokens"])
            * Decimal(usage["output_rate_usd_per_token"])
        )
        self.assertEqual(input_cost, Decimal(usage["input_cost_usd"]))
        self.assertEqual(output_cost, Decimal(usage["output_cost_usd"]))
        self.assertEqual(
            input_cost + output_cost,
            Decimal(usage["total_cost_usd"]),
        )
        self.assertEqual(
            sum(Decimal(item) for item in budget["line_item_costs_usd"]),
            Decimal(budget["reconciled_total_cost_usd"]),
        )
        self.assertEqual(
            Decimal(budget["budget_before_usd"])
            - Decimal(budget["reconciled_total_cost_usd"]),
            Decimal(budget["budget_after_usd"]),
        )
        self.assertEqual(usage["route_attempt_id"], budget["route_attempt_id"])

    def test_fallback_does_not_overwrite_primary_receipt(self):
        usage = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "usage.recorded"
        )
        fallback = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "route.fallback"
        )
        self.assertNotEqual(
            usage["route_attempt_id"], fallback["route_attempt_id"]
        )
        self.assertEqual(
            fallback["parent_route_attempt_id"], usage["route_attempt_id"]
        )
        self.assertEqual(fallback["status"], "not_used")

    def test_negative_cases_reject_silent_or_invented_costs(self):
        for case in self.fixture["negative_cases"]:
            self.assertFalse(case["completion_allowed"], case["case_id"])
        unresolved = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "unresolved-alias-must-not-report-zero"
        )
        self.assertEqual(unresolved["reported_total_cost_usd"], "0.000000")
        self.assertEqual(unresolved["pricing_status"], "unresolved")
        missing_usage = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "missing-usage-must-not-invent-tokens"
        )
        self.assertIsNone(missing_usage["input_tokens"])
        self.assertIsNone(missing_usage["output_tokens"])
        self.assertEqual(missing_usage["cost_status"], "unknown")


if __name__ == "__main__":
    unittest.main()
