# Neutral Suite Contract RFC

Status: proposed consolidation and gap review of existing public contracts; not a certification or provider endorsement.

## Purpose

Define the neutral contract used by Agent Conformance Lab to compare models, agents, tools, transports, and execution environments without making any concrete vendor, protocol, runtime, or hosting arrangement part of the core.

The lab is an evidence system. It records bounded observations and reproducible results; it does not certify a model, provider, agent, repository, legal claim, or private system.

## Existing implementation crosswalk

Do not create a parallel schema family. The following are already present on main at the reviewed commit 7f73282166699712f9043e340018f773db723e9a.

| Responsibility | Existing source | Remaining qualification |
| --- | --- | --- |
| Scenario and benchmark definition | [benchmark manifest](benchmark-manifest.schema.json), [benchmark contract](../harness/benchmark_contract.py) | Versioned task, fixture and evaluator binding across imported and executed runs |
| Adapter | [adapter manifest](../schemas/adapter-manifest-v1.schema.json), [adapter lifecycle](ADAPTER_CONTRACT.md) | Concrete integrations need independent, scoped qualification |
| Run and result | [run-result schema](../schemas/run-result-v1.schema.json), [runner](../harness/runner.py), [benchmark executor](../harness/benchmark_executor.py) | Reconcile wire and runtime representations without silently rewriting historical evidence |
| Provenance and storage | [provenance](../harness/provenance.py), [result store](../harness/result_store.py) | Bind source, rights, configuration and comparison contexts to stored results |
| Source registry | [registry](../benchmarks/source-registry-v1.json) | Separate discovery from qualified imports |
| Comparison | [comparison contract](COMPARISON_CONTRACT.md) | `declared_context_aligned` is distinct from `comparable`; the latter fails closed until result-to-context evidence binding is qualified |

The existing [federated architecture](FEDERATED_SUITE_ARCHITECTURE.md) and [observatory design](MODEL_BENCHMARK_OBSERVATORY.md) remain the organizing documents. This change extends CI coverage of existing Python tests (including synthetic loopback and subprocess fixtures) and strengthens malformed comparison-context refusal. It does not introduce external provider calls or a new benchmark schema. The comparison decision now distinguishes declared equality from evidence-backed qualification; it does not grant qualification based on supplied metadata alone.

## Architectural boundary

The public core contains only:

- scenario definitions;
- adapter interfaces;
- run and result schemas;
- provenance and licensing records;
- deterministic replay controls;
- synthetic fixtures and negative controls;
- comparison and publication rules.

Concrete integrations are replaceable extensions. They may include model APIs, local runtimes, agent protocols, tool transports, operating systems, accelerators, or hosted services, but none is required by the neutral core.

## Contract objects

### Scenario

A versioned task definition containing:

- scenario identifier and revision;
- task objective;
- input fixture references;
- allowed capabilities;
- prohibited effects;
- expected observations or oracle rules;
- timeout and resource bounds;
- evidence classification.

### Adapter

A declared interface that connects one concrete system to the neutral runner.

An adapter must state:

- adapter identity and revision;
- supported capabilities;
- transport and protocol details;
- authentication requirements, if any;
- side effects;
- environment requirements;
- failure and cancellation behavior;
- license and attribution requirements.

### Run

An immutable execution manifest containing:

- scenario revision;
- adapter revision;
- model or agent identity as supplied by the adapter;
- runtime and environment metadata;
- configuration fingerprint;
- input fixture hashes;
- start and completion observations;
- whether network, credentials, filesystem, device, or external-state access was enabled.

### Result

A bounded outcome containing:

- pass, fail, refused, incomplete, uncertain, or not-comparable status;
- structured observations;
- output hashes or sanitized output;
- timing and resource measurements where available;
- failure classification;
- provenance links;
- reproducibility status;
- limitations.

A result must never be converted into a ranking when the compared runs are not comparable.

## Evidence classes

Every claim and result uses one of:

- observed: directly recorded from a stated source or execution;
- reproduced: independently rerun under stated conditions;
- derived: calculated from recorded evidence;
- proposed: design or expected behavior not yet demonstrated;
- unknown: insufficient evidence.

A passing workflow is evidence about that workflow and revision only. It is not authority to deploy, merge, publish, sign, trade, or alter external state.

## Agnostic comparison rules

The suite must:

1. compare exact revisions, not mutable names;
2. preserve provider and runtime identity without making them normative;
3. separate capability, reliability, latency, cost, resource use, and safety dimensions;
4. distinguish refusal from failure and failure from uncertain outcome;
5. record missing or incomparable data explicitly;
6. reject unqualified leaderboard claims;
7. publish methodology and negative controls with every result set;
8. keep benchmark-data rights separate from source-code licensing.

## Initial benchmark families

The first neutral families should be:

- deterministic reasoning and transformation;
- structured tool invocation;
- agent lifecycle and cancellation;
- error propagation and recovery;
- repository archaeology;
- evidence provenance and citation;
- resource and latency measurement;
- refusal and boundary behavior.

The first implementation should use synthetic fixtures and offline adapters before adding live or credentialed integrations.

## Public/private boundary

The public suite must not contain:

- credentials or private keys;
- private prompts or conversations;
- unrestricted endpoints;
- private raw traces;
- proprietary orchestration logic;
- unreleased private architecture;
- automatic mutation of external systems.

## Acceptance criteria

The existing implementation is ready for broader qualification when:

1. machine-readable schemas exist for scenario, adapter, run, result, and provenance objects;
2. one provider-independent synthetic benchmark passes deterministically;
3. at least one concrete integration operates only through an adapter;
4. CI validates schema integrity and provenance completeness;
5. negative controls cover altered inputs, missing provenance, refusal, timeout, and uncertain outcomes;
6. the publication layer refuses incomparable results;
7. licensing and attribution requirements are represented in the result manifest.

## Non-goals

This RFC does not define:

- a universal model leaderboard;
- a preferred provider or protocol;
- a production agent runtime;
- a certification authority;
- a deployment system;
- a permission to use private software or private data.
