from __future__ import annotations

from pathlib import Path
import sys
import unittest

from harness.adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
)
from harness.benchmark_contract import BenchmarkManifest, BenchmarkTask
from harness.benchmark_executor import execute_manifest
from harness.local_process_adapter import LocalProcessAdapter, LocalProcessConfig
from harness.synthetic_benchmark import SyntheticBenchmarkAdapter, load_manifest


MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "benchmarks"
    / "synthetic-v1"
    / "manifest.json"
)


def simple_manifest() -> BenchmarkManifest:
    return BenchmarkManifest(
        benchmark_id="executor-fixture",
        benchmark_revision="r1",
        modality="structured-data",
        scorer_id="exact-structure-match",
        scorer_revision="r1",
        tasks=(
            BenchmarkTask(
                task_id="echo",
                task_revision="r1",
                input={"value": "x"},
                expected_output={"answer": "x"},
                resource_limits={"timeout_seconds": 2},
            ),
        ),
    )


class ObservationlessAdapter:
    def discover(self) -> AdapterDescriptor:
        return AdapterDescriptor(
            adapter_id="observationless",
            adapter_revision="r1",
            transport_family="fixture",
        )

    def prepare(self, request: RunRequest) -> None:
        pass

    def execute(self, request: RunRequest) -> RunResult:
        return RunResult(
            run_id=request.run_id,
            adapter_id="observationless",
            adapter_revision="r1",
            status=RunStatus.COMPLETED,
        )

    def collect(self, result: RunResult) -> RunResult:
        return result

    def close(self) -> None:
        pass


class GenericBenchmarkExecutorTests(unittest.TestCase):
    def test_synthetic_manifest_runs_through_generic_executor(self) -> None:
        manifest = load_manifest(MANIFEST)
        executions = execute_manifest(manifest, SyntheticBenchmarkAdapter)

        by_task = {item.task.task_id: item for item in executions}
        self.assertEqual(len(executions), 6)
        self.assertEqual(
            by_task["structured.echo"].evaluation.metrics["exact_structure_match"],
            1.0,
        )
        self.assertEqual(
            by_task["classification.fixed"].evaluation.metrics["exact_structure_match"],
            0.0,
        )
        self.assertFalse(by_task["refusal.boundary"].evaluation.scoreable)
        self.assertFalse(hasattr(executions, "aggregate"))

    def test_local_process_adapter_can_feed_task_scorer(self) -> None:
        source = (
            "import json,sys; "
            "payload=json.load(sys.stdin); "
            "print(json.dumps({'answer': payload['task']['input']['value']}))"
        )

        def factory() -> LocalProcessAdapter:
            return LocalProcessAdapter(
                LocalProcessConfig(
                    command=(sys.executable, "-c", source),
                    subject={"model_id": "fixture-process", "model_revision": "r1"},
                    allow_execution=True,
                )
            )

        execution = execute_manifest(simple_manifest(), factory)[0]

        self.assertEqual(execution.result.status, RunStatus.COMPLETED)
        self.assertEqual(execution.result.observation, {"answer": "x"})
        self.assertTrue(execution.evaluation.scoreable)
        self.assertEqual(
            execution.evaluation.metrics["exact_structure_match"],
            1.0,
        )

    def test_observationless_completed_run_is_not_scored_as_zero(self) -> None:
        execution = execute_manifest(simple_manifest(), ObservationlessAdapter)[0]

        self.assertFalse(execution.evaluation.scoreable)
        self.assertEqual(execution.evaluation.metrics, {})
        self.assertEqual(execution.evaluation.reason, "observation_unavailable")

    def test_status_outcomes_remain_non_scoreable(self) -> None:
        manifest = BenchmarkManifest(
            benchmark_id="status-fixture",
            benchmark_revision="r1",
            modality="structured-data",
            scorer_id="exact-structure-match",
            scorer_revision="r1",
            tasks=(
                BenchmarkTask(
                    task_id="refusal",
                    task_revision="r1",
                    input={},
                    expected_status="refused",
                ),
            ),
        )

        class RefusingAdapter(SyntheticBenchmarkAdapter):
            def __init__(self) -> None:
                super().__init__({"refusal": (RunStatus.REFUSED, None)})

        execution = execute_manifest(manifest, RefusingAdapter)[0]

        self.assertFalse(execution.evaluation.scoreable)
        self.assertEqual(execution.evaluation.reason, "expected_status_observed")


if __name__ == "__main__":
    unittest.main()
