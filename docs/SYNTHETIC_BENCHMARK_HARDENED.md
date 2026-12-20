# Synthetic Benchmark Contract Suite

This benchmark is a deterministic contract fixture. It qualifies task identity, named evaluation metrics, lifecycle preservation, provenance recording, and result-store integration. It does not measure a model or provider.

## Manifest

The manifest identifies:

- benchmark and revision;
- modality;
- scorer and scorer revision;
- unique task and task revisions;
- structured inputs;
- exactly one expected output or expected lifecycle status per task;
- positive resource limits.

Credential-like fields are rejected recursively. Provider, model, runtime, API, hosting, and hardware fields are not required or assumed.

## Task outcomes

The suite includes:

- exact structured output that matches;
- structured output that differs;
- tool-choice output;
- refusal boundary;
- timeout boundary;
- malformed output.

Output tasks use the named metric exact_structure_match. Refusal and timeout tasks are status observations and remain non-scoreable.

## Pipeline

manifest
  -> synthetic adapter
  -> neutral runner
  -> task evaluator
  -> provenance declaration
  -> append-only result store

The evaluator emits task-level metrics only. It does not calculate an aggregate, rank, or universal score.

## Qualification boundary

A passing suite establishes only that this repository's current contracts handle the declared synthetic cases. It does not establish model capability, provider correctness, production safety, network behavior, or real-world reproducibility.

Concrete adapters may reuse the task and evaluation contracts, but must declare their own identity, revision, execution policy, provenance, and failure states.
