# Structural-state synthetic fixture

This fixture is the first bounded assimilation of the Kybern structural-state
patterns into Agent Conformance Lab. It is a data-driven, dependency-free
qualification surface. It does not train or score a model, open a database,
contact Prometheus, traverse a live graph, or make a provider claim.

## What it tests

The manifest at
[benchmarks/structural-state-v1/manifest.json](../benchmarks/structural-state-v1/manifest.json)
contains six named cases:

- a typed LOOKUP followed by a CALC and EMIT;
- the same operation shape against a counterfactual state revision;
- explicit HALT_CLARIFY for a missing variable;
- explicit HALT_RESIDUAL for an unmapped constraint;
- explicit OUT_OF_SCOPE for an external action;
- a hard rejection for an unknown table.

The implementation in
[harness/structural_state_fixture.py](../harness/structural_state_fixture.py)
uses only in-memory mappings. Every trace binds:

- schema revision;
- state digest;
- operation-algebra revision;
- ordered operations;
- outputs or explicit halt/error;
- a trace digest.

The typed result mapping preserves successful execution, explicit halts, and
execution errors as distinct lifecycle outcomes. A refusal is not silently
converted into a zero score.

## Qualification boundary

A passing fixture establishes only deterministic wiring and evidence binding for
the declared operation subset. It does not establish:

- model capability or generalization;
- graph traversal or graph-database capacity;
- PromQL or time-series semantics;
- large-state performance;
- backend parity;
- correctness of a live database or provider;
- safety of a write operation or external side effect.

Counterfactual state changes must change both the state digest and the resulting
trace before any result is considered comparable. Results remain in the
structural-state cohort and must not be blended with text, agent-task, protocol,
or resource scores.

## Local check

From the repository root:

    python -m unittest discover -s tests -p 'test_structural_state_fixture.py' -v

The test is offline and uses no third-party package or credential.


## Evidence-store and replay binding

The fixture can now run through the Lab's generic lifecycle and append one
typed result to the existing hash-linked JSONL store:

    from harness.benchmark_executor import verify_execution_evidence
    from harness.result_store import AppendOnlyResultStore
    from harness.structural_state_fixture import (
        append_structural_fixture_evidence,
        load_structural_benchmark_manifest,
        verify_structural_fixture_replay,
    )

    manifest = load_structural_benchmark_manifest(
        "benchmarks/structural-state-v1/manifest.json"
    )
    store = AppendOnlyResultStore("results/structural-state-v1.jsonl")
    record_id = append_structural_fixture_evidence(
        store,
        manifest,
        "lookup.calc.sub",
        {
            "source": "benchmarks/structural-state-v1/manifest.json",
            "source_revision": "r1",
            "observed_at": "fixture:offline",
            "classification": "synthetic-reproduction",
            "method": "dependency-free structural adapter replay",
            "limitations": ["not a model or provider benchmark"],
        },
        recorded_at="fixture:recorded",
    )
    verification = verify_structural_fixture_replay(
        store,
        record_id,
        manifest,
        "lookup.calc.sub",
        expected_provenance_fields={"source_revision": "r1"},
    )

The result store persists the typed result, receipts, evaluation identity, and
content digests; it intentionally omits the transient raw observation. Replay
re-executes the same dependency-free fixture and requires the request, task,
result, evaluation, and observation digests to match. fixture_replay_verified
therefore means deterministic reproduction of the declared fixture only. It
does not authenticate a provider, model, execution environment, operator, or
external data source. The generic verification flags
execution_authenticity_verified: false and comparable: false remain
unchanged.
