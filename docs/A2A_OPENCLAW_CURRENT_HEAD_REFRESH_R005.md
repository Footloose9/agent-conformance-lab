# A2A/OpenClaw current-head refresh R005

Issue: #62
Observed: 2026-12-26 UTC
Status: revision-bound source reconciliation; OpenClaw R018 behavioral equivalence remains UNKNOWN

## Scope

This refresh uses public GitHub metadata, exact default-branch commits, the pinned OpenClaw license file, and source inspection. It does not import upstream code or data, install dependencies, run a provider, contact a live endpoint, use credentials, or make a deployment claim. Earlier reconciliation records remain preserved.

## Exact public revisions

| Surface | Catalog pin | Current public head | Result |
| --- | --- | --- | --- |
| A2A | bdd9c9edfaeb11c33714fee059bd73c65ddda4d9 | bdd9c9edfaeb11c33714fee059bd73c65ddda4d9 | unchanged |
| A2A TCK | 5e6f37c2d38eb3d7684686243c34d365c83df49b | 5e6f37c2d38eb3d7684686243c34d365c83df49b | unchanged |
| OpenClaw main | prior catalog pin d7f2ea5046d0523fa27dea8c93ae7d3c85e8cd61 | a12bb8e867bc5ce61db1a8908a87478336672b4d | advanced; catalog updated |

Observed root license files are Apache-2.0 for A2A and the TCK, and MIT for OpenClaw. This records the root files only; it does not clear transitive dependencies, data, notices, or changed-file licensing.

## OpenClaw source observations

The following exact blobs were inspected at a12bb8e867bc5ce61db1a8908a87478336672b4d:

| Path | Blob |
| --- | --- |
| src/agents/prepared-model-runtime.catalog-access.ts | e7fba25145b2bda72f48d66344a071e1d0eb0a61 |
| src/agents/prepared-model-runtime.publication-events.ts | 58603be1451d195d0005a33dbabc9c6beb46196 |
| src/agents/prepared-model-runtime.publication-events.test.ts | 8eeb5230d1194cdc1f08acd9e9067b5a14efb552 |
| src/agents/prepared-model-runtime.catalog-publication.ts | 0c68a14996b21b109c2b4857e7b0b72cbe7ea5ba |
| src/gateway/agent-turn/agent-run-admission-phase.ts | 099ea923c54946bbf8cce2ab92053bc4146799cd |
| ui/src/pages/model-providers/load.ts | c0d4dc01d8b8fa29b02f0db864768f7c9d5970eb |
| LICENSE | ed064819ab537575d0cad902f7e5af4a3488b1d0 |

The historical R018 patch is retained at patches/openclaw-catalog-retry-r018.patch. Its relevant behavior is:

1. expiry-triggered provider acquisition passes an explicit silent marker;
2. background acquisition is kept out of user-visible pending status;
3. later background failures remain recorded;
4. focused tests cover background failure accounting and partial publication.

At R005, the literal silentPendingProviders identifier is absent. The current catalog-access path calls acquireCatalog(..., "expiry"), but the setPending call is guarded by trigger === "request". The current publication-events reporter maintains one pendingProviders collection and records failed providers; it has no separate silent collection or silent argument. The current test file does not contain the two R018 tests by their behavior or name.

These are source observations, not proof that current behavior is incorrect or that the historical patch should be replayed.

## Qualification matrix

| Dimension | Result | Evidence |
| --- | --- | --- |
| A2A/TCK function | UNKNOWN | Exact pins are unchanged; no transport execution or result import was authorized. |
| A2A/TCK rights | PASS at root-file level | Apache-2.0 license files observed; broader rights remain separate. |
| OpenClaw R018 function | UNKNOWN | Historical marker is absent and current expiry path differs; no current-head red/green runtime test was run. |
| OpenClaw rights | PASS at root-file level | MIT license file observed; changed-file notices were not exhaustively reviewed. |
| Integration | HOLD | No adapter, dependency, source import, or result import was performed. |
| Review | PASS for bounded source observation | Exact revision and blob identities are recorded; ordinary PR review remains required. |
| Deployment | HOLD | No runtime or deployment was executed. |

## Adversarial conclusion

The strongest supported conclusion is:

> OpenClaw main advanced to a12bb8e; the exact R018 source pattern remains absent, and the current expiry/pending implementation is observably different. Functional equivalence is unresolved.

It would exceed the evidence to say that R018 is fixed, that it is still broken, that the historical patch should be replayed, or that OpenClaw is conformant. A focused synthetic red/green test may be admitted later only if it preserves the exact upstream revision, models the provider boundary explicitly, and keeps the result separate from real-provider or deployment claims.

## Durable update

The exact OpenClaw pin and observation were added to benchmarks/source-registry-v1.json. This report is an additive R005 record; prior pins, reports, patches, and uncertainty remain intact.
