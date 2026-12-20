from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import tempfile
import sys
import unittest

from harness.adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
)
from harness.benchmark_contract import BenchmarkManifest, BenchmarkTask
from harness.benchmark_executor import (
    append_execution_evidence, execute_manifest, verify_execution_evidence,
)
from harness.result_store import AppendOnlyResultStore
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
    def test_content_binding_round_trip_uses_existing_result_store(self) -> None:
        manifest = load_manifest(MANIFEST)
        execution = execute_manifest(manifest, SyntheticBenchmarkAdapter)[0]
        self.assertIsNotNone(execution.binding)
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record_id = append_execution_evidence(store, manifest, execution,
                                                  provenance, recorded_at="fixture")
            verification = verify_execution_evidence(store, record_id, manifest,
                                                     execution.task.task_id)
            self.assertTrue(verification["content_binding_verified"])
            self.assertFalse(verification["execution_authenticity_verified"])
            self.assertFalse(verification["comparable"])
            self.assertEqual(verification["observation_digest"],
                             execution.binding.observation_digest)
            record = list(store.read())[0]
            self.assertNotIn("observation", record["result"])
            self.assertNotIn("input", record["provenance"]["execution_binding"])
            with self.assertRaises(ValueError):
                verify_execution_evidence(store, record_id, manifest, "classification.fixed")
            with self.assertRaises(ValueError):
                verify_execution_evidence(store, "sha256:" + "0" * 64,
                                          manifest, execution.task.task_id)
            modified = replace(manifest, tasks=(replace(execution.task,
                               expected_output={"different": True}),))
            with self.assertRaises(ValueError):
                verify_execution_evidence(store, record_id, modified, execution.task.task_id)
            # A raw append produces a valid hash chain, but no captured binding.
            unbound = store.append(execution.result, provenance, recorded_at="later")
            with self.assertRaisesRegex(ValueError, "no supported execution binding"):
                verify_execution_evidence(store, unbound, manifest, execution.task.task_id)
            # A valid new chain record cannot silently transplant old binding metadata.
            transplanted = store.append(replace(execution.result, metrics={"changed": 1.0}),
                                       record["provenance"], recorded_at="later")
            with self.assertRaisesRegex(ValueError, "differs from binding"):
                verify_execution_evidence(store, transplanted, manifest, execution.task.task_id)

    def test_execution_binding_refuses_altered_evaluation(self) -> None:
        manifest = load_manifest(MANIFEST)
        execution = execute_manifest(manifest, SyntheticBenchmarkAdapter)[0]
        changed = replace(execution, evaluation=replace(execution.evaluation,
                          metrics={"exact_structure_match": 0.0}))
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            with self.assertRaisesRegex(ValueError, "differs from captured binding"):
                append_execution_evidence(store, manifest, changed, provenance,
                                          recorded_at="fixture")
            self.assertFalse(store.path.exists())

    def test_request_mutation_does_not_create_a_binding(self) -> None:
        class MutatingAdapter(SyntheticBenchmarkAdapter):
            def prepare(self, request: RunRequest) -> None:
                request.task["input"]["altered"] = True

        manifest = load_manifest(MANIFEST)
        execution = execute_manifest(manifest, MutatingAdapter)[0]
        self.assertIsNone(execution.binding)

    def test_non_success_record_retains_unscored_evidence(self) -> None:
        manifest = load_manifest(MANIFEST)
        execution = next(item for item in execute_manifest(manifest, SyntheticBenchmarkAdapter)
                         if item.task.task_id == "refusal.boundary")
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record_id = append_execution_evidence(store, manifest, execution,
                                                  provenance, recorded_at="fixture")
            self.assertTrue(verify_execution_evidence(store, record_id, manifest,
                                                     execution.task.task_id)["content_binding_verified"])
            self.assertFalse(execution.evaluation.scoreable)
            self.assertIsNone(execution.binding.observation_digest)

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
