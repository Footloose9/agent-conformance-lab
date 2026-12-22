from __future__ import annotations

from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from harness.adapter_contract import RunStatus, validate_result
from harness.result_store import AppendOnlyResultStore
from harness.synthetic_benchmark import load_manifest
from harness.structural_state_fixture import (
    StructuralState,
    execute_structural_case,
    execute_structural_manifest,
    append_structural_fixture_evidence,
    load_structural_manifest,
    load_structural_benchmark_manifest,
    trace_to_normalized_events,
    trace_to_run_result,
    verify_structural_fixture_replay,
)


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks" / "structural-state-v1" / "manifest.json"
TRACE_VALIDATOR = ROOT / "tools" / "validate_trace_event.py"


def projected(trace):
    value = trace.to_mapping()
    for key in ("schema_revision", "state_digest", "operation_revision", "trace_digest", "operations"):
        value.pop(key, None)
    if "error" in value:
        value["error"] = {"code": value["error"]["code"]}
    return value


class StructuralStateFixtureTests(unittest.TestCase):
    def test_manifest_loads_and_cases_have_expected_projection(self):
        cases = load_structural_manifest(MANIFEST)
        self.assertEqual(len(cases), 6)
        self.assertEqual(
            tuple(case["task_id"] for case in cases),
            (
                "lookup.calc.sub",
                "lookup.calc.counterfactual",
                "halt.clarify",
                "halt.residual",
                "out-of-scope.external-action",
                "reject.unknown-table",
            ),
        )

        for case in cases:
            trace = execute_structural_case(case["state"], case["operations"])
            expected = case["expected_output"]
            self.assertEqual(projected(trace), expected)

    def test_counterfactual_state_changes_binding_and_output(self):
        cases = load_structural_manifest(MANIFEST)
        baseline = execute_structural_case(cases[0]["state"], cases[0]["operations"])
        counterfactual = execute_structural_case(cases[1]["state"], cases[1]["operations"])

        self.assertEqual(baseline.status, "OK")
        self.assertEqual(counterfactual.status, "OK")
        self.assertEqual(baseline.outputs[0]["value"], 2.3)
        self.assertEqual(counterfactual.outputs[0]["value"], 1.6)
        self.assertNotEqual(baseline.state_digest, counterfactual.state_digest)
        self.assertNotEqual(baseline.trace_digest, counterfactual.trace_digest)

    def test_explicit_halts_are_not_numeric_failures(self):
        cases = load_structural_manifest(MANIFEST)
        for index, status in ((2, "HALT_CLARIFY"), (3, "HALT_RESIDUAL"),
                              (4, "OUT_OF_SCOPE")):
            trace = execute_structural_case(cases[index]["state"], cases[index]["operations"])
            result = trace_to_run_result(
                trace, run_id=f"fixture:{status}", state=cases[index]["state"]
            )
            self.assertEqual(trace.status, status)
            self.assertEqual(result.status, RunStatus.REFUSED)
            self.assertEqual(result.receipts["structural_status"], status)
            self.assertEqual(validate_result(result), [])

    def test_unknown_table_is_a_typed_execution_error(self):
        case = load_structural_manifest(MANIFEST)[5]
        trace = execute_structural_case(case["state"], case["operations"])
        result = trace_to_run_result(trace, run_id="fixture:error", state=case["state"])

        self.assertEqual(trace.status, "ERROR")
        self.assertEqual(trace.error["code"], "UNKNOWN_TABLE")
        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.failures[0]["kind"], "structural_error")
        self.assertEqual(validate_result(result), [])

    def test_malformed_operation_is_rejected_without_partial_success(self):
        state = StructuralState.from_mapping(
            {
                "schema_revision": "fixture-v1",
                "tables": {"t": {"k": {"id": "k", "value": 4}}},
            }
        )
        trace = execute_structural_case(
            state,
            [
                {
                    "op": "LOOKUP",
                    "dst": "r0",
                    "table": "t",
                    "key_col": "id",
                    "key_val": "k",
                    "fields": ["value"],
                },
                {
                    "op": "CALC",
                    "dst": "r1",
                    "function": "RATIO",
                    "left": {"register": "r0", "field": "value"},
                    "right": {"literal": 0},
                },
                {"op": "EMIT", "source": {"register": "r1"}},
            ],
        )
        self.assertEqual(trace.status, "ERROR")
        self.assertEqual(trace.error["code"], "DIVISION_BY_ZERO")
        self.assertEqual(trace.outputs, ())

    def test_lookup_rejects_key_column_mismatch(self):
        state = StructuralState.from_mapping(
            {
                "schema_revision": "fixture-v1",
                "tables": {"t": {"k": {"id": "different", "value": 4}}},
            }
        )
        trace = execute_structural_case(
            state,
            [{
                "op": "LOOKUP",
                "dst": "r0",
                "table": "t",
                "key_col": "id",
                "key_val": "k",
                "fields": ["value"],
            }],
        )
        self.assertEqual(trace.status, "ERROR")
        self.assertEqual(trace.error["code"], "KEY_MISMATCH")

    def test_normalized_trace_passes_existing_validator(self):
        trace = execute_structural_case(
            load_structural_manifest(MANIFEST)[0]["state"],
            load_structural_manifest(MANIFEST)[0]["operations"],
        )
        document = trace_to_normalized_events(trace, run_id="fixture:trace")
        self.assertEqual(document["trace"]["publication_status"], "public-sanitized")
        self.assertEqual(len(document["events"]), 4)

        spec = importlib.util.spec_from_file_location("trace_validator", TRACE_VALIDATOR)
        self.assertIsNotNone(spec)
        assert spec is not None and spec.loader is not None
        validator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(validator)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            validator.validate_trace(path)

    def test_manifest_runs_through_neutral_adapter_and_binds_each_case(self):
        executions = execute_structural_manifest(MANIFEST)
        self.assertEqual(len(executions), 6)
        by_task = {item.task.task_id: item for item in executions}
        self.assertEqual(
            by_task["lookup.calc.sub"].evaluation.metrics["exact_structure_match"],
            1.0,
        )
        self.assertEqual(
            by_task["lookup.calc.counterfactual"].evaluation.metrics["exact_structure_match"],
            1.0,
        )
        for task_id in ("halt.clarify", "halt.residual", "out-of-scope.external-action",
                        "reject.unknown-table"):
            self.assertIsNotNone(by_task[task_id].binding)
            self.assertFalse(by_task[task_id].evaluation.scoreable)
            self.assertEqual(by_task[task_id].evaluation.metrics, {})
        self.assertEqual(
            by_task["reject.unknown-table"].result.receipts["structural_status"],
            "ERROR",
        )

    def test_structural_result_round_trip_replays_without_authenticity_claim(self):
        manifest = load_structural_benchmark_manifest(MANIFEST)
        provenance = {
            "source": "benchmarks/structural-state-v1/manifest.json",
            "source_revision": "r1",
            "observed_at": "fixture:offline",
            "classification": "synthetic-reproduction",
            "method": "dependency-free structural adapter replay",
            "limitations": ["not a model or provider benchmark"],
        }
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record_id = append_structural_fixture_evidence(
                store, manifest, "lookup.calc.sub", provenance,
                recorded_at="fixture:recorded",
            )
            verification = verify_structural_fixture_replay(
                store, record_id, manifest, "lookup.calc.sub",
                expected_provenance_fields={"source_revision": "r1"},
            )
            self.assertTrue(verification["content_binding_verified"])
            self.assertTrue(verification["fixture_replay_verified"])
            self.assertFalse(verification["execution_authenticity_verified"])
            self.assertFalse(verification["comparable"])
            record = list(store.read())[0]
            self.assertNotIn("observation", record["result"])
            self.assertEqual(record["provenance"]["source_revision"], "r1")

    def test_structural_replay_rejects_wrong_task_pin(self):
        manifest = load_manifest(MANIFEST)
        provenance = {
            "source": "benchmarks/structural-state-v1/manifest.json",
            "source_revision": "r1",
            "observed_at": "fixture:offline",
            "classification": "synthetic-reproduction",
        }
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            record_id = append_structural_fixture_evidence(
                store, manifest, "lookup.calc.sub", provenance,
                recorded_at="fixture:recorded",
            )
            with self.assertRaises(ValueError):
                verify_structural_fixture_replay(
                    store, record_id, manifest, "lookup.calc.counterfactual",
                )

    def test_structural_evidence_rejects_unpinned_manifest(self):
        manifest = load_manifest(MANIFEST)
        altered = replace(manifest, scorer_id="exact-structure-match")
        provenance = {
            "source": "benchmarks/structural-state-v1/manifest.json",
            "source_revision": "r1",
            "observed_at": "fixture:offline",
            "classification": "synthetic-reproduction",
        }
        with tempfile.TemporaryDirectory() as directory:
            store = AppendOnlyResultStore(Path(directory) / "results.jsonl")
            with self.assertRaises(ValueError):
                append_structural_fixture_evidence(
                    store, altered, "lookup.calc.sub", provenance,
                    recorded_at="fixture:recorded",
                )
            self.assertFalse(store.path.exists())

    def test_credential_like_state_is_rejected(self):
        with self.assertRaises(ValueError):
            StructuralState.from_mapping(
                {
                    "schema_revision": "fixture-v1",
                    "tables": {
                        "t": {"k": {"id": "k", "api_key": "not-a-real-key"}}
                    },
                }
            )


if __name__ == "__main__":
    unittest.main()
