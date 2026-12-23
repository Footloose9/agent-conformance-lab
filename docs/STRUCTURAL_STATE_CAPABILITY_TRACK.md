# Structural-state capability track

**Status:** implemented synthetic capability track; external-source and real-model result admission remain unqualified.

This track evaluates whether a system can emit typed operations over an explicitly
declared state snapshot, preserve the state binding, execute the operations
deterministically, and report missing information or unsupported scope without
silently inventing a result. It is an evaluation contract, not a model,
provider, database, graph engine, PromQL implementation, or production runtime.

## Existing implementation

The repository-owned fixture is dependency-free and offline:

- implementation: `harness/structural_state_fixture.py`;
- pinned task manifest: `benchmarks/structural-state-v1/manifest.json`;
- adversarial and replay tests: `tests/test_structural_state_fixture.py`;
- operation revision: `structural-ir-v1`;
- adapter identity: `structural-state.synthetic`;
- cohort: `structural-state-synthetic`.

The fixture uses in-memory declared tables. It does not load a model, contact a
provider, open a database, use credentials, or perform external side effects.

## Current synthetic case matrix

| Case | Purpose | Expected state |
| --- | --- | --- |
| `lookup.calc.sub` | Bind a row, subtract two declared fields, emit a value | `OK` |
| `lookup.calc.counterfactual` | Reseed the state while preserving the operation shape | `OK`, changed digest and output |
| `halt.clarify` | Preserve a missing variable instead of guessing | `HALT_CLARIFY` |
| `halt.residual` | Preserve an unresolved quantization/constraint span | `HALT_RESIDUAL` |
| `out-of-scope.external-action` | Refuse an operation outside the read/calculation surface | `OUT_OF_SCOPE` |
| `reject.unknown-table` | Reject a state/query mismatch as a typed execution error | `ERROR` |

The counterfactual pair is intentionally not a model comparison. It demonstrates
that the same operation program binds to the exact declared state and produces a
different content digest when the state changes.

## Neutral contract mapping

The structural fixture consumes the existing Lab contracts rather than creating
a second benchmark protocol:

- the state schema revision and canonical state digest bind the operation trace
  to one declared snapshot;
- `structural-ir-v1` identifies the closed operation vocabulary;
- `OK` maps to a completed run;
- `HALT_CLARIFY`, `HALT_RESIDUAL`, and `OUT_OF_SCOPE` map to typed refusal
  outcomes and are not converted into numeric zeroes;
- malformed or unavailable execution maps to a typed failure;
- normalized trace events retain the state revision, state digest, operation
  revision, structural status, and trace digest;
- append-only evidence preserves the manifest revision and replay result while
  omitting transient observation payloads.

A passing synthetic fixture therefore qualifies the contract and its negative
boundaries. It does not qualify a model's reasoning, a provider's behavior, or
the authenticity of an imported result.

## External source lineage

The structural-state design review records two public upstream references:

- `supernovae/kybern-workshop` at
  `014e0e268c9089c685820fae24172368b621ebd3`;
- `supernovae/model-lab` at
  `c4940b7e32514d07e6d739324f4f5dd051c6bfbb`.

Both are cataloged in `benchmarks/source-registry-v1.json` as
`QUALIFIED_FOR_ADAPTER_REVIEW`. Their source code, datasets, checkpoints,
recipes, dependencies, and results are not imported by this track. The
repository-owned fixture is an independently authored synthetic contract, not a
claim of code equivalence or reproduction.

## Future imported-result boundary

A future source-qualified import must preserve, at minimum:

- source repository and exact commit;
- campaign, recipe, task, and evaluator revisions;
- state-fixture digest and operation/trace revision;
- model identity and revision, if a model was used;
- backend, hardware, runtime, seed, and resource policy;
- every success, refusal, error, timeout, and missing result;
- source license/data status and the evidence classification.

Imported results must remain in a declared cohort. They cannot be blended with
the synthetic fixture, ordinary language-model scores, A2A/MCP protocol results,
or agent-task results unless the comparison contract independently establishes
compatibility.

## Qualification boundary

The next admissible work is a narrow adapter or result-import proposal based on
a concrete public source and exact rights review. It must not add a Kybern
dependency to the neutral core, copy upstream IR, assert Prometheus or graph
support, open live databases, or introduce a paid/automatic execution schedule.

The authoritative review remains
[KYBERN_STRUCTURAL_STATE_REVIEW_20261222.md](KYBERN_STRUCTURAL_STATE_REVIEW_20261222.md).
This document makes the implemented synthetic track discoverable; it does not
change the existing schemas, runner, source registry, or runtime behavior.
