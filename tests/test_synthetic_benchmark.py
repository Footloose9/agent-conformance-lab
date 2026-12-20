from __future__ import annotations

from dataclasses import replace
import tempfile
import unittest
from pathlib import Path

from harness.provenance import Provenance
from harness.result_store import AppendOnlyResultStore
from harness.adapter_contract import RunStatus
from harness.benchmark_executor import execute_manifest
from harness.synthetic_benchmark import (
    SyntheticBenchmarkAdapter, append_synthetic_fixture_evidence,
    compare_synthetic_fixtures, load_manifest, run_manifest_file,
    verify_synthetic_replay,
)


MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "benchmarks"
    / "synthetic-v1"
    / "manifest.json"
)


class SyntheticBenchmarkTests(unittest.TestCase):
    def test_two_fixture_records_are_comparable_only_after_replay(self) -> None:
        manifest = load_manifest(MANIFEST)
        task_id = "classification.fixed"
        variant = {task_id: (RunStatus.COMPLETED, {"label": "class-a"})}
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            left = append_synthetic_fixture_evidence(
                store, manifest, task_id, provenance, recorded_at="first")
            right = append_synthetic_fixture_evidence(
                store, manifest, task_id, provenance, recorded_at="second",
                task_behaviors=variant)
            decision = compare_synthetic_fixtures(store, left, right, manifest,
                                                  task_id, right_behaviors=variant)
            self.assertTrue(decision.comparable)
            self.assertEqual(decision.scope, "synthetic-fixture-only")
            self.assertEqual(decision.left.metrics, {"exact_structure_match": 0.0})
            self.assertEqual(decision.right.metrics, {"exact_structure_match": 1.0})
            self.assertNotEqual(decision.left.fixture_digest, decision.right.fixture_digest)
            self.assertFalse(compare_synthetic_fixtures(
                store, left, right, manifest, task_id).comparable)
            self.assertFalse(compare_synthetic_fixtures(
                store, left, left, manifest, task_id).comparable)
            alternate = {task_id: (RunStatus.COMPLETED, {"label": "class-c"})}
            self.assertFalse(compare_synthetic_fixtures(
                store, left, right, manifest, task_id, left_behaviors=alternate,
                right_behaviors=variant).comparable)

    def test_replay_qualifies_status_evidence_but_does_not_score_it(self) -> None:
        manifest = load_manifest(MANIFEST)
        task_id = "refusal.boundary"
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            left = append_synthetic_fixture_evidence(
                store, manifest, task_id, provenance, recorded_at="first")
            right = append_synthetic_fixture_evidence(
                store, manifest, task_id, provenance, recorded_at="second")
            self.assertFalse(verify_synthetic_replay(store, left, manifest, task_id).scoreable)
            decision = compare_synthetic_fixtures(store, left, right, manifest, task_id)
            self.assertFalse(decision.comparable)
            self.assertEqual(decision.reasons, ("non-scoreable outcome",))
            self.assertEqual(decision.left.metrics, {})

    def test_strict_oracle_catches_coercive_equality(self) -> None:
        manifest = load_manifest(MANIFEST)
        task = replace(manifest.tasks[0], expected_output={"answer": True})
        manifest = replace(manifest, tasks=(task,))
        variant = {task.task_id: (RunStatus.COMPLETED, {"answer": 1})}
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record = append_synthetic_fixture_evidence(
                store, manifest, task.task_id, provenance, recorded_at="first",
                task_behaviors=variant)
            with self.assertRaisesRegex(ValueError, "scorer differs"):
                verify_synthetic_replay(store, record, manifest, task.task_id,
                                        task_behaviors=variant)

    def test_replay_refuses_self_consistent_forged_observation_digest(self) -> None:
        manifest = load_manifest(MANIFEST)
        task = manifest.tasks[0]
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record = append_synthetic_fixture_evidence(
                store, manifest, task.task_id, provenance, recorded_at="first")
            original = list(store.read())[0]
            fake_provenance = dict(original["provenance"])
            fake_binding = dict(fake_provenance["execution_binding"])
            fake_binding["observation_digest"] = "sha256:" + "0" * 64
            fake_provenance["execution_binding"] = fake_binding
            result = execute_manifest(manifest, SyntheticBenchmarkAdapter)[0].result
            forged = store.append(result, fake_provenance, recorded_at="second")
            self.assertNotEqual(forged, record)
            self.assertEqual(len(list(store.read())), 2)
            with self.assertRaisesRegex(ValueError, "replay differs"):
                verify_synthetic_replay(store, forged, manifest, task.task_id)

    def test_unqualified_scorer_is_not_executed_as_qualified_fixture(self) -> None:
        manifest = replace(load_manifest(MANIFEST), scorer_revision="unreviewed")
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            with self.assertRaisesRegex(ValueError, "scorer is not independently qualified"):
                append_synthetic_fixture_evidence(
                    store, manifest, manifest.tasks[0].task_id, provenance,
                    recorded_at="fixture")
            self.assertFalse(store.path.exists())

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
