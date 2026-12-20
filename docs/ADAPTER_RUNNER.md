# Neutral Adapter Runner

The runner in `harness/runner.py` coordinates one adapter lifecycle without implementing a model, provider, protocol, transport, network client, credential store, or scorer.

## Responsibilities

The runner:

1. discovers and validates the adapter descriptor;
2. validates the neutral run request;
3. honors a request cancelled before preparation or execution;
4. calls prepare, execute, and collect in order;
5. verifies result identity against the request and descriptor;
6. records lifecycle exceptions as explicit failures;
7. always attempts close;
8. preserves non-success states rather than converting them into scores.

## Non-responsibilities

The runner does not:

- load a model;
- contact an endpoint;
- obtain credentials;
- enforce wall-clock timeouts;
- execute tools or repository content;
- normalize away material adapter behavior;
- calculate, rank, or aggregate benchmark scores.

The adapter owns concrete execution policy and must report whether its declared timeout, cancellation, network, filesystem, resource, and credential boundaries were actually enforced.

## Failure semantics

The runner returns a neutral `RunResult` with one of the contract statuses:

- `completed`
- `failed`
- `refused`
- `timed_out`
- `cancelled`
- `invalidated`

Contract violations, identity mismatches, invalid requests, adapter exceptions, and cleanup failures remain in the `failures` field. Exception text is not copied into public results because it may contain endpoint, credential, or private-data details.

A completed result is not automatically scoreable. Scoring requires a separate benchmark and comparison contract.
