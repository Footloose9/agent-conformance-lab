# Repository archaeology and restoration workflow

This document defines where the Clawmas Repository Archaeologist + Restoration
Architect (RaRa) fits into repository maintenance. RaRa is a read-only control
plane. It produces evidence and restoration proposals; it is not authorized to
merge, delete, push, reset, rebase, or rewrite any audited repository.

## Pinned control-plane source

- Repository: [Footloose9/clawmas-repository-archaeologist](https://github.com/Footloose9/clawmas-repository-archaeologist)
- Reviewed head: 69048f27526c10b06d45154e9362d368babab617
- Package version observed: 1.0.0
- License observed: MIT
- Skill: skills/repository-archaeologist/SKILL.md

The control-plane repository itself is protected from routine restoration
experiments. If RaRa must audit its own repository, use a separate disposable
clone and a sibling dossier; never run a restoration operation against the
control-plane checkout or treat its proposed patches as self-authorizing.

## The handoff

| Stage | Responsible surface | Required output | Mutation boundary |
|---|---|---|---|
| 1. Intake | Maintainer + GitHub connector | Exact repository, baseline, scope, rights status | No source mutation |
| 2. Archaeology | RaRa ra analyze or ra dossier | Branch census, evidence bundle, source fingerprint, exhibit | Read-only source; disposable analysis only |
| 3. Restoration architecture | RaRa Restoration Architect | RESTORATION.md, machine manifest, dispositions, candidate patches | Trial merges only in disposable clone |
| 4. Independent verification | RaRa ra verify and ra gate | Re-derived evidence and digest checks | Read-only source |
| 5. Rights/adversarial review | Maintainer + repository-specific review | License/NOTICE result, provenance, conflict and ownership decision | No automatic application |
| 6. Human-selected integration | GitHub connector | New branch, reviewed patch application, PR, checks | Only the selected branch/PR changes |
| 7. Post-merge reconciliation | RaRa on the new baseline | Fresh dossier showing what remains and what changed | Read-only re-audit |

The GitHub connector manages repository metadata, issues, branches and pull
requests. It does not replace local Git archaeology: full RaRa analysis needs a
local or disposable clone with Git refs available.

## When to invoke RaRa

Run a full ra dossier before:

- assimilating an existing repository into the public estate;
- deciding whether a local branch, fork, or clone contains recoverable work;
- applying a restoration patch from another worker or historical stream;
- merging a large or ambiguous upstream-derived branch;
- closing or archiving branches based on “duplicate” or “already merged”
  assumptions.

Use ra analyze when only a branch census is needed and no restoration plan
should be generated. Use ra verify and ra gate before any maintainer treats a
dossier as current. After a human-selected merge, rerun RaRa against the new
baseline; do not infer that the old dossier remains current.

## What the maintainer consumes

The authoritative handoff is the dossier, not a chat summary:

- manifest.json for repository identity, baseline, disposition, invariants,
  verification, and exact digests;
- restoration/RESTORATION.md for branch-by-branch dispositions;
- restoration/manifest.json for machine-readable entries;
- restoration/patches/ for proposed changes;
- verification.log and exhibit.html for independent inspection;
- a sibling *.OPERATOR_BRIEF.md for a concise owner-facing summary.

A patch is eligible for consideration only when the dossier verifies, the source
fingerprint is unchanged, and the rights/provenance review has no unresolved
hold. candidate_for_human_choice and requires_human_merge_resolution are not
merge recommendations. They require an explicit maintainer choice.

## Estate-specific routing

- **Agent Conformance Lab:** RaRa is the admission and re-audit gate for
  benchmark, adapter and source-catalog work. Structural fixtures may be
  qualified only after their source pins and restoration state are recorded.
- **Hyperfabric Evolution:** use RaRa before reconciling historical branches,
  public upstream research, or ledger/website work. Keep read-only historical
  research separate from any live observer or write path.
- **ACPX:** use RaRa to identify the canonical branch and recover unique
  upstream-aware work before protocol changes are proposed. Do not treat a
  fork/clone name as proof of equivalence.
- **Pro Se Legal Assistant and Scientia Universalis:** use RaRa before
  assimilating evidence, legal-verification, or scientific-fixture branches.
  Rights and source provenance remain component-level review items.
- **Clawmas Repository Archaeologist:** treat the engine and skill as the
  protected control plane. Use it to inspect the other repositories; do not
  make it a routine target of its own restoration workflow.

## Fail-closed conditions

Stop and report rather than continuing when:

- the target path or baseline is ambiguous;
- the dossier command fails or writes partial evidence;
- source_mutated is not false;
- re-derivation or gate verification fails;
- a patch, branch, license, or source identity is unresolved;
- the proposed action would require a merge, deletion, push, credential, or
  live external side effect outside the approved PR path.

This workflow creates a durable, inspectable separation between evidence,
recommendation, and authority. The owner remains the final authority for every
restoration or merge decision.
