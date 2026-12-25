# Agent Conformance Lab

Independent public research into the reproducibility, correctness, reliability and interoperability of AI agent frameworks, local inference engines and execution protocols. Formerly **OpenClaw Conformance Lab**: this is the same repository, with its history and existing evidence preserved. It is not an official upstream project or a production agent service.

## Research lanes

| Lane | Upstream / scope | Evidence status |
| --- | --- | --- |
| OpenClaw and ACPX | Existing scoped reproductions and compatibility studies | Existing evidence retained; deployment holds remain |
| Structural-state reasoning | Repository-owned synthetic state/operation fixture and counterfactual evaluation | Synthetic contract implemented; external Kybern source/result admission remains unqualified |
| Hermes Agent | Public agent framework and provider interfaces | Research lane established; no conformance claims yet |
| Cross-agent interoperability | MCP, ACP, ACPX and future interaction protocols; discovery, schema changes, execution lifecycle, cancellation, recovery and error propagation | Proposed; source-bound reproductions required |
| Model and runtime interoperability | Any public or private-declared runtime, transport, model family or execution environment that can satisfy the neutral contract | Proposed; measurements required |
| Additional frameworks and tools | Any integration admitted by evidence and the neutral contract | Case-by-case; no blanket admission |

The core does not privilege, require, or rank any named provider, protocol, runtime, model family, operating system, accelerator, or hosting arrangement. Named integrations in the repository are replaceable extension examples used to test the contract; they are not the definition of the lab.

The [local evidence scorecard](docs/SCORECARD.md) projects recorded results without ranking, metric aggregation, or qualification for publication.

## Agnostic core boundary

The neutral benchmark, adapter, comparison, provenance, and result-store layers must remain independent of concrete protocol names. A new provider, runtime, transport, modality, or future system must be addable as an adapter or imported-result source without changing the core contract. Concrete transformations are isolated, explicitly qualified, and never promoted to universal semantics.

The versioned [neutral adapter manifest](docs/ADAPTER_MANIFEST.md) is the extension boundary for benchmarks, protocols, runners, scorers, telemetry sources, models, agents, and tools. It records pinned subject provenance, interface shape, execution policy, side effects, evidence, and publication boundaries without making any named provider or protocol canonical.
The versioned [typed run-result contract](docs/RUN_RESULT.md) preserves success, failure, timeout, refusal, cancellation, partial, infrastructure-error, and not-run outcomes with cohort, evaluator, artifact, and replay metadata.
The versioned [normalized trace contract](docs/NORMALIZED_TRACE.md) preserves ordered lifecycle, model, tool, protocol, evaluator, and failure events with explicit visibility and redaction boundaries.
The [synthetic adapter dogfood](docs/SYNTHETIC_ADAPTER.md) exercises the adapter, run-result, trace, and artifact-digest contracts end to end without network access or credentials.
The [hosted MCP session qualification](docs/MCP_HOSTED_SESSION_R002.md) exercises a bounded loopback HTTP/JSON-RPC session on GitHub-hosted infrastructure, including transient failure, retry/recovery, falsification, and restored evidence.
The [Federated Structural Workload R001](docs/FEDERATED_STRUCTURAL_WORKLOAD_R001.md) exchanges a versioned Scientia challenge with a deterministic reference agent and independent evaluator on GitHub-hosted infrastructure.
The [Federated MCP Workload R002](docs/FEDERATED_MCP_WORKLOAD_R002.md) executes the same challenge through the pinned official Python MCP SDK while retaining the R001 evaluator.
The [OpenAI Cloud Structural Evaluation R001](docs/OPENAI_CLOUD_STRUCTURAL_R001.md) provides a manual, single-model cloud lane using the same independent evaluator; it never ranks models.
The [structural-state capability track](docs/STRUCTURAL_STATE_CAPABILITY_TRACK.md) exposes the implemented synthetic fixture and its exact external-source boundary.
The [protocol track](docs/PROTOCOL_TRACK.md) keeps MCP and A2A compatibility as separate pinned lanes, while ACP remains a distinct historical/migration lane.
The [A2A/OpenClaw current-head refresh](docs/A2A_OPENCLAW_CURRENT_HEAD_REFRESH_R003.md) records the latest public pins and preserves UNKNOWN/HOLD status where no current-head behavioral run exists.
The [publication boundary](docs/PUBLICATION_BOUNDARY.md) keeps potentially novel, private, or uncertain material private while permitting generic contracts, synthetic fixtures, and reproducible public research.

## Research and contribution discipline

- Search upstream code, issues and open/merged pull requests before opening a new investigation; prefer improving existing work over duplicating it.
- Pin exact public upstream revisions, dependency versions, platforms and evidence. Distinguish observed behavior, hypotheses, synthetic fixtures, real integration tests and production acceptance.
- Reproduce failures and compare against an unmodified baseline. Retain adverse results and uncertainty. Do not claim general conformance from scoped tests.
- Keep upstream notices and applicable licenses with reused material. Hermes Agent's source is MIT-licensed, with a separate third-party OAuth credential and fork notice in its [LICENSE](https://github.com/NousResearch/hermes-agent/blob/main/LICENSE); source reuse does not grant access to upstream registered OAuth clients. Follow its [contribution guide](https://github.com/NousResearch/hermes-agent/blob/main/CONTRIBUTING.md). Check licensing of each dependency and independently authored contribution separately.
- Keep all credentials, private configurations, user data, proprietary implementations and sensitive diagnostic artifacts out of this public repository. Report vulnerabilities through upstream private disclosure channels.
- Use existing manual, resource-bounded public CI policies. No automatic schedules, paid runners, production accounts or live credentials by default.
- Treat Public Integrity checks as advisory evidence of Git-object/path hygiene, not proof of correctness, provenance, redistribution rights or approval. Upstream publication, merge and release require distinct review.
- Keep domain-specific evidence distinct; use shared harnesses only where interfaces and acceptance criteria genuinely align.

## Initial Hermes investigation

Start with source-only discovery of the current public Hermes Agent MCP and provider interfaces. Identify existing upstream tests and reported problems, select a reproducible public workload, pin its source and compare observed behavior with documented contracts. Do not copy private deployments or local conversation data. No Hermes runtime test, patch or new dependency is asserted by this mission update.

---

## Retained OpenClaw research and validation history

Public, independent reproduction and regression-testing workspace for a proposed OpenClaw model-catalog retry fix. This is **not** the official OpenClaw repository, a production Gateway, or a source of operational authority.

### Scope

- Official upstream: https://github.com/openclaw/openclaw
- Pinned upstream commit: `cf5cf7a8c609d8b26bd81495634eda973a2e4742`
- Proposed three-file upstream patch: `patches/openclaw-catalog-retry-r018.patch`
- Patch SHA-256: `E316D1BE4B6F0931987B159FC4A84E9CB3CD0ABF1F1AADDA58F1239F52B00C39`
- Expected scoped Vitest outcome: unmodified baseline **4 passed, 2 failed**; proposed correction **6 passed, 0 failed**.

The manual GitHub Actions workflow fetches that public upstream revision at runtime. The committed repository contains only the patch, minimal test harness, synthetic logging/listener/error stand-ins, fixed dependency manifest, and test instructions. No credentials, real user data, proprietary application source, wallets, or production configurations are needed. Upstream OpenClaw material is MIT-licensed; see `UPSTREAM_OPENCLAW_LICENSE.txt`.

### Run policy

The workflow is **manual-only** (`workflow_dispatch`), uses a standard GitHub-hosted `ubuntu-24.04` runner, read-only contents permission, a ten-minute job timeout, no live credentials, and short-lived report artifacts. Standard GitHub-hosted runners in public repositories are free under GitHub's published policy; see `COST_AND_EXECUTION_POLICY.md`.

The first workflow checks exact patch applicability and six actual Vitest tests using synthetic service boundaries. It is **not** a claim that OpenClaw's complete upstream test suite, whole-source TypeScript check, or running-Gateway end-to-end tests passed. Those require separate evidence.

Any contribution or pull request to the upstream OpenClaw project requires distinct review and authorization. This repository neither signs ledger transactions nor performs production operations.

### Extended upstream validation (manual, resource-bounded)

The additional workflow at `.github/workflows/openclaw-upstream-cloud-validation.yml` uses a verified pnpm 12.15.0 Linux binary and the exact upstream commit and patch. It offers three manually selected gates: `dependency-preflight` (strict frozen lockfile/supply-chain check), `typecheck` (actual upstream TypeScript compiler and source graph, not structural stubs), and `gateway` (the upstream model-catalog freshness integration test that starts test-only Gateway infrastructure). Each gate uses a standard free public Ubuntu runner, has a 20-minute job ceiling, requires no credentials, and retains diagnostic artifacts for seven days.

The gates have independent outcomes. A successful dependency preflight is not TypeScript proof; a scoped typecheck is not a whole-repository typecheck; a passing Gateway test is not production or device validation. The original narrow six-test reproduction remains separately preserved. No automatic schedules or paid runners are configured.

See [VALIDATION_RESULTS.md](VALIDATION_RESULTS.md) for exact run IDs, counts, upstream commit/patch identities, and evidence limitations.

See [ACPX #1005 CLI value regression evidence](ACPX_1005_VALIDATION.md) for the separate source-bound ACPX parser test and its strict baseline acceptance.

See [ACPX #1005 candidate review — mixed-version HOLD](ACPX_1005_CANDIDATE_REVIEW_ONLY.md) before considering the source-only patch for deployment.

See [ACPX #1005 R030 disjoint-owner source review](ACPX_1005_DISJOINT_OWNER_SOURCE_REVIEW.md) for the scoped old-parser negative test, new-source contract proof and remaining mixed-version integration gate.

The [typed metric observation contract](docs/METRIC_OBSERVATIONS.md) preserves
units and explicit missing/not-applicable states in the neutral result stream
while retaining compatibility with legacy numeric metrics.
