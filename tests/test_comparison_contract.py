from __future__ import annotations

import unittest

from harness.adapter_contract import RunResult, RunStatus
from harness.comparison_contract import (
    ComparisonContext,
    compare_results,
    validate_context,
)


def context(**changes: object) -> ComparisonContext:
    values: dict[str, object] = {
        "benchmark_id": "suite",
        "benchmark_revision": "r1",
        "task_id": "task-1",
        "task_revision": "r1",
        "modality": "structured-data",
        "scorer_id": "exact",
        "scorer_revision": "r1",
        "prompt_settings": {"template_revision": "p1"},
        "generation_settings": {"temperature": 0},
        "tool_policy": {"tools": "none"},
        "adapter_behavior": {"normalization_revision": "n1"},
        "execution_environment": {"os_family": "test"},
        "aggregation_policy": {"aggregate": False},
    }
    values.update(changes)
    return ComparisonContext(**values)


def result(subject: dict[str, object] | None = None) -> RunResult:
    return RunResult(
        run_id="run",
        adapter_id="adapter",
        adapter_revision="r1",
        status=RunStatus.COMPLETED,
        subject={"model_id": "m", "model_revision": "r1"} if subject is None else subject,
    )


class ComparisonContractTests(unittest.TestCase):
    def test_aligned_distinct_subjects_do_not_grant_comparability(self) -> None:
        decision = compare_results(
            result({"model_id": "a", "model_revision": "r1"}),
            result({"model_id": "b", "model_revision": "r1"}),
            context(),
            context(),
        )

        self.assertTrue(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)
        self.assertFalse(hasattr(decision, "score"))
        self.assertIn("generation_settings", decision.compared_fields)

    def test_benchmark_revision_mismatch_blocks_comparison(self) -> None:
        decision = compare_results(
            result(),
            result({"model_id": "b", "model_revision": "r1"}),
            context(),
            context(benchmark_revision="r2"),
        )

        self.assertFalse(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)
        self.assertIn("benchmark_revision mismatch", decision.reasons)

    def test_generation_settings_mismatch_blocks_comparison(self) -> None:
        decision = compare_results(
            result(),
            result({"model_id": "b", "model_revision": "r1"}),
            context(),
            context(generation_settings={"temperature": 1}),
        )

        self.assertFalse(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)
        self.assertIn("generation_settings mismatch", decision.reasons)

    def test_missing_subject_blocks_comparison(self) -> None:
        decision = compare_results(
            result({}),
            result({"model_id": "b", "model_revision": "r1"}),
            context(),
            context(),
        )

        self.assertFalse(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)
        self.assertIn("left result has no declared subject identity/revision", decision.reasons)

    def test_non_success_status_is_not_rewritten(self) -> None:
        left = result()
        right = result({"model_id": "b", "model_revision": "r1"})
        right = RunResult(
            run_id=right.run_id,
            adapter_id=right.adapter_id,
            adapter_revision=right.adapter_revision,
            status=RunStatus.REFUSED,
            subject=right.subject,
        )

        decision = compare_results(left, right, context(), context())

        self.assertTrue(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)
        self.assertEqual(right.status, RunStatus.REFUSED)

    def test_matching_empty_declarations_do_not_establish_alignment(self) -> None:
        incomplete = context(prompt_settings={})
        decision = compare_results(result(), result(), incomplete, incomplete)
        self.assertFalse(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)
        self.assertIn("left_context:prompt_settings is undeclared", decision.reasons)

    def test_arbitrary_subject_metadata_is_not_identity(self) -> None:
        decision = compare_results(result({"note": "unidentified"}), result(), context(), context())
        self.assertFalse(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)

    def test_non_model_subject_identity_uses_existing_wire_fields(self) -> None:
        decision = compare_results(
            result({"subject_id": "simulator-a", "source_revision": "r1"}),
            result({"subject_id": "simulator-b", "source_revision": "r2"}),
            context(), context(),
        )
        self.assertTrue(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)

    def test_unknown_and_not_applicable_declarations_are_distinct(self) -> None:
        unknown = context(tool_policy={"applicability": "unknown"})
        self.assertFalse(compare_results(result(), result(), unknown, unknown).declared_context_aligned)
        missing_reason = context(tool_policy={"applicability": "not_applicable"})
        self.assertFalse(compare_results(result(), result(), missing_reason, missing_reason).declared_context_aligned)
        explicit = context(tool_policy={"applicability": "not_applicable", "reason": "offline fixture"})
        decision = compare_results(result(), result(), explicit, explicit)
        self.assertTrue(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)

    def test_unverified_receipts_and_metrics_do_not_grant_comparability(self) -> None:
        a = RunResult("a", "adapter", "r1", RunStatus.COMPLETED,
                      subject={"subject_id": "a", "source_revision": "r1"},
                      metrics={"accuracy": 0.9}, receipts={"context_verified": True})
        b = RunResult("b", "adapter", "r1", RunStatus.COMPLETED,
                      subject={"subject_id": "b", "source_revision": "r1"},
                      metrics={"latency": 0.9}, receipts={"context_verified": True})
        decision = compare_results(a, b, context(), context())
        self.assertTrue(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)

    def test_cyclic_subject_refuses_without_exception(self) -> None:
        cycle = {}
        cycle["self"] = cycle
        decision = compare_results(result(cycle), result(), context(), context())
        self.assertFalse(decision.declared_context_aligned)
        self.assertFalse(decision.comparable)

    def test_credential_like_context_is_rejected(self) -> None:
        invalid = context(prompt_settings={"apiKey": "not-allowed"})
        self.assertTrue(validate_context(invalid))

    def test_malformed_context_refuses_without_exception(self) -> None:
        for malformed in (None, 42, "not-a-mapping", [("x", 1)]):
            with self.subTest(malformed=malformed):
                invalid = context(prompt_settings=malformed)
                self.assertTrue(validate_context(invalid))
                self.assertFalse(compare_results(result(), result(), invalid, context()).declared_context_aligned)

    def test_nonfinite_and_nonstring_keys_refuse(self) -> None:
        for settings in ({"temperature": float("nan")}, {"temperature": float("inf")}, {1: "value"}):
            with self.subTest(settings=settings):
                invalid = context(generation_settings=settings)
                self.assertFalse(compare_results(result(), result(), invalid, invalid).declared_context_aligned)

    def test_bool_and_numeric_settings_are_distinct(self) -> None:
        self.assertFalse(compare_results(
            result(), result(),
            context(generation_settings={"flag": True}),
            context(generation_settings={"flag": 1}),
        ).declared_context_aligned)

    def test_cyclic_context_refuses(self) -> None:
        cycle = {}
        cycle["self"] = cycle
        invalid = context(prompt_settings=cycle)
        self.assertFalse(compare_results(result(), result(), invalid, invalid).comparable)


if __name__ == "__main__":
    unittest.main()
