# A2A/OpenClaw current-head refresh R004

**Observation date:** 2026-12-24 UTC
**Status:** source-qualified refresh; current-head behavioral equivalence remains UNKNOWN and integration remains HOLD

## Scope

This record refreshes issue #62 against the current public `openclaw/openclaw` `main` head. It does not replay the historical R018 patch, import upstream source, install dependencies, run a Gateway, contact a live endpoint, or promote a deployment claim.

## Exact public revisions

| Subject | Revision | Evidence |
| --- | --- | --- |
| OpenClaw current `main` | `6760613bc5fdfd1373efab44037f32642906934d` | [commit](https://github.com/openclaw/openclaw/commit/6760613bc5fdfd1373efab44037f32642906934d) |
| OpenClaw catalog access source | blob `e7fba25145b2bda72f48d66344a071e1d0eb0a61` | [source](https://github.com/openclaw/openclaw/blob/6760613bc5fdfd1373efab44037f32642906934d/src/agents/prepared-model-runtime.catalog-access.ts) |
| OpenClaw publication-events source | blob `58603be1451d195d0005a33dbabc9c6beb46196` | [source](https://github.com/openclaw/openclaw/blob/6760613bc5fdfd1373efab44037f32642906934d/src/agents/prepared-model-runtime.publication-events.ts) |
| OpenClaw publication-events tests | blob `8eeb5230d1194cdc1f08acd9e9067b5a14efb552` | [tests](https://github.com/openclaw/openclaw/blob/6760613bc5fdfd1373efab44037f32642906934d/src/agents/prepared-model-runtime.publication-events.test.ts) |
| Historical Lab R018 patch | preserved in this repository | [patch](../patches/openclaw-catalog-retry-r018.patch) |

The current OpenClaw head commit was observed through the public GitHub commit endpoint at `2026-12-24T09:34:55Z`.

## Historical R018 behavior under review

The preserved R018 patch changes two related surfaces:

1. `prepared-model-runtime.catalog-access.ts` passes an explicit third `silent` argument when expiry-triggered provider acquisition is marked pending.
2. `prepared-model-runtime.publication-events.ts` stores background acquisition in a separate `silentPendingProviders` collection, keeps it out of user-visible pending status, and still admits later failures to the refresh-failure record.

The patch also adds two tests for background failure accounting and partial publication after a silent acquisition.

## Current-head observations

Static inspection of the exact current blobs found:

- The identifier `silentPendingProviders` is absent from the current publication-events source.
- `createCatalogAttemptReporter().setPending` currently accepts providers and acquisition kind, but no explicit `silent` argument.
- `acquireCatalog` still distinguishes `request` and `expiry` triggers. The pending marker in the provider path is entered only when `trigger === "request"`; the expiry retry callback calls `acquireCatalog(options, "expiry")` without setting that marker.
- Current publication status retains a single `pendingProviders` reader and separately records `refreshFailures` from failed providers and unavailable outcomes.
- Current tests cover partial native settlement, refresh-status changes, auth rejection versus unavailable refresh, and retained status after acquisition garbage collection. They do not reproduce the two R018 background-provider tests by name or exact structure.

These observations establish that the literal R018 implementation is not present at this current head. They do **not** establish functional equivalence: the expiry-path omission may be an intentional redesign, but static absence of the old marker is not a behavioral regression test.

## Qualification matrix

| Dimension | Result | Reason |
| --- | --- | --- |
| Function | UNKNOWN | Current source differs from R018, but no current-head runtime or focused red/green execution was run. |
| Rights | HOLD for import | Only public source references and immutable blob identities are recorded; no upstream code, data, dependency, or result is copied. |
| Integration | HOLD | No OpenClaw runtime, provider, endpoint, or Lab adapter was executed against this head. |
| Review | UNKNOWN | This document is a bounded maintainer record pending ordinary PR review and hosted checks. |
| Deployment | HOLD | No deployment or production behavior is claimed. |

## Adversarial conclusion

The strongest supported conclusion is: **R018's exact source pattern is absent from OpenClaw `6760613`, while current source structure leaves behavioral equivalence unresolved.** A claim that the bug is fixed, a claim that R018 should be replayed, and a claim of live OpenClaw conformance would all exceed the evidence.

## Next admissible gate

A later qualification may construct a narrowly scoped current-head red/green test using the public source and synthetic provider boundaries, with an explicit expected-failure baseline. It must preserve the exact OpenClaw commit, avoid live credentials and endpoints, and keep any result separate from the Lab's synthetic benchmark cohorts until rights and interface compatibility are independently qualified.