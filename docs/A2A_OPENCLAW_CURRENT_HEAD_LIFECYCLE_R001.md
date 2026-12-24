# OpenClaw current-head lifecycle qualification R001

**Observation date:** 2026-12-24 UTC  
**Status:** pending hosted execution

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
| Test configuration | `test/vitest/vitest.gateway-database-workers.config.ts` |
| Runner | GitHub Actions, manual dispatch, Ubuntu 24.04 |

## Adversarial protocol

1. Run the unmodified official lifecycle test file and require green.
2. Replace only the expiry retry callback with a no-op in the disposable hosted checkout.
3. Require the lifecycle test file to turn red.
4. Restore the exact source and require the lifecycle test file to return green.

The negative control is a sensitivity test, not a proposed upstream change.

## Qualification boundary

If all stages pass, the result supports **PASS for the lifecycle behavior represented by OpenClaw's existing tests at this exact commit** and demonstrates that the test suite detects suppression of expiry retry. It does not prove all OpenClaw behavior, provider interoperability, Agent Conformance Lab adapter compatibility, or deployment readiness.

Until the hosted run completes:

| Dimension | Result |
| --- | --- |
| Function | UNKNOWN |
| Rights | HOLD for import |
| Integration | HOLD |
| Review | UNKNOWN |
| Deployment | HOLD |
