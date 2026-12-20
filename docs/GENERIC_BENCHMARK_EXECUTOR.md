# Generic Benchmark Executor

The generic executor runs a validated benchmark manifest through any adapter
factory that implements the neutral lifecycle. It is the integration point
between benchmark definitions and concrete local, remote, device, batch, or
imported-result adapters.

## Execution model

For each task, the executor:

1. creates a fresh adapter instance;
2. constructs a neutral request containing benchmark and task revisions;
3. runs discover, prepare, execute, collect, and close through the neutral runner;
4. evaluates only the task-level transient observation;
5. returns the task result and evaluation.

Adapter state is not reused across tasks by the executor. Lifecycle outcomes such
as refusal, timeout, cancellation, failure, and invalidation remain explicit and
non-scoreable unless a benchmark specifically declares a status observation.

## Scoring boundary

The default evaluator uses the manifest's named scorer and exact structured
output metric. It never converts an unavailable observation or lifecycle
failure into a zero score. It never calculates an aggregate, rank, winner, or
universal quality value.

The transient observation is available only in memory to the evaluation step.
The append-only result store omits it and retains only durable sanitized result
metadata, hashes, references, and provenance.

## Adapter neutrality

The executor does not inspect provider names, model APIs, protocol families, or
hosting services. The adapter factory is the only concrete execution
dependency. A new adapter can be admitted by publishing its qualification
manifest and supplying the same neutral lifecycle.

The generic executor tests use both the offline synthetic adapter and the
local-process adapter with a short local fixture. They do not contact a
provider, load a model, or use credentials.
