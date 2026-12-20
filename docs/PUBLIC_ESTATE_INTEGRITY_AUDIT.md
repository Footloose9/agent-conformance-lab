# Public-estate integrity audit

Status: **observed audit; draft for maintainer review**  
Observation date: **2026-12-20**  
Scope: **public repository inventory and access-boundary documentation only**

This document records the first estate-wide maintenance census. It is not a certification, security guarantee, provenance proof, or universal score.

## Repository inventory

The authenticated GitHub inventory contains 13 repositories owned by Footloose9:

- 8 public repositories;
- 5 private repositories.

The public set observed at this audit is:

- GuyFawkesGunpowderPlot
- footloose9.github.io
- agent-conformance-lab
- acpx
- hyperfabric-evolution
- pro-se-legal-assistant
- scientia-universalis
- clawmas-repository-archaeologist

The private set is out of scope for this public document. No private source, configuration, credential, path, or operational design is reproduced here.

## Public Integrity App coverage

The installed Public Integrity GitHub App now reports access to all 8 public repositories in this inventory:

- Footloose9/GuyFawkesGunpowderPlot
- Footloose9/footloose9.github.io
- Footloose9/agent-conformance-lab
- Footloose9/acpx
- Footloose9/hyperfabric-evolution
- Footloose9/pro-se-legal-assistant
- Footloose9/scientia-universalis
- Footloose9/clawmas-repository-archaeologist

The installation remains restricted to these public repositories; the 5 private repositories are not included. This is an App-installation coverage fact, not a claim that ordinary account access and App access are identical. App coverage and ordinary account access remain separate evidence fields.

The repository selection was expanded through the owner-controlled GitHub App settings and then verified with an installation token against each listed repository.

## Observed governance surface

Root-level policy and provenance files are unevenly distributed:

- acpx exposes LICENSE, CONTRIBUTING.md, and SECURITY.md, in addition to its upstream-derived documentation and conformance metadata.
- hyperfabric-evolution exposes LICENSE, CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md, and public conformance/publication metadata.
- pro-se-legal-assistant exposes CONTRIBUTING.md, SECURITY.md, and public conformance/publication metadata; license status requires the repository-specific profile review.
- scientia-universalis exposes LICENSE, CONTRIBUTING.md, and public conformance/publication metadata.
- clawmas-repository-archaeologist exposes LICENSE and public conformance/publication metadata.
- GuyFawkesGunpowderPlot and footloose9.github.io expose public conformance/publication metadata, but their remaining governance files require a scope-sensitive review.
- agent-conformance-lab exposes its conformance, publication, cost, validation, upstream-license, and research-lane material; its maintainer-governance surface requires a separate review.

These observations describe file presence only. They do not establish license compatibility, completeness, security, maintainer responsiveness, or correctness.

## Required next review

For each public repository, classify and preserve evidence for:

1. repository identity and fork/mirror/archive lineage;
2. license and third-party notice status;
3. contribution and security-reporting paths;
4. code-of-conduct applicability;
5. CI, dependency, and resource-use posture;
6. provenance and public/private boundary declarations;
7. stale links, unsupported claims, and duplicated historical work;
8. Public Integrity App coverage versus ordinary GitHub access.

The correct outcome may be "not applicable," "intentionally absent," "unknown," or "requires owner decision." Missing files must not be filled by copying a universal template into a site, archive, or upstream-derived fork.

## Current related work

- The shared agnostic conformance standard is merged in agent-conformance-lab.
- Hyperfabric's repository-local conformance declaration and machine-readable profile are merged and validated by read-only CI.
- Hyperfabric PR #146 remains a separate draft research/documentation change and is not included in this audit's acceptance.
- Agent Conformance Lab PR #1 remains historical review material and is not a deployment recommendation.

## Boundary

This audit is observational and documentation-oriented. It does not authorize publication of private architecture, dependency imports, production deployment, signing, wallet activity, automatic scheduling, or automatic merging of historical research.
