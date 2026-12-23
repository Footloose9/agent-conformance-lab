# A2A and OpenClaw qualification continuation — R002

Reviewed 2026-12-23 UTC. This is a public evidence update for issue #62. It uses pinned public revisions and a disposable loopback A2A harness only. It does not access Clawmas, a private repository, credentials, a live production endpoint, or a deployed OpenClaw runtime.

## A2A TCK execution

Pins:

- A2A protocol: bdd9c9edfaeb11c33714fee059bd73c65ddda4d9
- A2A TCK: 5e6f37c2d38eb3d7684686243c34d365c83df49b
- A2A Python reference source used by the generated local SUT: b0a9bde5d50840d72147b729830fc09628fb84a7

The generated Python SUT was loopback-only and disposable. The full declared MUST run produced 178 passed, 5 failed, and 46 skipped, reported as 69.1% automated compatibility in the local qualification record. This is a runnable partial result, not full A2A conformance.

| Transport surface | Passed | Total |
|---|---:|---:|
| Agent Card | 6 | 6 |
| gRPC | 49 | 64 |
| JSON-RPC | 73 | 89 |
| HTTP+JSON | 68 | 84 |

The observed failures were:

- CORE-SEND-003: unsupported media-type handling across the tested transports;
- HTTP_JSON-STATUS-001: HTTP+JSON status-mapping consequence;
- GRPC-ERR-002: unsupported A2A version was not rejected as FAILED_PRECONDITION.

A source comparison and disposable A/B run then enabled validate_input_modes in the generated reference SUT without changing the public Lab source. The HTTP+JSON MUST scope passed 70/70; the validator-enabled gRPC scope passed 50/51, with only GRPC-ERR-002 remaining. The media-type findings therefore identify a generated reference-SUT configuration gap, not a defect established in Agent Conformance Lab. The remaining version failure is independently consistent with upstream TCK issue 283.

A2A disposition:

| Field | Result |
|---|---|
| Harness execution | PASS for the declared local run |
| Protocol conformance | NOT_ESTABLISHED |
| Transport scope | Explicitly recorded |
| Rights | PASS for observed Apache-2.0 source files |
| Lab integration | HOLD; no result is imported into a universal score |
| Deployment | HOLD; no live target or credential is authorized |

## OpenClaw R018/R019 current-head correction

The current public OpenClaw head recorded for this review is d7f2ea5046d0523fa27dea8c93ae7d3c85e8cd61. The historical R018 context and patch base are retained as provenance.

The historical marker names silentPendingProviders and silent-expiry were not found in the current-head source search. Current source instead exposes an explicit pending-provider and publication/failure state through:

- src/gateway/agent-turn/agent-run-admission-phase.ts;
- src/agents/prepared-model-runtime.publication-events.ts;
- src/agents/prepared-model-runtime.catalog-publication.ts; and
- ui/src/pages/model-providers/load.ts.

These surfaces demonstrate structurally related state handling, but do not prove equivalence to the historical R018 behavior.

The previously recorded R019 candidate was validated against an older OpenClaw head, 902de7fd0ef2a322d75b76461952b003ccc05ee. Its scoped red/green result remains valid for that pinned snapshot only. It has not been replayed against d7f2ea5, so it is not promoted as a current-head result.

OpenClaw disposition:

| Field | Result |
|---|---|
| Historical R018 equivalence | UNKNOWN |
| Current source observation | PASS as a bounded source inspection |
| Rights | PASS for the observed MIT repository license; changed-file component review remains incomplete |
| Current-head red/green | HOLD pending a fresh source-pinned run |
| Deployment or upstream patch | HOLD; no deployment or upstream PR |

## Reuse boundary and next gate

No upstream code, patch, dependency, result, credential, or runtime behavior was imported. The existing A2A fixture remains a bookkeeping artifact, not a conformance claim. The OpenClaw historical patch remains preserved for review only.

Issue #62 remains open. The next valid OpenClaw step is a fresh source-pinned current-head regression or a documented maintainer finding that the intended behavior is already covered. Until that evidence exists, the correct state is UNKNOWN/HOLD rather than equivalence or restoration.
