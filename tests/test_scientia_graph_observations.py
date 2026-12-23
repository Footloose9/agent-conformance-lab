from __future__ import annotations

import json
from pathlib import Path
import unittest

from harness.adapter_contract import RunResult, RunStatus
from harness.scientia_graph import evaluate_scientia_graph_task
from harness.synthetic_benchmark import load_manifest


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks" / "scientia-graph-completion-v1" / "manifest.json"
OBSERVATIONS = (
    ROOT
    / "benchmarks"
    / "scientia-graph-completion-v1"
    / "local_observations_r001.json"
)


class ScientiaGraphObservationRegressionTests(unittest.TestCase):
    def test_recorded_local_observations_preserve_component_metrics(self) -> None:
        manifest = load_manifest(MANIFEST)
        fixture = json.loads(OBSERVATIONS.read_text(encoding="utf-8"))

        for observation in fixture["observations"]:
            task = next(
                task
                for task in manifest.tasks
                if task.task_id == observation["task_id"]
            )
            evaluation = evaluate_scientia_graph_task(
                manifest,
                task,
                RunResult(
                    run_id=observation["run_id"],
                    adapter_id="local.ollama",
                    adapter_revision="r001",
                    status=RunStatus.COMPLETED,
                    observation=observation["observed"],
                ),
            )

            self.assertTrue(evaluation.scoreable, observation["run_id"])
            self.assertEqual(
                evaluation.metrics,
                observation["expected_metrics"],
                observation["run_id"],
            )


if __name__ == "__main__":
    unittest.main()
