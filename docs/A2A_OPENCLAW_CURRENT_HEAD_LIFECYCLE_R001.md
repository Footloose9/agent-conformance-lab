# OpenClaw current-head lifecycle qualification R001

**Observation date:** 2026-12-24 UTC  \
**Status:** qualified for the tested lifecycle scope

## Scope

This qualification runs OpenClaw's existing current-head lifecycle tests against the exact public commit. The test suite covers:

- published catalog renewal;
- expired inventory observation;
- settled renewal publication and failure reporting;
- recovery after renewal failure;
- exponential backoff for consecutive expiry failures.

The workflow does not add a production correction, import upstream code, use credentials, contact live providers, or run local inference.

## Exact source identities

| Subject | Revision |
| --- | --- |
| OpenClaw commit | `6760613bc5fdfd1373efab44037f32642906934d` |
| Discovery-retry source | blob `3a3325a9608b04dc01660efe91b11f1855114ce3` |
| Catalog-access source | blob `e7fba25145b2bda72f48d66344a071e1d0eb0a61` |
| Lifecycle test source | blob `6909043c3e697faba58d98b02fdf7c945efc1ade` |
| Test configuration | `test/vitest/vitest.gateway-server.config.ts` |
| Hosted workflow run | [51689483644](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51689483644) |
| Hosted job | `159784126006` |
| Runner | GitHub Actions, manual dispatch, Ubuntu 24.04 |

## Adversarial results

| Stage | Result | Evidence |
| --- | --- | --- |
| Exact checkout and source identities | PASS | Exact commit and all pinned blobs verified |
| Frozen dependency installation | PASS | `pnpm install --frozen-lockfile` completed without lockfile drift |
| Unmodified lifecycle baseline | PASS | 1 test file, 6 tests passed |
| Deliberate expiry-retry suppression | PASS as falsification | Expected failure observed: 4 calls expected, 3 observed; exit 1 |
| Restored lifecycle rerun | PASS | 1 test file, 6 tests passed |

The negative control modified only the disposable hosted checkout. The exact upstream source was restored before the final rerun, and the hosted job completed successfully.

## Qualification boundary

The result supports **PASS for the expiry, retry/backoff, renewal, failure-publication, and recovery behavior represented by OpenClaw's existing lifecycle tests at this exact commit**. It demonstrates that the test suite detects suppression of expiry retry.

It does not prove all OpenClaw behavior, provider interoperability, Agent Conformance Lab adapter compatibility, or deployment readiness. It also does not, by itself, establish that the current implementation is identical to the historical R018 artifact; that identity-level mapping remains **NOT_ESTABLISHED** unless the R018 source and acceptance criteria are separately recovered.

| Dimension | Result |
| --- | --- |
| Function, tested lifecycle scope | PASS |
| Rights for import or redistribution | HOLD |
| Integration with Agent Conformance Lab | HOLD |
| Review and reproducibility | PASS |
| Deployment | HOLD |
