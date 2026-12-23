# Model Benchmark Observatory

Public design for a reproducible, provider-agnostic model and agent shootout.

## Purpose

The Observatory records comparable measurements for models, execution runtimes, adapters, benchmark suites, and agent harnesses. The core does not assume a vendor, model family, API style, hosting location, programming language, or transport.

A model may be:

- local or remote;
- open-weight, closed, hybrid, symbolic, or otherwise declared;
- accessed through a process, file exchange, HTTP, SDK, message bus, device interface, batch job, human/imported result, or a future transport;
- used for text, image, audio, video, structured output, tool use, code, or another declared capability.

The project is an evaluation and conformance lab. It is not a model provider, production agent service, deployment controller, or source of authority for private systems.

## Agnosticism requirements

The core MUST NOT:

- enumerate a closed list of providers or model families;
- hardcode an API protocol as the universal interface;
- require a particular runtime, operating system, accelerator, language, or network;
- infer model identity from a display name or ticker;
- treat a provider claim, leaderboard entry, adapter presence, or repository star as evidence of correctness;
- mix results from different adapters unless their manifests establish comparability.

Provider- or runtime-specific integrations belong in replaceable adapters. The core consumes the neutral manifest and adapter contract only.

## Comparable cohorts, not one universal score

A result is comparable only within a declared cohort whose model identity, benchmark revision, harness revision, adapter revision, input/output contract, execution policy, hardware, and scoring rules are compatible.

The Observatory publishes benchmark-specific results, capability-track scorecards, cost/latency/resource measurements, failure rates, reproducibility metadata, and historical records. It does not silently collapse unrelated scores into one best-model ranking. Any derived index must disclose its formula, weights, missing-data treatment, and uncertainty.

## Neutral evaluation layers

### Capability evaluation

Capability suites may measure knowledge, reasoning, mathematics, coding, multilingual performance, instruction following, long context, perception, generation, or any other declared task family.

Candidate public foundations include [EleutherAI lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), [Hugging Face lighteval](https://github.com/huggingface/lighteval), [OpenCompass](https://github.com/open-compass/opencompass), and [Stanford HELM](https://github.com/stanford-crfm/helm). They are sources for adapters or public-result import, not dependencies of the core.

### Agent and interaction evaluation

An interaction suite declares the action space, tool set, conversation protocol, turn budget, grader, sandbox, and failure behavior. A model score without those conditions is not an agent score.

Candidate public foundations include [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai), [LiveBench](https://github.com/LiveBench/LiveBench), [Promptfoo](https://github.com/promptfoo/promptfoo), and [OpenAI Evals](https://github.com/openai/evals).

### Environment and software-task evaluation

Environment suites must declare filesystem scope, network policy, credentials policy, execution privileges, task revision, and grader revision. A successful task is evidence for that cohort, not proof of general reliability.

Candidate public foundations include [Harbor and Terminal-Bench](https://github.com/harbor-framework/terminal-bench), [SWE-bench](https://github.com/SWE-bench/SWE-bench), [EvalPlus](https://github.com/evalplus/evalplus), and [BigCode evaluation harness](https://github.com/bigcode-project/bigcode-evaluation-harness).

### Resource evaluation

Measure time to first output, output rate, request latency, tail latency, throughput, peak memory, context behavior, timeout/crash/refusal rates, and cost or energy when the method is declared.

Resource measurements belong to a model-plus-adapter-plus-runtime-plus-hardware configuration. They are not intrinsic model properties.

## Neutral adapter contract

Every adapter supplies a descriptor and implements the lifecycle defined in [ADAPTER_CONTRACT.md](ADAPTER_CONTRACT.md).

The descriptor declares:

- adapter identity and revision;
- transport family, without restricting future families;
- supported modalities and interaction capabilities;
- request and response contract;
- execution and safety requirements;
- provenance and licensing;
- offline or replacement behavior.

The benchmark core sends a neutral request and receives a neutral result. Vendor-specific fields remain inside an adapter extension namespace and cannot silently become core semantics.

## Run manifest

Every run produces a benchmark-run-manifest.json before execution and preserves it with the result. It identifies model identity and revision, adapter and transport, benchmark and harness revisions, input/generation settings, host/resource conditions, safety/tool policy, result/failure policy, and data classification.

Use benchmark-manifest.schema.json and the dependency-free validator under harness/. Secrets, private prompts, private conversations, credentials, wallet material, and unrestricted endpoint URLs are prohibited. Use opaque endpoint labels rather than URLs containing credentials.

## Public/private boundary

Public artifacts may contain benchmark and harness revisions, public model identifiers, sanitized manifests, aggregate metrics, reproducible non-secret commands, and synthetic fixtures.

Private artifacts may contain private task suites, local conversations, proprietary prompts, sensitive raw outputs, credentials, and internal runtime receipts.

Public results can inform private research, but they do not establish private runtime currentness, Project Brain state, authority, or deployment readiness.

## Continuous operation without uncontrolled spending

Continuous means append-only and event-driven:

- run manually through an approved workflow;
- rerun when a model, benchmark, harness, adapter, runtime, or scoring revision changes;
- import a public result only when provenance is preserved;
- compare new results to the correct historical cohort;
- retain failures and invalidated comparisons.

No Windows Task Scheduler, automatic paid schedule, hidden API usage, or production credential is required. Workflows remain manual or explicitly dispatched until cost and resource policies are separately qualified.

## Upstream discovery and qualification

The [benchmark source catalog](../benchmarks/source-registry-v1.json) is the
durable discovery index, not a score store or dependency manifest. Discovery
waves use named project documentation and GitHub repository search across
capability, historical, code, agent/tool interaction, protocol, multimodal,
security, and resource-measurement families. Include older or archived
benchmarks as historical references; do not rank sources by repository stars,
recency, vendor, or a claim of performance.

For each newly discovered source, record the canonical owner/repository,
exact commit, immutable source links, observed archival status, and root
license metadata at that commit. Keep unresolved licenses on HOLD; do not
infer component, dataset, model-weight or redistribution rights from a root
license classifier. Preserve previous source revisions and review states.

R002 adds fourteen source pins to the existing sixteen catalog entries. The
wave includes text/capability, generated code, interaction/security,
multimodal, historical and resource benchmark foundations. Two new sources
have unresolved root license classifications; BIG-bench is cataloged as
historical because GitHub reports it archived. These are metadata observations,
not independent README, component, dataset, runner or performance qualification.

Prioritize a concrete adapter or import review by workload fit, reproducibility,
rights, and the ability to isolate execution. The next capability review should
compare the existing lm-evaluation-harness and lighteval foundations with the
new OpenCompass and HELM entries, selecting a small explicitly permitted task
before code or dataset reuse. Multimodal and resource tests remain their own
tracks. A new upstream commit or task revision triggers a new scoped review,
not execution or automatic dependency promotion; unsupported sources stay in
the index. This process may be repeated in coverage waves without a paid
inference schedule.

The first scoped implementation is the [lm-evaluation-harness synthetic aggregate format probe](LM_EVAL_AGGREGATE_PROBE.md). It qualifies only fixture conversion into the neutral result stream; real model execution, public result admission and comparability remain separate. The [Scientia graph completion benchmark](SCIENTIA_GRAPH_COMPLETION_BENCHMARK.md) now adds a cross-repository structural-reconstruction fixture with exact ambiguity preservation and explicit refusal cases.

The [LightEval aggregate format probe](LIGHTEVAL_AGGREGATE_PROBE.md) is the independent second framework format, preserving named task/few-shot rows and refusing suite/group averages as individual results.

The [Inspect AI JSON aggregate probe](INSPECT_AI_AGGREGATE_PROBE.md) adds a third independent framework format, selecting a unique scorer entry and retaining task, reducer and sample-completion declarations without executing log code.

The [Harbor single-trial format probe](HARBOR_TRIAL_FORMAT_PROBE.md) qualifies a fourth framework format. It keeps declared package task locks, legacy checksums, agent/model identities, rewards and resource usage separate; real Terminal-Bench result admission remains unqualified.

## Initial local cohort

The Launchpad currently exposes several local model tags. They are an initial test cohort, not a permanent leaderboard. Every run records the exact model identity, resolved revision, adapter identity, runtime revision, and hardware conditions.

### Recorded local observation R001

The first public local observation fixture is recorded under
[local_observations_r001.json](../benchmarks/scientia-graph-completion-v1/local_observations_r001.json).
It uses the declared `local-nemotron4b-partial-unique-triangle-r001` and
`local-nemotron4b-partial-ambiguous-single-edge-r001` observations from the
Scientia graph-completion lane.

The unique-triangle task produced the expected candidate set and unique status.
The ambiguous-single-edge task produced the complete four-item candidate set
and correct candidate count, but reported `unique` instead of the expected
`ambiguous` status. The scorer therefore records candidate enumeration as
correct while preserving the status error; it does not flatten the observation
to a single undifferentiated score.

This is a measured local observation captured without paid inference in CI.
It is not a leaderboard result, a general model-capability claim, or a
comparison with another model. Hardware, runtime, prompt, and execution
metadata remain part of the fixture's provenance boundary, and future results
must enter the same cohort only when those dimensions are compatible.

The same manifest format must support hosted, remote, imported, simulated, and future non-language systems without changing the core schema.

## Evidence labels

Every result uses one of:

- MEASURED_LOCAL
- MEASURED_HOSTED
- IMPORTED_PUBLIC_RESULT
- SYNTHETIC_FIXTURE
- HYPOTHESIS
- INVALIDATED
- UNKNOWN

A benchmark result is evidence about its declared cohort. It is not an authority grant, security certification, legal conclusion, or proof that a model is generally superior.

## Implementation order

1. Validate neutral manifests without network access or third-party packages.
2. Add a reference local-process or local-transport adapter.
3. Add a generic remote adapter only through the declared transport contract; provider integrations remain plugins.
4. Add interaction and environment adapters behind explicit sandbox and resource gates.
5. Add public-result import with source URL, source revision, observation date, and provenance classification.
6. Render static per-track scorecards from immutable result files.
7. Add regression detection for benchmark drift, adapter drift, runtime drift, and scoring drift.

## First-tranche acceptance

- The schema accepts new adapter and transport families without a core code change.
- The validator rejects missing identity/revision fields and secret-like fields.
- The example contains no credentials or private data.
- No runtime dependency, network client, automatic schedule, or provider key is introduced.
- Adapter additions require isolated tests, declared capabilities, and an explicit cost/resource policy.


## Typed resource observations

The neutral result path now preserves typed metric observations for resource and
other measurements: value, unit, and observed/missing/not-applicable status.
Legacy numeric metrics remain compatible. Missingness is not converted to zero,
and units do not override the existing cohort, execution-context, or
result-binding requirements for comparison.
