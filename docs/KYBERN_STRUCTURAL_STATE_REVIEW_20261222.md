# Kybern structural-state integration review

**Review date:** 2026-12-22  
**Review class:** public-source discovery and repository routing  
**Decision:** cataloged discovery; qualified for a bounded adapter review; no runtime dependency, code import, data import, or public result import is admitted by this review.

## Scope

The reviewed upstreams are:

- [supernovae/kybern-workshop](https://github.com/supernovae/kybern-workshop), inspected at 014e0e268c9089c685820fae24172368b621ebd3.
- [supernovae/model-lab](https://github.com/supernovae/model-lab), inspected at c4940b7e32514d07e6d739324f4f5dd051c6bfbb.

Both repositories are public, non-archived, Python projects with an MIT root license at the inspected default-branch heads. The observed license file does not by itself clear third-party dependencies, datasets, corpus text, model weights, generated artifacts, or redistribution terms.

The review is based on the public repository metadata, README files, agent instructions, DarkMatter architecture and campaign records, the Model Lab IR implementation, and the documented experiment/result surfaces. No upstream code was installed or executed, no provider was contacted, and no credential or live data source was used.

## Claim decomposition

| Claim or design idea | Public evidence at the pinned heads | Classification |
| --- | --- | --- |
| Small models can be evaluated as structural transducers over declared state rather than as self-contained world-knowledge stores. | DarkMatter supplies a schema and prompt to a transducer, compiles a typed IR, executes it in a deterministic runtime, and renders an executed trace after clearing the ingress context. | **Observed architecture** |
| Missing variables should produce an explicit refusal/clarification path. | HALT_CLARIFY, HALT_RESIDUAL, and OUT_OF_SCOPE are explicit IR operations with static provenance checks. | **Observed mechanism** |
| Counterfactual state should prevent memorized values from masquerading as reasoning. | SqliteMicroWorld is seeded and re-seeded for counterfactual execution; the campaign records held-out schemas and values. | **Observed experiment design** |
| Joins, graph hops and richer relational composition are already implemented. | The current inspected IR/world surface is a small deterministic SQLite micro-world with LOOKUP, CALC, explicit halt operations, and EMIT. The DarkMatter roadmap names multi-table JOIN, FILTER, and AGG as a future rung; no Prometheus or graph-database implementation was found in the inspected surfaces. | **Not established; roadmap only** |
| Prometheus or a 10B-edge graph database can be mounted as external memory through this project today. | No such adapter, protocol, capacity evidence, or live-provider qualification was found in the inspected repositories. | **Unverified claim** |
| The reported model scores establish general transfer. | The campaign documentation reports single-seed pilots and states that the final split remains unopened for the next qualification rung. | **Scoped pilot evidence only** |
| CPU, CUDA, ROCm, Intel XPU and Apple MLX support. | Model Lab README and runtime documentation declare those backend paths and the workshop records Intel Arc Pro B70 runs. | **Documented capability; independent parity not yet verified here** |

The useful contribution is therefore narrower and stronger than the promotional claim: a reproducible pattern for teaching a small model to emit typed operations over declared state, checking those operations independently, executing them deterministically, and recording explicit halts and content-hashed traces.

## What should be assimilated

These are design patterns worth carrying into the Footloose9 estate:

1. **State-as-input.** Treat the schema/state revision as an explicit input with a digest, rather than silently placing facts in model weights.
2. **Typed operation boundary.** Keep model output separate from execution. Parse a closed operation algebra and reject syntax, provenance, type, and scope failures before execution.
3. **Deterministic trace.** Return a trace containing the state revision, operation sequence, outputs or halt, and a content digest.
4. **Counterfactual fixtures.** Re-seed values and hold out entire schemas or relation families so a pass cannot be explained by memorized constants.
5. **Explicit negative outcomes.** Preserve missing-variable, residual-constraint, out-of-scope, timeout, and infrastructure-error results as first-class evidence.
6. **Independent gate.** Keep static validation and any learned structural gate distinct from the generator; a gate may veto but must not silently rewrite an operation.
7. **Matched experiments.** Use paired seeds, matched budgets, exact source pins, and one-shot final qualification.

These patterns should be expressed through the Lab's existing neutral manifest, run-result, normalized-trace, and synthetic-fixture contracts. They are not a request to copy the upstream IR or to add a new universal protocol.

## Repository routing

| Repository | Appropriate use | Boundary |
| --- | --- | --- |
| [Footloose9/agent-conformance-lab](https://github.com/Footloose9/agent-conformance-lab) | **Primary home.** Add a structural-state capability track and, later, a source-qualified result/import adapter. Test joins, multi-hop calculations, missing variables, residual constraints, provenance, and counterfactual state on dependency-free synthetic fixtures. | Do not install Kybern as a core dependency. Do not import its datasets, weights, or scores. Keep external-state fields in an adapter/extension namespace until a neutral contract is separately reviewed. |
| [Footloose9/hyperfabric-evolution](https://github.com/Footloose9/hyperfabric-evolution) | Later domain fixture for graph-like ledger/AMM relations, temporal deltas, and missing-evidence handling over synthetic or already-authorized read-only snapshots. | No live ledger, signing, trading, credentials, or claim that a structural fixture proves XRPL correctness. |
| [Footloose9/scientia-universalis](https://github.com/Footloose9/scientia-universalis) | Later scientific fixture for typed relations, units, uncertainty, time-series rates, and held-out schema transfer. | Scientific validity, units, and source rights remain separate qualification gates. |
| [Footloose9/acpx](https://github.com/Footloose9/acpx) | Transport an already-qualified neutral request/result only if an adapter is needed. | ACPX remains a protocol client; do not put Kybern-specific model or database semantics into ACPX. |
| [Footloose9/pro-se-legal-assistant](https://github.com/Footloose9/pro-se-legal-assistant) | Later legal evidence-graph fixture for citation joins and temporal applicability. | No legal conclusion, live case-data import, or legal-performance claim follows from this upstream. |
| Clawmas repositories | **Excluded.** | No inspection, issue work, dependency work, or edits in the repository-archaeologist projects. |
| Private Footloose9 repositories | **Deferred.** | No private-repository changes are required for this public discovery review. |

## Proposed neutral capability profile

This is a design candidate, not an adopted schema:

- **Request:** state_schema_digest, state_revision, declared operation set, query/input digest, evaluator revision, and execution policy.
- **Result:** status (OK, HALT_CLARIFY, HALT_RESIDUAL, OUT_OF_SCOPE, ERROR), ordered operation trace, output values or halt details, state revision, trace digest, resource measurements, and evidence classification.
- **Adapter extension:** backend-specific handles, table/graph/metric query syntax, and provider metadata remain outside the neutral core.
- **Safety rule:** reads and deterministic calculations are the first qualification surface. Writes, live Prometheus queries, live graph stores, and external side effects require separate policies and tests.

The existing Lab contracts remain authoritative until this profile is reviewed and versioned. No schema change is made by this document.

## Adversarial review

### Hidden-state leakage

A structural model can still memorize schema names, key formats, constants, or template wording. Counterfactual reseeding, disjoint key prefixes, unseen schemas, and an untouched final split are required for any transfer claim.

### Runtime substitution

A model that emits a valid-looking operation is not evidence that the target database, graph, or metric backend executed the intended semantics. The executor must be independently tested, and the recorded trace must bind the exact state revision and evaluator.

### Graph and time-series overreach

SQLite row lookup and arithmetic do not establish graph traversal, temporal-window semantics, PromQL semantics, cardinality behavior, or 10B-edge performance. Those need their own synthetic fixtures and resource cohorts.

### Result comparability

A Kybern pilot score cannot be blended with lm-evaluation-harness, LightEval, or agent-task scores. The model, state fixture, operation algebra, evaluator, backend, hardware, seed, and resource envelope would define a separate cohort.

### Rights and supply chain

MIT at the repository root is favorable for source review but not sufficient for embedded corpus text, model weights, task data, transitive packages, or generated artifacts. No source, data, dependency, or result is admitted until its own terms and exact revision are recorded.

### Backend claims

The README's backend matrix is a declared capability surface. It is not a completed parity matrix for the Footloose9 estate. Any local qualification must record backend, device, driver/runtime, precision, model revision, and failure outcomes.

## Bounded next steps

1. Keep the two exact upstream pins in the benchmark source registry as **cataloged discovery / qualified for adapter review**.
2. Add a dependency-free synthetic structural-state fixture in agent-conformance-lab using the existing neutral contracts. Start with LOOKUP, CALC, HALT_CLARIFY, HALT_RESIDUAL, and OUT_OF_SCOPE; do not add a live database or provider.
3. Define one source-qualified result/import adapter only after the fixture and manifest fields are reviewed. It must preserve the upstream commit, recipe/campaign identity, evaluator revision, state fixture digest, backend, seed, and negative outcomes.
4. Use the same fixture shape as a later Hyperfabric and Scientia domain adapter, without moving domain semantics into the Lab core.
5. Revisit Prometheus, graph traversal, joins, and writes only when an upstream implementation and an isolated, rights-qualified test surface exist.

## Final disposition

Kybern is valuable as a **structural-state experiment and evaluation pattern**. It is not yet a qualified external-memory substrate for the Footloose9 portfolio, and its public evidence does not justify importing a model-lab dependency, copying its IR, claiming graph/Prometheus support, or merging its pilot scores into the Observatory. The correct assimilation path is a neutral, synthetic, adapter-first capability track with exact pins and preserved uncertainty.
