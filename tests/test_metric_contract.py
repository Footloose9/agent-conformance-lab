import math
import tempfile
import unittest
from pathlib import Path

from harness.adapter_contract import RunResult, RunStatus, validate_result
from harness.metric_contract import (
    MetricObservation,
    serialize_metric_mapping,
    validate_metric_mapping,
)
from harness.result_store import AppendOnlyResultStore


class MetricContractTests(unittest.TestCase):
    def test_legacy_numeric_metrics_remain_valid(self):
        self.assertEqual(validate_metric_mapping({"accuracy": 0.5}), [])
        self.assertEqual(serialize_metric_mapping({"accuracy": 0.5}), {"accuracy": 0.5})

    def test_typed_observation_preserves_unit_and_status(self):
        metrics = {
            "latency": MetricObservation(12.5, unit="ms"),
            "cost": {"value": None, "unit": "USD", "status": "missing"},
        }
        self.assertEqual(validate_metric_mapping(metrics), [])
        self.assertEqual(
            serialize_metric_mapping(metrics),
            {
                "latency": {"value": 12.5, "unit": "ms", "status": "observed"},
                "cost": {"value": None, "unit": "USD", "status": "missing"},
            },
        )

    def test_not_applicable_does_not_become_zero(self):
        metric = MetricObservation(None, unit="joule", status="not-applicable")
        self.assertEqual(validate_metric_mapping({"energy": metric}), [])
        self.assertNotEqual(serialize_metric_mapping({"energy": metric})["energy"]["value"], 0)

    def test_invalid_finite_and_status_values_are_rejected(self):
        self.assertTrue(validate_metric_mapping({"latency": math.nan}))
        self.assertTrue(
            validate_metric_mapping(
                {"latency": {"value": None, "status": "observed"}}
            )
        )
        self.assertTrue(
            validate_metric_mapping(
                {"latency": {"value": 1, "status": "missing"}}
            )
        )

    def test_typed_metrics_are_accepted_by_neutral_results(self):
        result = RunResult(
            "run-1",
            "adapter",
            "r1",
            RunStatus.COMPLETED,
            metrics={"latency": MetricObservation(3.0, unit="ms")},
        )
        self.assertEqual(validate_result(result), [])

    def test_typed_metrics_round_trip_through_result_store(self):
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            store.append(
                RunResult(
                    "run-1",
                    "adapter",
                    "r1",
                    RunStatus.COMPLETED,
                    metrics={
                        "latency": MetricObservation(3.0, unit="ms"),
                        "energy": {"value": None, "unit": "joule", "status": "not-applicable"},
                    },
                ),
                {
                    "source": "fixture",
                    "source_revision": "r1",
                    "observed_at": "t1",
                    "classification": "synthetic",
                },
                recorded_at="t2",
            )
            record = list(store.read())[0]
            self.assertEqual(
                record["result"]["metrics"],
                {
                    "latency": {"value": 3.0, "unit": "ms", "status": "observed"},
                    "energy": {
                        "value": None,
                        "unit": "joule",
                        "status": "not-applicable",
                    },
                },
            )


if __name__ == "__main__":
    unittest.main()
