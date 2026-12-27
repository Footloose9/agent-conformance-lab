# A2A/OpenClaw current-head refresh R006

Issue: #62
Observed: 2026-12-27 UTC
Status: revision-bound source reconciliation; OpenClaw R018 behavioral equivalence remains UNKNOWN

## Scope

This refresh uses public GitHub metadata, exact default-branch commits, an exact commit comparison, pinned source blobs, and the observed root license files. It does not import upstream code or data, install dependencies, run a provider, contact a live endpoint, use credentials, or make a deployment claim. Earlier reconciliation records remain preserved.

## Exact public revisions

| Surface | Prior catalog pin | Current public head | Result |
| --- | --- | --- | --- |
| A2A | bdd9c9edfaeb11c33714fee059bd73c65ddda4d9 | bdd9c9edfaeb11c33714fee059bd73c65ddda4d9 | unchanged |
| A2A TCK | 5e6f37c2d38eb3d7684686243c34d365c83df49b | 5e6f37c2d38eb3d7684686243c34d365c83df49b | unchanged |
| OpenClaw main | a12bb8e867bc5ce61db1a8908a87478336672b4d | aa0993e494ec4c6b7939fac020fd7a2681e2e6f1 | advanced; catalog updated |

The exact OpenClaw comparison from a12bb8e867bc5ce61db1a8908a87478336672b4d to aa0993e494ec4c6b7939fac020fd7a2681e2e6f1 reports 629 commits ahead, 0 behind, and 629 total commits. No inspected R018-related path changed.

Observed root license files remain Apache-2.0 for A2A and the TCK, and MIT for OpenClaw. This records the root files only; it does not clear transitive dependencies, data, notices, or changed-file licensing.

## OpenClaw unchanged source surfaces

The following blobs were inspected at the new OpenClaw head and are identical to the corresponding R005 observations:

| Path | Blob |
| --- | --- |
| src/agents/prepared-model-runtime.catalog-access.ts | e7fba25145b2bda72f48d66344a071e1d0eb0a61 |
| src/agents/prepared-model-runtime.publication-events.ts | 58603be1451d195d0005a33dbabc9c6beb46196 |
| src/agents/prepared-model-runtime.publication-events.test.ts | 8eeb5230d1194cdc1f08acd9e9067b5a14efb552 |
| src/agents/prepared-model-runtime.catalog-publication.ts | 0c68a14996b21b109c2b4857e7b0b72cbe7ea5ba |
| src/gateway/agent-turn/agent-run-admission-phase.ts | 099ea923c54946bbf8cce2ab92053bc4146799cd |
| ui/src/pages/model-providers/load.ts | c0d4dc01d8b8fa29b02f0db864768f7c9d5970eb |
| LICENSE | ed064819ab537575d0cad902f7e5af4a3488b1d0 |

At the current head, the literal `silentPendingProviders` marker remains absent. The expiry-triggered catalog path still uses the `"expiry"` trigger, while the user-visible pending path remains request-gated. The publication-events surface still exposes `pendingProviders` and failure reporting without a separate silent collection or silent argument.

These are bounded source observations. Identical blobs on the inspected paths show that the R005 observations carry forward for those surfaces; they do not prove whole-repository behavioral equivalence.

## A2A/TCK evidence boundary

The A2A and TCK pins are unchanged, so the R002 execution record remains the applicable exact-pin evidence:

- Declared MUST run: 178 passed, 5 failed, 46 skipped.
- Transport result: Agent Card 6/6, gRPC 49/64, JSON-RPC 73/89, HTTP+JSON 68/84.
- Validator-enabled follow-up: HTTP+JSON 70/70 and gRPC 50/51, with GRPC-ERR-002 remaining.
- The media-type findings were narrowed to generated reference-SUT configuration; the remaining version failure is independently consistent with upstream TCK issue 283.

No new TCK execution or result import occurred in R006. The applicable disposition remains protocol conformance NOT_ESTABLISHED, with transport scope preserved, root-file rights PASS, integration HOLD, and deployment HOLD.

## Qualification matrix

| Dimension | Result | Evidence |
| --- | --- | --- |
| A2A/TCK function | NOT_ESTABLISHED | Exact pins are unchanged; the prior loopback result is partial and no new execution was performed. |
| A2A/TCK rights | PASS at root-file level | Apache-2.0 license files observed; broader rights remain separate. |
| OpenClaw R018 function | UNKNOWN | Inspected current-head source surfaces are unchanged from R005, but no current-head red/green runtime test establishes equivalence. |
| OpenClaw rights | PASS at root-file level | MIT license file observed; changed-file notices were not exhaustively reviewed. |
| Integration | HOLD | No adapter, dependency, source import, or result import was performed. |
| Review | PASS for bounded source observation | Exact revisions, compare result, and blob identities are recorded; ordinary PR review remains required. |
| Deployment | HOLD | No runtime or deployment was executed. |

## Adversarial conclusion

The strongest supported conclusion is:

> OpenClaw main advanced by 629 commits, but the inspected R018 source surfaces and root license are unchanged from R005. The current source observations therefore carry forward for those surfaces; R018 functional equivalence remains unresolved.

It would exceed the evidence to say that R018 is fixed, that it is still broken, that the historical patch should be replayed, or that OpenClaw is conformant. A focused current-head red/green test may be admitted later only if it preserves the exact aa0993e494ec4c6b7939fac020fd7a2681e2e6f1 revision, models the provider boundary explicitly, and keeps the result separate from real-provider or deployment claims.

## Durable update

The exact OpenClaw pin and observation were updated in `benchmarks/source-registry-v1.json`. This report is an additive R006 record; prior pins, reports, patches, and uncertainty remain intact.
