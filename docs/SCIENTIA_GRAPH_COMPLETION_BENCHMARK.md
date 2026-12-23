# Scientia graph completion benchmark

This benchmark converts Scientia Universalis' bounded partial-observation graph
completion capability into a reusable model-evaluation fixture. It is an
independent benchmark manifest, not a runtime dependency on Scientia and not a
claim that hidden edges exist.

## Contract

A system receives a finite simple undirected graph with required edges,
forbidden edges, and explicit node/candidate limits. It must either:

- enumerate every completion and classify the observation as unique or
  ambiguous; or
- refuse a contradictory observation or a request whose completion space
  exceeds the declared bound.

The expected outputs are exact finite structures. Ambiguity is retained rather
than collapsed into a guessed topology.

## Cross-repository source

Reference semantics are aligned with the public Scientia Universalis partial
graph capability at commit 945133a1a1fa92c81f4a0bdc03e1365ad1dfc60c
(feat/bounded-partial-graph-completion-r001). That source is independently
useful and is not imported into this repository.

## Evidence boundary

The benchmark measures a declared model/adapter/harness cohort on five synthetic
tasks. It does not measure general mathematical intelligence, prove graph
identity,
authenticate a model, or establish a deployment or authority claim. Results
must retain the model revision, adapter, benchmark revision, scorer revision,
runtime, hardware, and failure status.

## Test

Load and validate the manifest with the dependency-free benchmark contract:

    python -m unittest discover -s tests -p test_scientia_graph_benchmark.py -v
