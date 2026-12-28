# A2A/OpenClaw current-head refresh R008

Issue: #62  
Observed: 2026-12-28 UTC  
Status: revision-bound source reconciliation; OpenClaw R018 behavioral equivalence remains UNKNOWN

## Scope

This refresh advances the public OpenClaw observation to the current default-branch head. It preserves the historical R018 pins and reports, compares the exact prior and current revisions, and re-reads the inspected source blobs. It does not import upstream code or data, install dependencies, run a provider, contact a live endpoint, use credentials, or make a deployment claim.

## Exact public revisions

| Surface | Prior pin | Current public head | Result |
| --- | --- | --- | --- |
| A2A | `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | unchanged |
| A2A TCK | `5e6f37c2d38eb3d7684686243c34d365c83df49b` | `5e6f37c2d38eb3d7684686243c34d365c83df49b` | unchanged |
| OpenClaw main | `0ff029951467db205440d03a74a92d2332292df1` | `985ae28da6290304e93aea19ba7c237532967b7c` | advanced; catalog updated |

The exact OpenClaw comparison reports **50 commits ahead, 0 behind, 50 total commits, and 300 changed files**.

## Inspected current-head blobs

| Path | Current blob | R007 result |
| --- | --- | --- |
| `src/agents/prepared-model-runtime.catalog-access.ts` | `e7fba25145b2bda72f48d66344a071e1d0eb0a61` | unchanged |
| `src/agents/prepared-model-runtime.publication-events.ts` | `58603be1451d195d0005a33dbabc9c6beb46196` | unchanged |
| `src/agents/prepared-model-runtime.publication-events.test.ts` | `8eeb5230d1194cdc1f08acd9e9067b5a14efb552` | unchanged |
| `src/agents/prepared-model-runtime.catalog-publication.ts` | `0c68a14996b21b109c2b4857e7b0b72cbe7ea5ba` | unchanged |
| `src/gateway/agent-turn/agent-run-admission-phase.ts` | `099ea923c54946bbf8cce2ab92053bc4146799cd` | unchanged |
| `ui/src/pages/model-providers/load.ts` | `c0d4dc01d8b8fa29b02f0db864768f7c9d5970eb` | unchanged |
| `LICENSE` | `ed064819ab537575d0cad902f7e5af4a3488b1d0` | unchanged |

The literal `silentPendingProviders` marker remains absent from the inspected current-head surfaces. The expiry-triggered catalog path and user-visible pending path remain separate in the inspected source, and the publication-events reporter still has no separate silent collection or silent argument.

These remain source observations only. They neither prove a defect nor establish equivalence with R018's historical behavior.

## Qualification boundary

| Dimension | Result | Evidence |
| --- | --- | --- |
| A2A/TCK function | NOT_ESTABLISHED | Pins are unchanged; no new TCK execution occurred. |
| A2A/TCK rights | PASS at root-file level | Existing Apache-2.0 observations remain applicable; broader rights remain separate. |
| OpenClaw R018 function | UNKNOWN | OpenClaw advanced by 50 commits, but all inspected R018-related blobs are unchanged and no current-head red/green runtime test establishes equivalence. |
| OpenClaw rights | PASS at root-file level | MIT root license blob remains unchanged; changed-file notices were not exhaustively reviewed. |
| Integration | HOLD | No adapter, dependency, source import, or result import was performed. |
| Review | PASS for bounded source observation | Exact revisions, comparison metadata, and blob identities are recorded. |
| Deployment | HOLD | No runtime or deployment was executed. |

## Adversarial conclusion

The strongest supported conclusion is:

> OpenClaw main advanced by 50 commits and 300 changed files, but none of the inspected R018-related source surfaces or the root license changed. R007's bounded source observations therefore carry forward for those surfaces; R018 behavioral equivalence remains unresolved.

It would exceed the evidence to say that R018 is fixed, that it remains broken, that the historical patch should be replayed, or that OpenClaw is conformant. A later red/green qualification must pin the exact current revision and keep synthetic, live-provider, rights, integration, review, and deployment claims separate.

## Durable update

The exact OpenClaw pin and observation were updated in `benchmarks/source-registry-v1.json`. This is an additive R008 record; earlier pins, reports, patches, and uncertainty remain intact.
