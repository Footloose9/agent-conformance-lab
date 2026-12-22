# A2A and OpenClaw current-head reconciliation

Reviewed: 2026-12-22 (UTC)  
Scope: public GitHub metadata and source inspection only; no source, dependency,
credential, runtime, deployment, or external-state import.

## Exact pins

| Surface | Historical/catalog pin | Current public head observed | Rights observation |
|---|---|---|---|
| A2A | `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | unchanged at `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | Apache-2.0 LICENSE observed |
| A2A TCK | `5e6f37c2d38eb3d7684686243c34d365c83df49b` | unchanged at `5e6f37c2d38eb3d7684686243c34d365c83df49b` | Apache-2.0 LICENSE observed |
| OpenClaw current main | historical R018 context: `2aab24fbb4a346ee201da31821d62e079e28e707`; R018 patch base: `cf5cf7a8c609d8b26bd81495634eda973a2e4742` | `d7f2ea5046d0523fa27dea8c93ae7d3c85e8cd61` | MIT LICENSE observed |

The GitHub comparison from the R018 patch base to the current OpenClaw head
reported `ahead_by: 17,724` and `behind_by: 0` (the comparison response
was capped at 10,000 returned file entries). The earlier issue note naming
`902de7fd0ef2a322d75b76461952b003ccc05ee` is superseded by the later exact
head above.

## A2A/TCK scope

The catalog pins remain current in this reconciliation. The A2A README and TCK
materials describe versioned protocol/TCK behavior across declared transports;
they do not establish model capability, safety, or a universal agent score.
No transport run, result import, SDK dependency, or adapter qualification was
performed here.

## OpenClaw R018 reconciliation

The exact historical marker names from the R018 note,
`silentPendingProviders` and `silent-expiry`, were not found by current-head
code search. That is a bounded negative observation, not proof that equivalent
behavior is absent.

Current-head inspection did find a structurally related pending-provider
surface in:

- `src/gateway/agent-turn/agent-run-admission-phase.ts`;
- `src/agents/prepared-model-runtime.publication-events.ts`;
- `src/agents/prepared-model-runtime.catalog-publication.ts`;
- `ui/src/pages/model-providers/load.ts`.

Those files use `pendingProviders`, provider publication, and catalog
readiness/failure state. The current source therefore has an observable
pending-provider architecture, but this review did not establish that it
implements the historical R018 silent-expiry behavior. No red/green regression
was run against the current runtime.

## Separate decision fields

| Surface | Function | Rights | Integration | Review | Deployment |
|---|---|---|---|---|---|
| A2A + TCK exact pins | UNKNOWN (no run) | PASS (Apache-2.0 files observed) | UNKNOWN (no adapter/result import) | PASS (pins and transport scope reconciled) | HOLD (not authorized) |
| OpenClaw R018 behavior | UNKNOWN (marker absent; equivalence unproven) | PASS (MIT LICENSE observed; changed-file component review not performed) | UNKNOWN (no current-head regression) | PASS (current-head source search and limitations recorded) | HOLD (not authorized) |

## Reuse boundary

This is catalog and reconciliation evidence only. It imports no upstream code,
data, dependency, result, patch, credential, or runtime behavior. The evidence
does not authorize merging the historical R018 patch, treating
`pendingProviders` as proof of equivalence, or deploying either upstream.

