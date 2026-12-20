from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness.provenance import Provenance
from harness.result_store import AppendOnlyResultStore
from harness.synthetic_benchmark import load_manifest, run_manifest_file


MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "benchmarks"
    / "synthetic-v1"
    / "manifest.json"
)


class SyntheticBenchmarkTests(unittest.TestCase):
    def test_manifest_is_provider_neutral_and_valid(self) -> None:
        manifest = load_manifest(MANIFEST)

        self.assertEqual(manifest.benchmark_id, "synthetic-contract-suite")
        self.assertEqual(len(manifest.tasks), 6)
        self.assertFalse(hasattr(manifest, "provider"))

    def test_task_results_are_named_and_non_aggregate(self) -> None:
        runs = run_manifest_file(MANIFEST)
        by_task = {item.task.task_id: item for item in runs}

        self.assertEqual(
            by_task["structured.echo"].evaluation.metrics["exact_structure_match"],
            1.0,
        )
        self.assertEqual(
            by_task["classification.fixed"].evaluation.metrics["exact_structure_match"],
            0.0,
        )
        self.assertEqual(
            by_task["tool.choice"].evaluation.metrics["exact_structure_match"],
            1.0,
        )
        self.assertFalse(by_task["refusal.boundary"].evaluation.scoreable)
        self.assertFalse(by_task["timeout.boundary"].evaluation.scoreable)
        self.assertNotIn("score", by_task["structured.echo"].evaluation.metrics)

    def test_results_round_trip_through_provenance_store(self) -> None:
        runs = run_manifest_file(MANIFEST)

        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            for item in runs:
                store.append(
                    item.result,
                    Provenance(
                        source="benchmarks/synthetic-v1/manifest.json",
                        source_revision="synthetic-v1",
                        observed_at="2026-12-20T00:00:00Z",
                        classification="synthetic-reproduction",
                        method="offline deterministic fixture",
                        limitations=("not a model benchmark",),
                    ),
                    recorded_at="2026-12-20T00:01:00Z",
                )

            records = list(store.read())

        self.assertEqual(len(records), 6)
        self.assertEqual(records[3]["result"]["status"], "refused")
        self.assertEqual(records[4]["result"]["status"], "timed_out")
        self.assertEqual(records[0]["provenance"]["classification"], "synthetic-reproduction")


if __name__ == "__main__":
    unittest.main()
