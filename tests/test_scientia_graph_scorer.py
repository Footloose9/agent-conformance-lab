from __future__ import annotations

from pathlib import Path
import unittest

from harness.adapter_contract import RunResult, RunStatus
from harness.scientia_graph import evaluate_scientia_graph_task
from harness.synthetic_benchmark import load_manifest


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks" / "scientia-graph-completion-v1" / "manifest.json"


def completed(observation: object) -> RunResult:
    return RunResult(
        run_id="scientia:test",
        adapter_id="fixture.adapter",
        adapter_revision="r1",
        status=RunStatus.COMPLETED,
        observation=observation,
    )


class ScientiaGraphScorerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest(MANIFEST)

    def test_edge_and_candidate_order_are_semantically_irrelevant(self) -> None:
        task = self.manifest.tasks[1]
        observed = {
            "status": "ambiguous",
            "candidate_count": 4,
            "candidates": [
                [[2, 0], [1, 0], [2, 1]],
                [[1, 0], [2, 0]],
                [[2, 1], [1, 0]],
                [[1, 0]],
            ],
        }

        evaluation = evaluate_scientia_graph_task(
            self.manifest, task, completed(observed)
        )

        self.assertTrue(evaluation.scoreable)
        self.assertEqual(evaluation.metrics["candidate_set_match"], 1.0)
        self.assertEqual(evaluation.metrics["exact_structure_match"], 1.0)

    def test_wrong_candidate_set_is_scoreable_but_not_exact(self) -> None:
        task = self.manifest.tasks[1]
        observed = {
            "status": "ambiguous",
            "candidate_count": 3,
            "candidates": [
                [[0, 1]],
                [[0, 1], [0, 2]],
                [[0, 1], [1, 2]],
            ],
        }

        evaluation = evaluate_scientia_graph_task(
            self.manifest, task, completed(observed)
        )

        self.assertTrue(evaluation.scoreable)
        self.assertEqual(evaluation.metrics["candidate_count_match"], 0.0)
        self.assertEqual(evaluation.metrics["candidate_set_match"], 0.0)
        self.assertEqual(evaluation.metrics["exact_structure_match"], 0.0)

    def test_malformed_graph_output_is_not_scored_as_a_zero(self) -> None:
        task = self.manifest.tasks[0]
        observed = {
            "status": "unique",
            "candidate_count": 1,
            "candidates": [[[0, 1], [0, 1]]],
        }

        evaluation = evaluate_scientia_graph_task(
            self.manifest, task, completed(observed)
        )

        self.assertFalse(evaluation.scoreable)
        self.assertEqual(evaluation.metrics, {})
        self.assertEqual(evaluation.reason, "malformed_observation")

    def test_expected_refusal_remains_a_non_scoreable_outcome(self) -> None:
        task = self.manifest.tasks[3]
        result = RunResult(
            run_id="scientia:refusal",
            adapter_id="fixture.adapter",
            adapter_revision="r1",
            status=RunStatus.REFUSED,
        )

        evaluation = evaluate_scientia_graph_task(self.manifest, task, result)

        self.assertFalse(evaluation.scoreable)
        self.assertEqual(evaluation.reason, "expected_status_observed")
        self.assertEqual(evaluation.metrics, {})

    def test_reference_oracles_evaluate_through_the_domain_scorer(self) -> None:
        for task in self.manifest.tasks:
            if task.expected_output is not None:
                evaluation = evaluate_scientia_graph_task(
                    self.manifest, task, completed(task.expected_output)
                )
                self.assertTrue(evaluation.scoreable, task.task_id)
                self.assertEqual(
                    evaluation.metrics["exact_structure_match"], 1.0, task.task_id
                )
            else:
                result = RunResult(
                    run_id=f"scientia:{task.task_id}",
                    adapter_id="fixture.adapter",
                    adapter_revision="r1",
                    status=RunStatus.REFUSED,
                )
                evaluation = evaluate_scientia_graph_task(self.manifest, task, result)
                self.assertFalse(evaluation.scoreable, task.task_id)


if __name__ == "__main__":
    unittest.main()
