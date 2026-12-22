from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.adapter_contract import RunResult, RunStatus
from harness.result_store import AppendOnlyResultStore, ResultStoreError
from harness.scorecard import build_scorecard


class ScorecardTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "results.jsonl"
        self.store = AppendOnlyResultStore(self.path)

    def append(self, status=RunStatus.COMPLETED, metrics=None, classification="synthetic",
               source="fixture", binding=None):
        provenance = {"source": source, "source_revision": "rev1",
                      "observed_at": "t1", "classification": classification}
        if binding is not None:
            provenance["execution_binding"] = binding
        return self.store.append(RunResult(
            "run", "adapter", "rev1", status,
            subject={"subject_id": "model", "source_revision": "rev2",
                     "private_description": "omit-me"},
            metrics={} if metrics is None else metrics,
            failures=({"detail": "omit-me"},) if status != RunStatus.COMPLETED else (),
            receipts={"detail": "omit-me"}, output_reference="omit-me"),
            provenance, recorded_at="t2")

    def test_preserves_order_status_source_and_zero_not_missing(self):
        first = self.append(metrics={"accuracy": 0.25})
        second = self.append(metrics={"accuracy": 1.0}, classification="imported",
                             source="other")
        third = self.append(RunStatus.REFUSED)
        fourth = self.append(metrics={"accuracy": 0})
        before = self.path.read_bytes()
        report = build_scorecard(self.path, expected_tip=fourth)
        rows = report["records"]
        self.assertEqual([row["record_id"] for row in rows],
                         [first, second, third, fourth])
        self.assertEqual([row["classification"] for row in rows],
                         ["synthetic", "imported", "synthetic", "synthetic"])
        self.assertEqual(rows[2]["reported_metrics"], {})
        self.assertEqual(rows[2]["failure_count"], 1)
        self.assertEqual(rows[3]["reported_metrics"], {"accuracy": 0})
        self.assertEqual(report["status_counts"]["refused"], 1)
        self.assertEqual(report["status_counts"]["completed"], 3)
        self.assertFalse(report["comparison_qualified"])
        self.assertFalse(report["publication_qualified"])
        self.assertTrue(report["expected_tip_matched"])
        self.assertNotIn("omit-me", json.dumps(report))
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(report, build_scorecard(self.path, expected_tip=fourth))

    def test_missing_empty_and_truncated_pinned_store(self):
        with self.assertRaises(ResultStoreError):
            build_scorecard(self.path)
        self.path.touch()
        self.assertEqual(build_scorecard(self.path)["record_count"], 0)
        self.assertIsNone(build_scorecard(self.path)["chain_tip"])
        first = self.append()
        original = self.path.read_bytes()
        second = self.append()
        self.path.write_bytes(original)
        self.assertEqual(build_scorecard(self.path)["chain_tip"], first)
        with self.assertRaises(ResultStoreError):
            build_scorecard(self.path, expected_tip=second)

    def test_chain_corruption_and_nonfinite_fail_closed(self):
        self.append(metrics={"accuracy": float("nan")})
        with self.assertRaisesRegex(ResultStoreError, "finite"):
            build_scorecard(self.path)
        self.path.write_text(self.path.read_text().replace("fixture", "tampered"),
                             encoding="utf-8")
        with self.assertRaisesRegex(ResultStoreError, "record_id"):
            build_scorecard(self.path)

    def test_declared_evaluation_separate_from_reported_metrics(self):
        evaluation = {"task_id": "fixture-task", "task_revision": "r1",
                      "scorer_id": "fixture-scorer", "scorer_revision": "r2",
                      "scoreable": True, "metrics": {"accuracy": 1.0}}
        self.append(metrics={"latency": 10}, binding={
            "revision": "content-v1", "evaluation": evaluation})
        row = build_scorecard(self.path)["records"][0]
        self.assertEqual(row["reported_metrics"], {"latency": 10})
        self.assertEqual(row["evaluation"]["declared_metrics"], {"accuracy": 1.0})
        self.assertFalse(row["evaluation"]["independently_verified"])

    def test_real_synthetic_fixture_projection_does_not_grant_comparison(self):
        from harness.synthetic_benchmark import (
            append_synthetic_fixture_evidence, load_manifest,
        )
        manifest = load_manifest(Path(__file__).resolve().parents[1] /
                                 "benchmarks/synthetic-v1/manifest.json")
        provenance = {"source": "synthetic", "source_revision": "r1",
                      "observed_at": "fixture", "classification": "reproduced"}
        ids = [append_synthetic_fixture_evidence(
            self.store, manifest, task, provenance, recorded_at="fixture")
            for task in ("structured.echo", "classification.fixed", "refusal.boundary")]
        report = build_scorecard(self.path, expected_tip=ids[-1])
        rows = report["records"]
        self.assertEqual([row["record_id"] for row in rows], ids)
        self.assertEqual(rows[0]["evaluation"]["declared_metrics"],
                         {"exact_structure_match": 1.0})
        self.assertEqual(rows[1]["evaluation"]["declared_metrics"],
                         {"exact_structure_match": 0.0})
        self.assertFalse(rows[2]["evaluation"]["declared_scoreable"])
        self.assertEqual(rows[2]["evaluation"]["declared_metrics"], {})
        self.assertFalse(report["comparison_qualified"])

    def test_malformed_evaluation_is_not_silently_accepted(self):
        self.append(binding={"revision": "content-v1", "evaluation": {}})
        with self.assertRaises(ResultStoreError):
            build_scorecard(self.path)


if __name__ == "__main__":
    unittest.main()
