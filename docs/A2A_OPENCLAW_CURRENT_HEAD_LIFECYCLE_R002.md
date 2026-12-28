# OpenClaw current-head lifecycle qualification R002

Observation date: **2026-12-28 UTC**  
Exact upstream revision: `1ecdbfac49e1619ece75a7f2ba128ed378d64747`  
Upstream repository: [openclaw/openclaw](https://github.com/openclaw/openclaw)  
Issue: [Agent Conformance Lab #62](https://github.com/Footloose9/agent-conformance-lab/issues/62)

## Hosted evidence

- Workflow: [OpenClaw current-head lifecycle qualification](../.github/workflows/openclaw-current-head-lifecycle.yml)
- Run: [52227178228](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52227178228)
- Evidence artifact: [lifecycle-evidence-1ecdbfac…](https://github.com/Footloose9/agent-conformance-lab/actions/runs/52227178228/artifacts/18023820216)
- Artifact retention observed through: **2027-03-28**
- Hosted job conclusion: **success**

The workflow fetched the exact upstream commit, verified a clean detached checkout, installed the upstream dependency set with its frozen lockfile, and recorded source identities before executing the lifecycle tests.

## Results

| Stage | Result |
| --- | --- |
| Exact upstream checkout | **PASS** |
| Lifecycle source-identity capture | **PASS** |
| Frozen dependency installation | **PASS** |
| Unmodified current-head lifecycle baseline | **PASS** |
| Deliberate expiry-retry suppression | **EXPECTED RED**; the tests detected the removed behavior |
| Restored-source lifecycle rerun | **PASS** |
| Final source cleanliness | **PASS** |

The deliberate mutation is a negative control, not a product failure. Its purpose is to demonstrate that the lifecycle assertions fail when expiry-triggered acquisition is suppressed.

## Exact source identities

The qualification recorded these current-head Git blob identities:

- `src/agents/prepared-model-runtime.discovery-retry.ts`: `3a3325a9608b04dc01660efe91b11f1855114ce3`
- `src/gateway/server-chat-metadata-lifecycle.catalog-renewal.test.ts`: `6909043c3e697faba58d98b02fdf7c945efc1ade`
- `src/agents/prepared-model-runtime.catalog-access.ts`: `e7fba25145b2bda72f48d66344a071e1d0eb0a61`
- `test/vitest/vitest.gateway-server.config.ts`: `06dffb472e84909602f8ffcd24205d480cdb63d7`
- `pnpm-lock.yaml`: `12542398d9ca471d6e6080e623f45c5f0d02c0e8`

## Bounded disposition

- **Function:** PASS for the tested current-head lifecycle contract.
- **Review/reproducibility:** PASS for this exact hosted workflow and source revision.
- **Rights/import:** HOLD. No upstream code, dependency, or result set was imported into the Lab.
- **Integration:** HOLD. This does not qualify a provider, adapter, endpoint, or external deployment.
- **Historical identity:** UNKNOWN. The run does not prove that this current behavior is identical to the historical R018 patch.
- **General OpenClaw conformance:** NOT_ESTABLISHED.

The lifecycle workflow's manual-dispatch default is advanced to this exact qualified head by the accompanying maintenance change. The separate current-head reporter-probe default remains unchanged because it has not been rerun against this revision.

This record is evidence of one bounded lifecycle qualification, not an adoption, deployment, security, legal, or general conformance claim.
