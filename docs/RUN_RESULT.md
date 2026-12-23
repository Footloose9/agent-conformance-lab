# Typed run result

The run-result contract records an evaluation outcome without collapsing every
non-success state into a numeric zero or an omitted row.

## Required distinctions

Each result includes:

- the adapter and exact subject source revision;
- the explicit comparison cohort;
- evaluator kind, identity, and revision;
- metrics with observed, missing, or not-applicable status;
- typed failures such as timeout, refusal, protocol error, environment error, or policy hold;
- artifact digests and visibility;
- replay status and generation provenance.

`success`, `failure`, `timeout`, `refusal`, `cancelled`, `partial`,
`infrastructure-error`, and `not-run` are separate outcomes. A failure is not
silently converted to zero, and a missing metric is not treated as a measured
failure.

## Evidence boundary

A result is scoped to its adapter, subject revision, cohort, evaluator,
configuration, and environment. It is not a universal model score or a safety
certification. Judged results must identify the judge and rubric; deterministic
results must identify the evaluator revision.

Private or sensitive artifacts may be referenced in a private result store, but
public result records must state visibility and preserve sanitized digests rather
than raw secrets, credentials, private paths, or private traces.

## Validation

```bash
python3 tools/validate_run_result.py examples/run-result.v1.example.json
python3 -m unittest discover -s tests -p 'test_run_result_validator.py' -v
```

The validator is offline and descriptive. It does not execute a model, enforce
sandbox permissions, verify an artifact digest against remote storage, or grant
publication authority.


## Typed metric observations

The internal neutral result stream accepts legacy numeric metrics and typed
observations with explicit unit and status. Observed values are finite;
missing and not-applicable values remain null rather than becoming zero. See
[METRIC_OBSERVATIONS.md](METRIC_OBSERVATIONS.md). This records measurement
semantics but does not measure telemetry or establish comparability.
