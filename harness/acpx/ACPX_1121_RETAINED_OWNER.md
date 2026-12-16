# ACPX #1121 retained-owner regression

Research-only harness for [upstream issue #1121](https://github.com/openclaw/acpx/issues/1121).
It runs the actual compiled queue owner, CLI and ACP client against a synthetic adapter derived at execution time from upstream's retained-owner test fixture. It does not install or replace a live ACPX instance.

## Preparation

Use two isolated checkouts of upstream ACPX, or one checkout for same-version tests. The accepted baseline is `3b4282d2b8776f1f24474482c6fb65d34b61a768`; the earlier owner used in prior mixed-version research is `48c1615057ae43893f80868f81cd3ee0445eb0ae`. Use Node 24.19.0 and the package manager pinned by each checkout. In each checkout:

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
pnpm run build:test
```

Then run from any directory:

```sh
node /path/to/lab/harness/acpx/acpx-1121-retained-owner.mjs /path/to/client /path/to/owner baseline
```

Use `fixed` in place of `baseline` when testing a proposed correction. An optional fourth argument selects the parent of a newly created evidence directory. Otherwise the OS temporary directory is used. The runner deliberately removes catalog fields only in its own isolated test record, and uses both HOME and USERPROFILE. It never uses a real provider. Keep the upstream checkouts separate from live sessions. The synthetic adapter is generated from the upstream fixture, with source anchors checked; an incompatible fixture should fail rather than silently change the test.

## Acceptance checks

Five checks per scenario (idle and active): lifecycle continuity and cleanup; catalogless selector outcome; normalized positive control; exact programmatic setter rejection without a mutation; opaque whitespace preservation. Baseline mode asserts the known failure, so a zero runner exit is evidence that the failure was reproduced, not a production pass. Fixed mode requires normalized CLI output and exactly one normalized adapter request in both scenarios. It retains the same exact-setter and opaque-value controls.

Observed on Windows, Node 24.19.0, accepted client and accepted owner: baseline 10/10 checks, no failures, runner exit 0. Earlier mixed-version and candidate evidence is recorded in [the research discussion](https://github.com/Footloose9/agent-conformance-lab/pull/1#issuecomment-7726400550). The one-line shared-setter normalization experiment is rejected as a production correction: it changes exact programmatic setter behavior. The new harness is not an upstream patch, and the portable runner has not yet been independently executed on other operating systems or every newer revision.

The runner retains local wire logs and evidence; redact local paths or other environment-specific material before sharing outputs. No CI workflow, paid service or credentials are introduced by this contribution.

## Maintainer reconciliation — 2026-12-16

Upstream [#1124](https://github.com/openclaw/acpx/pull/1124) merged at `a8f638a10014787c058e63376a65829e53e6d12e`. The historical baseline and experimental candidate results above do not independently qualify that revision. On descendant `64b78c789a8b69b5a62c01384951617f3c4cf3c2`, native Windows regression execution encountered raw-command launch rejection and timeout. A local structured-argv adaptation first failed due to a redundant import; after correcting that adaptation, idle timed out and active failed session resolution during cleanup. Separate idle-only execution reproduced the timeout. These are negative qualification observations, not proof of a model-normalization defect. Real-provider interoperability remains untested. Historical research only; no competing implementation or release recommendation.
