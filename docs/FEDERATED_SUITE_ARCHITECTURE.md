# Federated Agent Conformance Suite
## Adversarial review and standardization plan

Status: proposed architecture
Scope: public open-source repositories and their public interoperability boundaries
Authority: this document is a design and coordination record. It does not establish private-system authority, cryptographic currentness, or permission to publish private material.

## Executive conclusion

The correct target is a federated open-source suite, not a monolithic benchmark and not a universal leaderboard.

A monolith would fail for structural reasons:

- protocols, models, agents, tools, browsers, terminals, and safety environments have different contracts;
- benchmark scores are only comparable within explicit cohorts;
- many upstream projects have their own maintainers, licenses, data terms, and release cadence;
- live agent evaluation can create filesystem, network, credential, and financial side effects;
- a single aggregate score would conceal failures, refusals, timeouts, evaluator disagreement, and protocol-specific behavior.

The suite should therefore have one neutral conformance and evidence core, surrounded by replaceable tracks:

1. neutral identity, manifest, run, result, provenance, and comparison schemas;
2. protocol technology-compatibility tracks;
3. benchmark catalog and import adapters;
4. sandboxed runners and environment drivers;
5. deterministic and model-judged scorers;
6. safety, security, isolation, and side-effect tracks;
7. immutable result and evidence publication;
8. cohort-specific scorecards and reports;
9. Public Integrity checks for repository and artifact hygiene;
10. domain dogfooding across the public research repositories.

The suite's value is federation, reproducibility, provenance, and disciplined comparison. It must not claim to replace every excellent upstream project.

## Adversarial findings

### 1. Scope explosion

"Everything across GitHub" is a discovery objective, not an implementable repository boundary. The suite needs a catalog of external capabilities and thin adapters, not wholesale imports of every benchmark and harness.

Acceptance condition: a new benchmark, protocol, model backend, or runner can be added through a versioned extension without editing the neutral core.

### 2. Agnostic does not mean omniscient

Agnostic means that the core contract does not require a particular vendor, model family, API, transport, runtime, or protocol. It does not mean that every integration must be built into the core.

The core must remain transport-neutral and provider-neutral. Named protocols and providers belong in extension packages, examples, or independent tracks.

### 3. Protocol conformance is not model capability

Passing an MCP or A2A compatibility test establishes behavior against a protocol contract. It does not establish intelligence, safety, usefulness, or interoperability with every implementation.

Likewise, an adapter that can invoke a model does not prove that the adapter is correct or that the model is comparable to another model.

Every report must distinguish:

- protocol conformance;
- adapter validity;
- task capability;
- safety/security behavior;
- reproducibility;
- evidence integrity.

### 4. Benchmark comparability is conditional

No result may be compared without recording the benchmark revision, task set, model identity, model revision or digest, declared instruction context, tool definitions, evaluator, decoding parameters, environment image, hardware, seed policy, timeout, retry policy, and scoring version.

Scores must be grouped into explicit cohorts. A failed run, refusal, timeout, infrastructure error, evaluator disagreement, and missing output are different states and must not be silently converted to zero.

### 5. Benchmark drift and contamination

Tasks change. Dependencies change. model providers change. Test sets leak. Judge models drift. A current score is not automatically comparable with a historical score.

The suite must preserve immutable source references and make contamination, leakage, revision changes, and evaluator changes visible.

### 6. Model-as-judge risk

LLM judges can be useful, but they are not neutral ground truth. The suite must prefer deterministic checks where feasible and record judge model, version, prompt, rubric, temperature, calibration set, inter-rater disagreement, and adjudication policy where a judge is used.

A judge result is evidence about an evaluation procedure, not an intrinsic property of a model.

### 7. Live side effects and hostile environments

Tools, browser tasks, terminal tasks, and agent environments can expose credentials, modify files, make network requests, or execute destructive actions. Tool output is untrusted data and may contain adversarial instructions. A benchmark task can be malicious or simply unsafe.

Default behavior must be offline or sandboxed. Network, device access, secrets, signing, trading, publishing, and mutation require explicit opt-in and a recorded policy. The suite must preserve the distinction between observation and authority.

### 8. Licensing and data restrictions

The suite cannot copy benchmark data, model outputs, prompts, or security test cases merely because a repository is public. Each catalog entry must record license, data terms, attribution requirements, redistribution status, maintenance state, and whether only metadata or a thin adapter may be included.

Restricted or sensitive material must remain an external reference with a reproducible retrieval instruction, not be silently mirrored.

### 9. Reproducibility is more than a score

A result without an exact source, environment, command, configuration, artifact digest, and failure record is not a reproducible result. Re-running a command later is not enough if the source or environment has changed.

Every result should be replayable when the source and environment remain available, and otherwise should preserve an honest reason for non-replayability.

### 10. Integrity is not correctness

Public Integrity can establish useful facts about repository state, hashes, lineage, licensing signals, secrets, dependency metadata, and publication records. It cannot by itself prove that an agent is safe, that a benchmark is valid, that a legal conclusion is correct, or that a model score generalizes.

Integrity findings must be imported as versioned evidence with scope and limitations.

### 11. Public/private boundary

Public repositories can provide reusable methods, schemas, synthetic fixtures, and openly licensed evidence. They cannot establish the current state or authority of private Fabrica Ultima, Project Brain, or local control-plane software.

The public suite may inform private work. It must never silently publish private paths, prompts, credentials, raw traces, proprietary artifacts, or claims of native acceptance.

### 12. Governance and external contributors

External contributors will add valuable adapters and benchmark sources, but unverified claims must not enter the canonical catalog as facts. Contributions need source review, license review, reproducibility checks, security review, and clear evidence classification.

The suite must respond to contributors without converting enthusiasm, popularity, or a passing CI run into a conformance claim.

## Suite topology

The suite is a federation of repositories and packages with explicit contracts.

| Layer | Primary responsibility | Design rule |
| --- | --- | --- |
| Neutral core | identities, manifests, lifecycle, results, provenance, comparisons, schemas | no vendor or protocol is canonical |
| Protocol tracks | MCP, A2A, legacy ACP compatibility, and future protocols | use upstream specifications and TCKs; do not fork them into the core |
| Benchmark catalog | source metadata, licenses, revisions, adapters, limitations | catalog first; import only what is permitted |
| Runners | process, HTTP, SDK, container, browser, terminal, device, and remote execution | isolated, policy-driven, no implicit credentials |
| Scorers | deterministic checks, rubric judges, safety detectors, adjudication | record evaluator identity and uncertainty |
| Evidence ledger | append-only run manifests, artifacts, hashes, failures, and lineage | preserve failures and partial results |
| Scorecards | cohort-specific reports, comparisons, and visualizations | no universal score |
| Integrity | repository, artifact, dependency, license, and publication checks | evidence and hygiene, not certification |
| Domain tracks | legal, scientific, historical, repository archaeology, and other workloads | domain claims remain scoped to their evidence |

## Recommended repository organization

### agent-conformance-lab

Role: neutral public core.

Own:

- versioned schemas;
- adapter contracts;
- run lifecycle;
- result and evidence records;
- provenance validation;
- comparison and cohort rules;
- source registry interfaces;
- catalog-bound public imports;
- conformance profile format;
- neutral synthetic fixtures;
- contract and adversarial tests.

Do not add provider-specific logic to the core merely to increase the number of integrations.

### agent-conformance-protocols

Role: protocol compatibility federation.

Initial tracks:

- MCP specification-version conformance;
- A2A technology compatibility;
- ACP as a historical and compatibility lane with an explicit migration path to A2A;
- future protocols only after their specifications, test suites, and license terms are identified.

Use upstream conformance suites, inspectors, SDKs, and technology compatibility kits through pinned adapters. The repository should report expected failures, unsupported requirements, and version boundaries instead of reducing everything to pass/fail.

### agent-conformance-benchmarks

Role: benchmark source catalog and adapters.

Organize by evidence track:

- language and reasoning;
- tool and function calling;
- multi-turn user-and-tool interaction;
- browser and web environments;
- terminal and software engineering;
- safety and security;
- protocol behavior;
- memory and state;
- latency, cost, and resource usage;
- domain-specific workloads.

Each entry needs a stable source identifier, upstream URL, commit or release, license/data status, task scope, scoring method, known limitations, maintenance state, and adapter status. The catalog must permit entries that are metadata-only or excluded.

### agent-conformance-runners

Role: policy-driven execution.

Provide replaceable drivers for:

- local process;
- HTTP and streaming APIs;
- SDK invocation;
- container and VM environments;
- browser automation;
- terminal and repository tasks;
- remote execution;
- human-in-the-loop checkpoints.

Runners must emit normalized traces and run manifests. They must not contain credentials, silently broaden permissions, or make a production side effect look like a benchmark result.

### agent-conformance-results

Role: public sanitized evidence publication.

Store immutable or content-addressed result records, manifests, artifacts, and release indexes. Keep private raw traces out of this repository. Public outputs must identify redaction, aggregation, missing artifacts, and replay limitations.

### agent-conformance-dashboard

Role: public reporting surface.

Display cohort-specific comparisons, coverage, failures, confidence or uncertainty, evaluator identity, source revisions, and reproducibility status. It must make it difficult to mistake a partial cohort for a global ranking.

### agent-conformance-integrity

Role: Public Integrity integration and cross-repository evidence.

Generate machine-readable checks for:

- repository identity and visibility;
- branch and remote lineage;
- file inventory and content hashes;
- license and attribution signals;
- secret and credential exposure;
- dependency and workflow metadata;
- pinned action and tool versions;
- publication status;
- provenance and result references;
- open issues, pull requests, and review state.

The app's output is an integrity observation. It is not a correctness certification, security certification, legal opinion, or authority transfer.

## Existing repository role map

| Repository | Intended role | Immediate standardization |
| --- | --- | --- |
| agent-conformance-lab | neutral core | retain current core; add profiles, cross-repo registry, and architecture contracts |
| hyperfabric-evolution | public research umbrella and dogfooding track | consume neutral contracts; keep blockchain, interoperability, automation, and evidence research domain-scoped |
| acpx | ACP client and agent-launch compatibility surface | treat as an adapter/runner integration; do not make its agent list the suite's canonical model universe |
| clawmas-repository-archaeologist | repository archaeology benchmark and evidence-producing agent | add a conformance profile and a deterministic adapter; preserve its read-only and no-deletion boundary |
| scientia-universalis | scientific evidence and knowledge-atlas track | expose source, uncertainty, revision, and unit metadata through the neutral evidence schema |
| pro-se-legal-assistant | legal research domain track | add jurisdiction, time, authority, citation, and human-review fields; do not market it as a functioning legal assistant without evidence |
| hyperfabric-exchange | noncanonical coordination and review record | consume promotion manifests and provenance; never confuse exchange state with canonical project state |
| footloose9.github.io | publication and navigation surface | publish generated reports and links; keep source repositories canonical |
| GuyFawkesGunpowderPlot | incomplete or historical public repository | first establish identity, purpose, license, status, and CI before assigning a suite role |
| project-brain-control-plane | private control-plane boundary | no public dependency or raw artifact export |
| soho-brain | private software boundary | no public dependency or private-state publication |
| hyperfabric-exchange private material | private coordination boundary | publish only reviewed, sanitized, explicitly promoted records |
| openclaw-conformance-lab-prepublic-archive | private archive | preserve as archive; do not treat it as a public conformance authority |
| ghost-of-guy-fawkes | private domain workspace | expose only synthetic or explicitly public adapters and evidence |

This map is a working classification, not permission to merge, delete, rename, or publish anything.

## Common public repository profile

Every public repository participating in the suite should add a small machine-readable profile and a human-readable publication status record.

The profile should include:

- repository identity and default branch;
- suite role;
- public/private boundary;
- license and attribution;
- upstream and fork/clone lineage;
- canonicality status;
- supported interfaces and protocols;
- test and verification commands;
- evidence classes produced;
- known limitations;
- dependency and runtime requirements;
- maintainer and contribution path;
- security contact;
- last reviewed commit;
- whether generated artifacts are authoritative, derived, or archival.

Recommended shared files:

- LICENSE;
- README.md;
- CONTRIBUTING.md;
- CODE_OF_CONDUCT.md;
- SECURITY.md;
- SUPPORT.md;
- CITATION.cff;
- CODEOWNERS;
- PUBLICATION_STATUS.md;
- PROVENANCE.md;
- conformance-profile.json;
- SPDX/REUSE metadata where appropriate;
- issue and pull-request templates;
- CI for tests, schemas, provenance, and integrity checks.

Scaffolding is not a claim that every repository is complete. Status must explicitly say implemented, adapter-ready, cataloged, proposed, archival, private, or excluded.

## Dogfooding flow

The public repositories should exercise one another through published contracts:

1. a source registry records an upstream benchmark, protocol, tool, or evidence source;
2. a benchmark or protocol manifest pins its revision, license status, and limitations;
3. a runner invokes the subject in a policy-controlled environment;
4. the subject emits normalized events, artifacts, and a run manifest;
5. scorers produce deterministic or judged findings with evaluator metadata;
6. the evidence ledger validates hashes, lineage, and failure states;
7. the comparator assigns the result to a compatible cohort;
8. the dashboard renders a scoped scorecard;
9. Public Integrity audits the repository and publication artifacts;
10. a promotion manifest records what is public, derived, reviewed, and still uncertain.

The same flow should be used by the archaeology, scientific, legal, Hyperfabric, protocol, and model-evaluation tracks. The result is cross-repository dogfooding without making any domain a hidden authority for another domain.

## What to reuse from the open-source ecosystem

Reuse through adapters, references, and upstream contribution—not copied code or a second incompatible implementation.

High-value integration targets include:

- EleutherAI lm-evaluation-harness and Hugging Face lighteval for broad model/task evaluation;
- HELM for transparent, multi-provider, multi-metric evaluation concepts, with maintenance status recorded;
- Inspect AI for composable datasets, solvers, tools, scorers, agents, sandboxes, and evaluation logs;
- BrowserGym for browser-agent environments;
- SWE-bench for real software-engineering issue evaluation;
- Harbor and Terminal-Bench for scalable agent environments and terminal tasks;
- BFCL for function and tool calling;
- tau-style benchmarks and ToolSandbox for stateful user/tool interaction;
- AgentDojo for agent and tool-use security evaluation;
- Garak for vulnerability scanning;
- official MCP conformance and Inspector tooling;
- official A2A TCK and Inspector tooling;
- OpenTelemetry GenAI semantic conventions for normalized agent/model/tool traces.

The suite should maintain a source-and-license matrix and add a thin adapter only after reviewing:

- license and data terms;
- maintenance and release health;
- reproducibility;
- security posture;
- runtime cost;
- supported environments;
- whether the project is a benchmark, a runner, a scorer, a protocol implementation, or merely a list;
- whether its results are deterministic, judged, or environment-dependent.

Do not import another project's leaderboard as if it were a neutral fact. Import its source, methodology, revision, and limitations.

## Required adversarial test program

The core and every runner should test at least:

- malformed and schema-valid-but-semantic-invalid manifests;
- duplicate identities and same-name/different-content sources;
- stale, missing, or changed source references;
- forged or internally consistent-but-false hash chains;
- version mismatches and unsupported protocol requirements;
- timeouts, cancellation, retries, partial results, and interrupted publication;
- nondeterministic outputs and judge disagreement;
- adversarial instructions in tool, browser, repository, and benchmark content;
- malicious or overbroad tool schemas;
- attempted filesystem, network, credential, signing, trading, or publication side effects;
- benchmark leakage and contaminated fixtures;
- adapter claims that exceed actual coverage;
- replay failure after source or environment changes;
- accidental leakage of private paths, secrets, prompts, or raw traces.

Each failure should remain visible as a typed result. A failed conformance test is useful evidence and must not disappear behind a single aggregate score.

## Phased implementation order

### Phase 0: census and boundaries

Read-only census of all repositories, branches, remotes, forks, clones, visibility, licenses, workflows, and external lineage. Produce a machine-readable repository registry. No deletion, merge, rename, or publication promotion.

### Phase 1: stabilize the neutral core

Freeze the current manifest, run, result, provenance, comparison, source-registry, and public-import contracts. Add schema versioning, compatibility rules, and a generic adapter template.

### Phase 2: standardize public repository metadata

Add conformance profiles, publication status, provenance, license/attribution, security, contribution, and CI scaffolding to each public repository. Assign roles only after identity and lineage are explicit.

### Phase 3: build the protocol track

Add thin adapters for official MCP conformance and Inspector tooling and official A2A TCK/Inspector tooling. Keep ACP as a versioned compatibility and migration record, not a competing canonical standard.

### Phase 4: build runners and traces

Implement policy-controlled process, HTTP, SDK, container, browser, terminal, and remote runners. Normalize model, agent, tool, environment, and evaluator events. Adopt OpenTelemetry-compatible semantics where appropriate without requiring a single telemetry vendor.

### Phase 5: build the benchmark catalog

Catalog external suites by track. Record licenses and revisions before adding adapters. Start with reproducible, permissively reusable, high-value sources and add restricted sources as metadata-only entries.

### Phase 6: build evidence publication and scorecards

Publish sanitized result bundles, replay instructions, cohort definitions, failure distributions, evaluator metadata, uncertainty, and coverage. Provide a static report first; add a dashboard only after the data contract is stable.

### Phase 7: dogfood across the estate

Run the archaeology, scientific, legal, Hyperfabric, and protocol tracks through the same contracts. Add synthetic fixtures where public exposure is not appropriate. Verify that each domain can consume and produce evidence without changing the neutral core.

### Phase 8: Public Integrity integration

Run integrity checks in each public repository and on each result publication. Import findings as scoped, versioned evidence. Keep integrity checks advisory until their own reproducibility and false-positive behavior are qualified.

### Phase 9: contributor and release governance

Publish contribution labels, source-review rules, security disclosure, release policy, deprecation policy, and response expectations. Every public claim should link to its source, revision, run manifest, result, and limitations.

## Non-negotiable invariants

- No vendor, model family, API, protocol, or cloud provider is canonical in the neutral core.
- No score is published without a source, revision, cohort, evaluator, and provenance record.
- No universal ranking is presented as a scientific fact.
- No live side effect occurs by default.
- No credential, secret, private path, or private raw trace enters a public artifact.
- No external benchmark is copied without license and data review.
- No failed or partial run is silently discarded.
- No public integrity result is described as correctness or authority.
- No public repository is promoted to canonical status by implication.
- No repository is deleted, merged, renamed, or made public by this plan.
- Any claim remains bounded by the evidence that actually supports it.

## First acceptance gates

The suite is ready for the next implementation stage when:

1. every public participating repository has a conformance profile and publication status;
2. the central registry distinguishes public, private, archival, derived, and canonical records;
3. an external benchmark can be cataloged without copying its data;
4. a new runner can be added without modifying the neutral core;
5. MCP and A2A tests can be imported with exact protocol-version metadata;
6. a run preserves success, failure, timeout, refusal, and infrastructure-error states;
7. a scorecard refuses incompatible cohort comparisons;
8. Public Integrity findings are versioned and scoped;
9. the complete public path can be replayed from a clean checkout;
10. adversarial tests demonstrate rejection of forged provenance and unsafe side effects.

## Immediate next work

The highest-leverage sequence is:

1. merge this architecture record into agent-conformance-lab;
2. add the shared conformance profile and publication-status templates;
3. create the public repository registry and lineage map;
4. scaffold profiles in each public repository without changing domain behavior;
5. add the protocol-track adapter boundary;
6. add the runner and normalized trace contracts;
7. catalog the external benchmark ecosystem with license and maturity status;
8. integrate the first official TCKs and benchmark adapters;
9. dogfood the contracts across Hyperfabric, Scientia, legal research, and archaeology;
10. add Public Integrity as a cross-repository evidence and publication gate.

The definition of “best” here is not the largest list of model names. It is the strongest auditable chain from source to execution to evidence to bounded claim, with no hidden vendor centrality and no loss of sovereign control over the software or the repositories.
