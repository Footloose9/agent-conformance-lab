# Neutral Benchmark Source Registry

The source registry records what a benchmark or result source declares about
itself. It is an evidence index, not a leaderboard, certification system,
license oracle, or endorsement list.

## Durable catalog

The committed catalog is:

```text
benchmarks/source-registry-v1.json
```

Its structure is defined by
`docs/benchmark-source-registry.schema.json`. The catalog is ordinary
version-controlled JSON: it can be reviewed, diffed, pinned to a repository
commit, and consumed offline. Loading it never retrieves a source reference.

The initial entry is the repository's own synthetic benchmark fixture. It is
included to qualify the catalog path, not to imply that the fixture measures
real-model capability. Additional sources must be added with their exact
identity, declared scope, limitations, and independent provenance review.

## Source identity

Each entry is keyed by the exact pair:

- `source_id`;
- `source_revision`.

A display title is descriptive and never substitutes for the pinned identity.
A new revision is a new registry entry. Reusing an identity for different
content is rejected by the registry and catalog validator.

## Accepted source metadata

Each source declares:

- `title`;
- open `source_kind` value, such as a benchmark suite, result collection,
  harness, dataset, or another declared category;
- one or more `source_refs`, which may be URLs, repository references,
  document identifiers, or other declared locators;
- `license` as a declaration requiring independent review;
- open `evidence_status` value;
- task, modality, environment, or other declared `scope`;
- known `limitations`;
- namespaced `extension` data for future fields.

The registry does not retrieve references, resolve licenses, verify claims,
execute tasks, or infer missing metadata.

## Agnosticism boundary

Source kinds and evidence statuses are intentionally open strings. The core
does not contain a fixed list of benchmark providers, model families, task
types, modalities, or scoring systems. A new benchmark source can be registered
without changing the registry implementation.

The registry also does not make sources comparable. Comparison still requires
matching benchmark, task, scorer, adapter, execution, and subject revisions
under the comparison contract.

## Privacy and integrity boundary

Credential-like fields are rejected recursively. Public entries must not
contain tokens, passwords, private keys, cookies, unrestricted credentials, or
private result material. Source references are declarations only; they are not
fetched by the registry.

The catalog loader is local-only and read-only. Public-result import, license
review, source retrieval, and scorecard generation remain separate workflows.
