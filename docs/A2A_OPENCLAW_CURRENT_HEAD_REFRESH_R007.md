# A2A/OpenClaw current-head refresh R007

Issue: #62  
Observed: 2026-12-28T01:56:12Z  
Status: revision-bound source reconciliation; OpenClaw R018 behavioral equivalence remains UNKNOWN

## Scope

This refresh advances the OpenClaw current-head observation only when the public source evidence changes. It uses public GitHub metadata, exact default-branch commits, an exact commit comparison, and pinned source blobs. It does not import upstream code or data, install dependencies, run a provider, contact a live endpoint, use credentials, or make a deployment claim. Earlier reconciliation records remain preserved.

## Exact public revisions

| Surface | Prior pin | Current public head | Result |
| --- | --- | --- | --- |
| A2A | `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | unchanged |
| A2A TCK | `5e6f37c2d38eb3d7684686243c34d365c83df49b` | `5e6f37c2d38eb3d7684686243c34d365c83df49b` | unchanged |
| OpenClaw main | `aa0993e494ec4c6b7939fac020fd7a2681e2e6f1` | `0ff029951467db205440d03a74a92d2332292df1` | advanced; catalog updated |

The exact OpenClaw comparison reports **34 commits ahead, 0 behind, 34 total commits, and 180 changed files**. None of the inspected R018-related paths or the root license changed in that comparison.

## Inspected current-head blobs

| Path | Current blob | R006 result |
| --- | --- | --- |
| `src/agents/prepared-model-runtime.catalog-access.ts` | `e7fba25145b2bda72f48d66344a071e1d0eb0a61` | unchanged |
| `src/agents/prepared-model-runtime.publication-events.ts` | `58603be1451d195d0005a33dbabc9c6beb46196` | unchanged |
| `src/agents/prepared-model-runtime.publication-events.test.ts` | `8eeb5230d1194cdc1f08acd9e9067b5a14efb552` | unchanged |
| `src/agents/prepared-model-runtime.catalog-publication.ts` | `0c68a14996b21b109c2b4857e7b0b72cbe7ea5ba` | unchanged |
| `src/gateway/agent-turn/agent-run-admission-phase.ts` | `099ea923c54946bbf8cce2ab92053bc4146799cd` | unchanged |
| `ui/src/pages/model-providers/load.ts` | `c0d4dc01d8b8fa29b02f0db864768f7c9d5970eb` | unchanged |
| `LICENSE` | `ed064819ab537575d0cad902f7e5af4a3488b1d0` | unchanged |

Because these blobs are identical to R006, its bounded source observations carry forward: the literal `silentPendingProviders` marker remains absent, the expiry-triggered catalog path remains distinct from the user-visible request path, and the current publication reporter still has no separate silent collection or silent argument.

Those are source observations only. They do not prove that current behavior is incorrect, that R018 should be replayed, or that the historical behavior is functionally equivalent under another design.

## A2A/TCK evidence boundary

The A2A and TCK pins remain unchanged. R006's exact-pin execution record remains the applicable evidence:

- Declared MUST run: 178 passed, 5 failed, 46 skipped.
- Validator-enabled follow-up: HTTP+JSON 70/70 and gRPC 50/51, with GRPC-ERR-002 remaining.
- No new TCK execution or result import occurred in R007.

The applicable disposition remains protocol conformance **NOT_ESTABLISHED**, root-file rights **PASS**, integration **HOLD**, and deployment **HOLD**.

## Qualification matrix

| Dimension | Result | Evidence |
| --- | --- | --- |
| A2A/TCK function | NOT_ESTABLISHED | Exact pins are unchanged; no new execution was performed. |
| A2A/TCK rights | PASS at root-file level | Apache-2.0 license files remain observed; broader rights remain separate. |
| OpenClaw R018 function | UNKNOWN | Current main advanced, but all inspected R018-related blobs are unchanged and no current-head red/green runtime test establishes equivalence. |
| OpenClaw rights | PASS at root-file level | MIT license blob remains unchanged; changed-file notices were not exhaustively reviewed. |
| Integration | HOLD | No adapter, dependency, source import, or result import was performed. |
| Review | PASS for bounded source observation | Exact revisions, compare result, and blob identities are recorded; ordinary PR review remains required. |
| Deployment | HOLD | No runtime or deployment was executed. |

## Adversarial conclusion

The strongest supported conclusion is:

> OpenClaw main advanced by 34 commits, but none of the inspected R018-related source surfaces or the root license changed. The R006 source observations therefore carry forward; R018 functional equivalence remains unresolved.

It would exceed the evidence to say that R018 is fixed, that it is still broken, that the historical patch should be replayed, or that OpenClaw is conformant. A focused current-head red/green test may still be admitted later only if it preserves the exact `0ff029951467db205440d03a74a92d2332292df1` revision, models the provider boundary explicitly, and keeps the result separate from real-provider or deployment claims.

## Durable update

The exact OpenClaw pin and observation were updated in `benchmarks/source-registry-v1.json`. This report is an additive R007 record; prior pins, reports, patches, and uncertainty remain intact.
