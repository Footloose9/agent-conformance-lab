# Open Source Conformance Standard

Status: working public standard; adoption is evidence-based and never implied by inclusion in a registry.

## Purpose

This standard defines the minimum integrity and interoperability boundary for public research repositories in this estate. It is designed to keep open-source work inspectable, reproducible, contributor-friendly, and independent of any single model vendor, runtime, protocol, cloud, language, or hosting platform.

The standard applies to public source repositories, research datasets, documentation sites, benchmark artifacts, and evidence importers. It does not authorize access to private repositories or alter a project's canonical local source.

## Core principles

### 1. Identity and lineage are explicit

Every repository must state, where applicable:

- whether it is an original project, fork, mirror, archive, generated site, or research companion;
- its upstream repository and exact source revision when derived from another project;
- what has been changed locally;
- which claims apply to the local work and which remain upstream claims.

A fork must not be presented as an independent upstream implementation. An archive must not be presented as current software.

### 2. Claims are separated from evidence

Public documents must distinguish:

- **Observed:** directly present in a pinned source, artifact, command result, or public record;
- **Reproduced:** independently rerun under declared conditions;
- **Derived:** a calculation or transformation whose inputs and method are public;
- **Proposed:** a design or future work item;
- **Unknown:** not established by the available evidence;
- **Contradicted:** inconsistent with an identified source or reproduction.

No benchmark, security, legal, scientific, interoperability, or deployment claim may be promoted beyond its evidence class.

### 3. Provenance is first-class

Material claims and imported results should record:

- source URL or repository;
- exact revision, release, or document identifier;
- observation and event dates when different;
- execution environment and relevant dependencies;
- transformation or evaluation method;
- license and attribution requirements;
- limitations and known missing evidence.

Unpinned “latest” results are discovery leads, not durable evidence.

### 4. The shared core is agnostic

A public core must not require or privilege a particular:

- model family or vendor;
- inference runtime or hosting provider;
- API style or wire protocol;
- programming language;
- operating system or hardware vendor;
- input/output modality;
- agent framework or transport.

Specific technologies remain welcome as declared adapters, fixtures, or research lanes. They must not silently redefine neutral core semantics.

### 5. Adapters are replaceable boundaries

Concrete integrations must declare their identity, revision, capabilities, transport or execution family, resource requirements, and safety constraints. An adapter may fail, refuse, time out, or become unavailable without invalidating the neutral schema or the evidence already collected.

Adapters must not smuggle credentials, private data, vendor assumptions, or uncontrolled side effects into the core.

### 6. Reproducibility is bounded and honest

A reproduction record should state:

- the command or procedure;
- source and dependency revisions;
- platform and resource limits;
- expected and observed outputs;
- test status;
- whether network, credentials, paid services, or live state were required.

A failed or incomplete reproduction is preserved as evidence. It is not silently converted into success.

### 7. Security and privacy are explicit

Public repositories must not publish credentials, private prompts, wallet material, unnecessary personal data, or unrestricted endpoints. Read-only, synthetic, sandboxed, and live modes must be distinguishable. A safety boundary is part of the public contract, not an undocumented maintainer intention.

### 8. Contributors receive a legible path

Each maintained public repository should state:

- how to report bugs, security issues, and evidence corrections;
- how proposed contributions are reviewed;
- what conduct and license rules apply;
- whether automation is manual, scheduled, or absent;
- how maintainers distinguish an accepted contribution from an unverified suggestion.

Open issues and pull requests should be answered with evidence, a clear disposition, or an explicit statement that review is pending.

### 9. Integrity review uses an evidence ledger

A public-integrity review should maintain a ledger with at least:

```text
claim_id
claim
classification
source
source_revision_or_date
observed_fact
method
counter_evidence
confidence
limitations
review_status
```

Relations must be typed and time-bounded. Association, co-occurrence, shared tooling, or common provenance does not establish control, misconduct, authorship, endorsement, or causation.

### 10. No universal score for incomparable work

Repositories may publish declared cohort scores, test outcomes, or maturity levels. They must not collapse incomparable domains into a single integrity, intelligence, safety, or quality score without a public model, weights, uncertainty treatment, and falsification criteria.

## Adoption levels

- **Level 0 — Declared:** identity, scope, license, limitations, and private/public boundary are stated.
- **Level 1 — Reproducible:** relevant commands, revisions, tests, and environments are documented.
- **Level 2 — Interoperable:** neutral schemas or contracts separate core semantics from replaceable adapters.
- **Level 3 — Auditable:** material claims have evidence ledgers, counter-evidence, review status, and durable revision identifiers.

Levels are descriptive, not certifications. A repository may be Level 3 for one lane and Level 0 for another.

## Public review checklist

Before calling a public artifact conformant, reviewers should verify:

1. The repository's identity and lineage are clear.
2. Public and private materials are separated.
3. The principal claims have source and revision evidence.
4. Tests or reproductions are runnable or their failure is preserved.
5. Protocol/provider-specific behavior is isolated behind an explicit boundary.
6. Credentials and sensitive data are excluded.
7. Limitations and counter-evidence are visible.
8. The contribution and security paths are usable.
9. The review records what remains unknown.
10. The exact reviewed commit is named.

## Relationship to this repository

Agent Conformance Lab provides neutral benchmark and adapter contracts. It does not certify a model, vendor, agent framework, repository, or public official. Concrete integrations and public result imports remain independently reviewable evidence sources.

This document is a public working standard. Adoption requires a repository-specific declaration and evidence; merely linking to this file is not proof of conformance.
