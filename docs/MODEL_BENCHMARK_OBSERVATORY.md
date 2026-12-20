# Model Benchmark Observatory

Public design for a reproducible, multi-provider model and agent shootout.

## Purpose

The Observatory records comparable measurements for models, runtimes, providers, and agent harnesses without treating any single leaderboard as universal authority. It covers local models, OpenAI-compatible endpoints, hosted providers, OpenRouter, tool-using agents, terminal environments, software-engineering tasks, and imported public results with preserved provenance.

The project is an evaluation and conformance lab. It is not a model provider, production agent service, deployment controller, or source of authority for private systems.

## Comparable cohorts, not one universal score

A result is comparable only within a declared cohort whose model identity, benchmark revision, harness revision, prompt/configuration, runtime, hardware, and scoring rules are compatible.

The Observatory publishes benchmark-specific results, capability-track scorecards, cost/latency/resource measurements, failure rates, reproducibility metadata, and historical records. It does not silently collapse unrelated scores into one best-model ranking. Any derived index must disclose its formula, weights, missing-data treatment, and uncertainty.

## Evaluation layers

### Standard model evaluation

Candidate foundations:

- [EleutherAI lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness)
- [Hugging Face lighteval](https://github.com/huggingface/lighteval)
- [OpenCompass](https://github.com/open-compass/opencompass)
- [Stanford HELM](https://github.com/stanford-crfm/helm), retained as a historical and maintenance-mode reference

This layer measures knowledge, reasoning, mathematics, coding, multilingual performance, instruction following, and long context.

### Agent and tool evaluation

Candidate foundations:

- [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai)
- [LiveBench](https://github.com/LiveBench/LiveBench)
- [Promptfoo](https://github.com/promptfoo/promptfoo)
- [OpenAI Evals](https://github.com/openai/evals)

This layer declares the tool set, interaction protocol, number of turns, grader, sandbox, and failure behavior. A model score without those conditions is not an agent score.

### Terminal and software-engineering evaluation

Candidate foundations:

- [Harbor and Terminal-Bench](https://github.com/harbor-framework/terminal-bench)
- [SWE-bench](https://github.com/SWE-bench/SWE-bench)
- [EvalPlus](https://github.com/evalplus/evalplus)
- [BigCode evaluation harness](https://github.com/bigcode-project/bigcode-evaluation-harness)

This layer isolates credentials, network access, filesystem scope, and execution privileges. A successful patch or terminal task is evidence for that task cohort, not proof of general reliability.

### Runtime and resource evaluation

Measure time to first token, output tokens per second, request latency, tail latency, throughput, peak memory, context behavior, timeout/crash/refusal rates, and cost or energy when the method is declared.

Runtime measurements belong to a model-plus-runtime-plus-hardware configuration. They are not intrinsic model properties.

## Provider and runtime adapters

| Adapter | Required evidence |
| --- | --- |
| Ollama | exact model tag or digest, Ollama version, host facts |
| OpenAI-compatible endpoint | provider label, model ID, protocol, request configuration; never the secret |
| OpenRouter | model ID, routing information when exposed, pricing snapshot, request configuration |
| OpenAI, Anthropic, Gemini | exact model identifier, API version where applicable, pricing snapshot, request configuration |
| llama.cpp, vLLM, SGLang | exact revision, quantization, serving flags, endpoint protocol |
| Agent harness | harness revision, task-suite revision, tool/sandbox image, grader revision |

Adapters are replaceable. The manifest is the interoperability boundary; no provider is part of the Observatory identity or authority.

## Run manifest

Every run produces a benchmark-run-manifest.json before execution and preserves it with the result. It identifies model and revision, provider/runtime, benchmark and harness revisions, prompt and generation settings, host/resource conditions, safety/tool policy, result/failure policy, and data classification.

Use benchmark-manifest.schema.json and the dependency-free validator under harness/. Secrets, private prompts, private conversations, credentials, wallet material, and unrestricted endpoint URLs are prohibited. Use opaque labels such as launchpad-ollama or openrouter-public.

## Public/private boundary

Public artifacts may contain benchmark and harness revisions, public model identifiers, sanitized manifests, aggregate metrics, reproducible non-secret commands, and synthetic fixtures.

Private artifacts may contain private task suites, local conversations, proprietary prompts, sensitive raw outputs, provider credentials, and internal runtime receipts.

Public results can inform private research, but they do not establish private runtime currentness, Project Brain state, authority, or deployment readiness.

## Continuous operation without uncontrolled spending

Continuous means append-only and event-driven:

- run manually through an approved workflow;
- rerun when a model, benchmark, harness, runtime, or scoring revision changes;
- import a public result only when provenance is preserved;
- compare new results to the correct historical cohort;
- retain failures and invalidated comparisons.

No Windows Task Scheduler, automatic paid schedule, hidden API usage, or production credential is required. GitHub Actions remain manual or explicitly dispatch-triggered until cost and resource policies are separately qualified.

## Initial local cohort

The Launchpad currently exposes these Ollama model tags:

- nemotron-3-nano:30b-hermes-64k
- nemotron-3-nano:4b-hermes-64k
- oracle-text:3b-hermes-64k
- deepseek-r1:1.5b-hermes-64k
- llama3.2:1b-hermes-64k

These are an initial test cohort, not a permanent leaderboard. Every run records the exact tag and resolved model identity.

## Initial implementation order

1. Validate manifests without network access or third-party packages.
2. Add an Ollama adapter and a small smoke suite.
3. Add an OpenAI-compatible adapter covering local servers, OpenRouter, and compatible hosted endpoints without storing credentials.
4. Add Inspect AI and Terminal-Bench adapters behind explicit sandbox/resource gates.
5. Add public result import with source URL, source revision, observation date, and license/provenance classification.
6. Render static per-track scorecards from immutable result files.
7. Add regression detection for benchmark drift, provider drift, and runtime drift.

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

## First-tranche acceptance

- The schema validates a complete run manifest.
- The validator rejects missing identity/revision fields and secret-like fields.
- The example contains no credentials or private data.
- No runtime dependency, network client, automatic schedule, or provider key is introduced.
- Adapter additions require isolated tests and an explicit cost/resource policy.
