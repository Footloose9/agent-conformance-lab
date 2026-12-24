# OpenClaw current-head reporter probe R001

**Observation date:** 2026-12-24 UTC  
**Status:** hosted qualification complete; reporter-level function PASS, broader equivalence and integration remain UNKNOWN/HOLD

## Purpose

This record advances issue #62 by testing the current public OpenClaw catalog-publication reporter with synthetic provider values. It does not claim full OpenClaw runtime conformance, adapter compatibility, deployment readiness, or equivalence with the historical R018 patch.

## Exact inputs

| Subject | Revision |
| --- | --- |
| OpenClaw source | `6760613bc5fdfd1373efab44037f32642906934d` |
| OpenClaw publication-events tests | blob `8eeb5230d1194cdc1f08acd9e9067b5a14efb552` |
| Lab probe patch | `patches/openclaw-catalog-retry-current-head-probe-r001.patch` |
| Probe patch SHA-256 | `8899191a092e91e96e5b9daf3af3e5ed11515166ef402689ed23b9c4b84710c4` |
| Runner | GitHub Actions run [51559843465](https://github.com/Footloose9/agent-conformance-lab/actions/runs/51559843465), manual dispatch, Ubuntu 24.04 |
| Runtime inputs | synthetic values only; no credentials, providers, live endpoints, or local inference |

## Probe protocol

The workflow preserves the exact upstream checkout and executes four bounded stages:

1. Run the unmodified current-head publication-events test file as the baseline.
2. Apply a test-only patch containing two synthetic assertions:
   - a provider failure is retained as a refresh failure without creating a visible pending marker;
   - a failed sibling remains represented after a partial publication for another provider.
3. Run the patched test file and require green.
4. Mutate one production line only to suppress failure admission, require the probe to turn red, restore the exact source, and require the probe to turn green again.

The deliberate mutation is a sensitivity control. It is not a proposed OpenClaw change.

## Hosted result

All workflow stages completed successfully:

| Stage | Observed result |
| --- | --- |
| Exact OpenClaw checkout | PASS |
| Frozen dependency installation | PASS |
| Unmodified current-head baseline | 1 file, 5 tests passed |
| Patch integrity and application | PASS |
| Current-head probe | 1 file, 7 tests passed |
| Deliberate production negative control | Expected red; exit 1, 6 tests failed and 1 unrelated test passed |
| Restored-source probe | 1 file, 7 tests passed |

The negative control demonstrates that the added assertions are sensitive to suppression of failure admission. It does not prove that the historical R018 implementation is required or that the full expiry retry path is equivalent.

## Evidence boundary

The successful run supports **PASS for the scoped reporter contract tested here**. It does not prove that the full expiry retry path, Gateway behavior, provider integrations, or Agent Conformance Lab adapter are equivalent to R018.

A failed baseline, failed patch application, failed green run, or failed restoration keeps the result **UNKNOWN/HOLD** and requires diagnosis before any conclusion.

## Qualification matrix

| Dimension | Result | Reason |
| --- | --- | --- |
| Function | PASS, reporter-level scope only | Current-head baseline, probe, expected red control, and restored green rerun all completed. |
| Rights | HOLD for import | No upstream code, data, credentials, or result set is redistributed. |
| Integration | HOLD | No Lab adapter or live OpenClaw runtime is exercised. |
| Review | PASS for hosted reproducibility | The workflow and exact inputs are pinned and the run completed deterministically. |
| Deployment | HOLD | No deployment or production behavior is claimed. |

The historical R018 implementation and its current-head probe remain separate artifacts. No production correction is proposed by this workflow.
