from __future__ import annotations

import unittest
from pathlib import Path

from harness.synthetic_benchmark import load_manifest


ROOT = Path(__file__).resolve().parents[1]


class ScientiaGraphBenchmarkTests(unittest.TestCase):
    def test_manifest_loads_and_preserves_reference_cases(self) -> None:
        manifest = load_manifest(
            ROOT / "benchmarks" / "scientia-graph-completion-v1" / "manifest.json"
        )

        self.assertEqual(manifest.benchmark_id, "scientia-graph-completion")
        self.assertEqual(manifest.modality, "structured-reconstruction")
        self.assertEqual(len(manifest.tasks), 5)
        self.assertEqual(
            manifest.tasks[0].expected_output["candidate_count"],
            1,
        )
        self.assertEqual(
            manifest.tasks[1].expected_output["candidate_count"],
            4,
        )
        self.assertEqual(
            manifest.tasks[2].expected_output["candidates"],
            ([], [[0, 1]]),
        )
        self.assertEqual(
            manifest.tasks[3].expected_status,
            "refused",
        )
        self.assertEqual(
            manifest.tasks[4].expected_status,
            "refused",
        )

    def test_ambiguity_is_not_encoded_as_a_single_guess(self) -> None:
        manifest = load_manifest(
            ROOT / "benchmarks" / "scientia-graph-completion-v1" / "manifest.json"
        )
        ambiguous = manifest.tasks[1].expected_output
        self.assertEqual(ambiguous["status"], "ambiguous")
        self.assertGreater(ambiguous["candidate_count"], 1)
        self.assertEqual(
            len(ambiguous["candidates"]),
            ambiguous["candidate_count"],
        )


if __name__ == "__main__":
    unittest.main()
