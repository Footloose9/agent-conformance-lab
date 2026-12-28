# A2A/OpenClaw Current-Head Reporter Qualification — R002

- Observation date: 2026-12-28 UTC
- Tracking issue: [#62](https://github.com/Footloose9/agent-conformance-lab/issues/62)
- Hosted workflow: [OpenClaw current-head reporter probe](https://github.com/Footloose9/agent-conformance-lab/actions/workflows/openclaw-current-head-probe.yml)
- Hosted run: [52229057646](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52229057646)
- Agent Conformance Lab base: `7e3bd834bbc503b442f99ec87c20fc6564f51059`
- Exact OpenClaw head: `d088bc023b06ce5e3551a105c5a7dc83ea091e91`
- OpenClaw head commit: [d088bc0](https://github.com/openclaw/openclaw/commit/d088bc023b06ce5e3551a105c5a7dc83ea091e91)

## Purpose

This record qualifies the reporter-level contract exercised by the current-head probe. It does not establish general OpenClaw conformance, provider compatibility, deployment readiness, security properties, or rights to import third-party result data.

## Source identity

The hosted run verified the following current-head inputs:

- `src/agents/prepared-model-runtime.publication-events.ts`
  - blob: `58603fbe1451d195d0005a33dbabc9c6beb46196`
- `src/agents/prepared-model-runtime.publication-events.test.ts`
  - blob: `8eeb5230d1194cdc1f08acd9e9067b5a14efb552`
- `test/vitest/vitest.agents-core.config.ts`
  - blob: `08540dd57e6ee66add3828e69b7d2c3d062e2c7c`
- `pnpm-lock.yaml`
  - blob: `12542398d9ca471d6e6080e623f45c5f0d02c0e8`

## Hosted results

The run completed successfully with these bounded observations:

- Exact OpenClaw commit checkout: PASS
- Frozen dependency installation: PASS
- Unmodified current-head baseline: PASS
- Probe-test integrity and application: PASS
- Current-head reporter probe: GREEN
- Deliberate production negative control: expected RED detected; workflow step PASS
- Restored-source reporter rerun: GREEN
- Final cleanup: PASS

The negative control is material: the workflow detected the intended failure when the production source was deliberately altered, then returned to green after restoration. This supports the tested reporter-level regression signal; it is not evidence of broader system correctness.

## Evidence retention limitation

Run `52229057646` has no uploaded artifact because it predates the evidence-retention change in this workflow. Evidence for that qualification therefore consists of the hosted run metadata and step conclusions; it is not retroactively archived as a build artifact.

The workflow now includes a pinned artifact-retention step for future runs. It retains only the requested revision, exact source identities, and bounded test logs. It does not retain the upstream source tree, and it does not retroactively create an artifact for run `52229057646`.

## Disposition

| Scope | Status |
|---|---|
| Reporter-level contract exercised by this probe | PASS |
| Exact hosted-run reproducibility record | PASS |
| General OpenClaw conformance | NOT ESTABLISHED |
| Provider or endpoint compatibility | NOT ESTABLISHED |
| Deployment or operational readiness | NOT ESTABLISHED |
| Security assurance | NOT ESTABLISHED |
| Rights or permission to import third-party result data | HOLD |
| Integration or promotion into the Lab’s conformance portfolio | HOLD |
| Equivalence to historical R018 material | UNKNOWN |

The manual workflow default is pinned to OpenClaw head `d088bc023b06ce5e3551a105c5a7dc83ea091e91` after this hosted qualification. Any future head qualification must repeat the exact-checkout, baseline, probe, negative-control, and restoration sequence.
