# Neutral Adapter Contract

The benchmark core is provider-agnostic. An adapter is a replaceable boundary between the core and any model, simulator, service, runtime, device, batch system, or imported-result source.

## Adapter descriptor

Every adapter publishes a descriptor with:

- adapter_id: stable adapter name chosen by its maintainer;
- adapter_revision: immutable adapter code or configuration revision;
- transport_family: open descriptive label such as process, file, http, sdk, queue, device, batch, or imported-result;
- capabilities: modalities and operations supported;
- request_contract: input shape and limits;
- response_contract: output shape and error semantics;
- execution_policy: network, filesystem, credential, time, memory, and concurrency requirements;
- provenance: source revision, license, and maintenance status;
- replacement: offline fallback, compatible adapter, and exit test.

The core MUST treat transport_family and all capability labels as extension data. It must not maintain a closed provider list.

## Lifecycle

The minimum lifecycle is:

1. discover: return a descriptor without contacting a protected endpoint;
2. prepare: validate the request and resolve the declared model and benchmark revisions;
3. execute: perform one bounded run under the declared execution policy;
4. collect: return a neutral result, metrics, failures, and receipts;
5. close: release adapter-owned resources and report cleanup failures.

Adapters may implement additional phases, but they must not silently skip identity, policy, or provenance checks.

## Neutral request

A request contains:

- run manifest;
- benchmark task or task batch;
- declared input modality;
- generation and interaction settings;
- tool policy;
- timeout and resource limits;
- cancellation signal;
- output-retention policy.

Credentials, private prompts, private conversation history, and unrestricted filesystem paths are not fields in the neutral request. Adapters obtain separately authorized secrets through their own protected mechanism and report only an opaque endpoint label.

## Neutral result

A result contains:

- run_id;
- adapter_id and adapter_revision;
- subject identity as an open mapping (for example model, runtime, device, or human-review identity);
- benchmark and scoring revisions;
- status: completed, failed, refused, timed_out, cancelled, or invalidated;
- metrics as named numeric values;
- structured failures;
- resource measurements when available;
- sanitized output references or hashes;
- provenance receipts.

A result must never claim more than the declared task, subject, adapter, environment, and evidence support. Transient observations may be used only by an explicitly authorized in-memory scorer and must not be confused with durable evidence. An empty subject is permitted for synthetic contract fixtures but is not comparable as a model result.

## Capability and modality neutrality

Examples of capability labels include text-generation, structured-output, image-input, audio-input, video-input, code-execution, tool-use, retrieval, streaming, ranking, embedding, classification, simulation, and human-review. These are labels, not a closed ontology. Unknown or future labels remain valid extension values.

## Safety boundary

An adapter must fail closed when:

- a required subject identity or revision is missing;
- the benchmark revision is unresolved;
- required permissions exceed the declared execution policy;
- the endpoint is not the declared endpoint;
- a cancellation or timeout cannot be enforced;
- output provenance is unavailable;
- a credential or private-data boundary is violated.

The benchmark core may record UNKNOWN or INVALIDATED. It must not convert an adapter failure into a zero score or a successful result.

## Comparison boundary

Two results may be compared only if the comparison records compatibility for:

- subject identity and revision;
- input and output modalities;
- benchmark and task revisions;
- prompt and generation settings;
- adapter behavior;
- execution environment;
- scoring and aggregation rules.

An adapter may normalize transport differences. It may not erase material behavioral differences.

## Extension namespace

Provider- or runtime-specific values belong under interface.extension or adapter-owned records. Extensions must be namespaced, documented, and ignored by older cores rather than reinterpreted.

This preserves forward compatibility with systems that do not yet exist.
