# A2A and OpenClaw current-head refresh — R003

Reviewed: 2026-12-23 UTC  
Scope: public GitHub metadata, code search and exact-file inspection only. No
Clawmas checkout, private repository, credentials, runtime deployment, package
installation, or external-state import was used.

## Exact public pins

| Surface | Previous recorded pin | Current public head observed | Result |
|---|---|---|---|
| A2A protocol | `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | `bdd9c9edfaeb11c33714fee059bd73c65ddda4d9` | unchanged |
| A2A TCK | `5e6f37c2d38eb3d7684686243c34d365c83df49b` | `5e6f37c2d38eb3d7684686243c34d365c83df49b` | unchanged |
| OpenClaw `main` | `d7f2ea5046d0523fa27dea8c93ae7d3c85e8cd61` | `01cdb742fd706cc093e956845330419aa462508a` | advanced |

The OpenClaw branch endpoint reports the current commit message
`fix: load chat images and files over OpenClaw ID v2 (#230792)`, authored and
committed on 2026-12-23T03:27:59Z. The repository LICENSE remains the observed
MIT license.

## Current-head marker search

GitHub code search at the current public repository state returned zero matches
for both historical R018 marker strings:

- `silentPendingProviders`: 0 matches
- `silent-expiry`: 0 matches

This is a bounded negative observation. It does not prove that equivalent
behavior is absent under different names or through different control flow.

## Exact current source surfaces

The previously identified pending-provider architecture remains present at the
new OpenClaw head. Exact file inspections returned these current blobs:

| File | Blob |
|---|---|
| `src/gateway/agent-turn/agent-run-admission-phase.ts` | `2017d525e5530d8cba7cd7f597116d8bb040c790` |
| `src/agents/prepared-model-runtime.publication-events.ts` | `58603fbe1451d195d0005a33dbabc9c6beb46196` |
| `src/agents/prepared-model-runtime.catalog-publication.ts` | `0c68a14996b21b109c2b4857e7b0b72cbe7ea5ba` |
| `ui/src/pages/model-providers/load.ts` | `c0d4dc01d8b8fa29b02f0db864768f7c9d5970eb` |

Each inspected surface contains `pendingProviders` handling. This confirms
that pending-provider state remains an observable current architecture; it
does not establish equivalence to the historical R018 silent-expiry behavior.

## Qualification disposition

| Surface | Function | Rights | Integration | Review | Deployment |
|---|---|---|---|---|---|
| A2A + TCK pins | UNKNOWN (no new transport run) | PASS for observed Apache-2.0 source files | HOLD | PASS (pins unchanged) | HOLD |
| OpenClaw R018 behavior | UNKNOWN (marker absent; equivalence unproven) | PASS for observed MIT repository license; changed-file component review incomplete | HOLD (no current-head red/green run) | PASS as bounded refresh | HOLD |

No historical patch is replayed or promoted. The prior R019 red/green result
remains tied to its older source pin and is not a current-head result.

## Next gate

Issue #62 remains open. A current-head behavioral result requires a separately
authorized disposable regression run with an exact source pin, explicit
baseline/candidate pair, and retained artifacts. Until that run is authorized
and performed, the correct state remains UNKNOWN/HOLD rather than equivalence,
restoration, or deployment.
