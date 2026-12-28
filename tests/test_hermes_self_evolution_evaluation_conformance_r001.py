import json
import unittest
from decimal import Decimal
from pathlib import Path


FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "hermes_self_evolution_evaluation_conformance_r001.json"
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


class HermesSelfEvolutionEvaluationConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with FIXTURE.open(encoding="utf-8") as handle:
            cls.fixture = json.load(handle)

    def test_fixture_is_offline_and_causally_monotonic(self):
        self.assertEqual(
            self.fixture["schema"],
            "agent_conformance.hermes_self_evolution_evaluation.v1",
        )
        self.assertFalse(self.fixture["run"]["provider_calls"])
        self.assertFalse(self.fixture["run"]["external_side_effects"])
        previous = None
        for sequence, event in enumerate(self.fixture["events"], start=1):
            self.assertEqual(event["sequence"], sequence)
            self.assertTrue(REQUIRED_FIELDS.issubset(event))
            self.assertEqual(event["causal_parent"], previous)
            self.assertEqual(
                event["route_identity"], self.fixture["run"]["route_identity"]
            )
            previous = event["event_id"]

    def test_candidate_transfer_is_evaluated_against_pinned_controls(self):
        experiment = self.fixture["experiment"]
        baseline = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "evaluation.baseline"
        )
        candidate = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "evaluation.candidate"
        )
        controls = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "evaluation.controls"
        )
        self.assertNotEqual(
            experiment["baseline_catalog_hash"],
            experiment["candidate_catalog_hash"],
        )
        self.assertEqual(baseline["split_id"], experiment["pinned_split_id"])
        self.assertEqual(candidate["split_id"], experiment["pinned_split_id"])
        self.assertEqual(baseline["model_route"], experiment["model_route"])
        self.assertEqual(candidate["model_route"], experiment["model_route"])
        self.assertGreater(
            Decimal(candidate["score"]), Decimal(baseline["score"])
        )
        self.assertEqual(controls["order_only_diagnostic"], "no improvement")
        self.assertEqual(controls["unrelated_edit_diagnostic"], "no improvement")

    def test_cost_receipts_reconcile(self):
        costs = [
            Decimal(event["cost_usd"])
            for event in self.fixture["events"]
            if "cost_usd" in event
        ]
        completed = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "experiment.completed"
        )
        self.assertEqual(sum(costs), Decimal(completed["total_cost_usd"]))
        self.assertEqual(
            Decimal("0.010000"),
            Decimal(
                next(
                    event for event in self.fixture["events"]
                    if event["event_type"] == "evaluation.baseline"
                )["cost_usd"]
            ),
        )

    def test_retries_are_idempotent_and_do_not_add_cost_or_experiments(self):
        for case in self.fixture["retry_cases"]:
            if case["operation"] == "candidate.evaluation":
                self.assertEqual(
                    case["first_receipt_id"], case["retry_receipt_id"]
                )
                self.assertEqual(case["new_cost_usd"], "0.000000")
            elif case["operation"] == "experiment.admission_after_recorder_loss":
                self.assertEqual(
                    case["first_experiment_id"], case["retry_experiment_id"]
                )
                self.assertEqual(case["new_experiments"], 0)
            else:
                self.fail(f"unknown retry operation: {case['operation']}")

    def test_stale_checkpoint_and_failed_evidence_are_non_authoritative(self):
        checkpoint = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "checkpoint.rejected"
        )
        evidence = next(
            event for event in self.fixture["events"]
            if event["event_type"] == "evidence.graded"
        )
        self.assertEqual(checkpoint["status"], "rejected")
        self.assertEqual(checkpoint["error_class"], "stale_checkpoint")
        self.assertNotEqual(
            checkpoint["checkpoint_catalog_hash"],
            checkpoint["expected_catalog_hash"],
        )
        self.assertFalse(evidence["evidence_credit_granted"])
        self.assertFalse(evidence["follow_up_anchor_created"])

    def test_negative_cases_reject_false_improvement_paths(self):
        for case in self.fixture["negative_cases"]:
            self.assertFalse(
                case["improvement_claim_allowed"],
                case["case_id"],
            )
        order_only = next(
            case for case in self.fixture["negative_cases"]
            if case["case_id"] == "order-only-selection-is-not-model-improvement"
        )
        self.assertGreater(
            Decimal(order_only["order_only_score"]),
            Decimal(order_only["model_transfer_score"]),
        )


if __name__ == "__main__":
    unittest.main()
