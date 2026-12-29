# Federation Capability Census R001

- Census ID: `federation-capability-census-r001-20261229`
- Generated: 2026-12-29
- Scope: six federated public repositories under `Footloose9`
- Evidence class: VERIFIED FACT for observed GitHub metadata; DESIGN PROPOSAL for the contract sections below

## Purpose

This is the first durable, non-destructive census for federation parity. It records repository defaults, branch counts, branch-role prefixes, common federation branch presence, and open pull requests. It does not delete, merge, rewrite, or close anything.

Parity means a shared contract for provenance, evidence, deterministic validation, replay, and publication boundaries. It does not mean identical domain code or identical branch counts.

## Live census

| Repository | Default | Branches | Main open PRs returned | Primary role |
| --- | --- | ---: | ---: | --- |
| [Agent Conformance Lab](https://github.com/Footloose9/agent-conformance-lab) | `main` | 1,100 | 3 | Central conformance/evidence coordination |
| [ACPX](https://github.com/Footloose9/acpx) | `main` | 55 | 0 | Agent-client interoperability |
| [Hyperfabric Evolution](https://github.com/Footloose9/hyperfabric-evolution) | `main` | 217 | 0 | Cross-chain identity and deterministic market/security research |
| [Pro Se Legal Assistant](https://github.com/Footloose9/pro-se-legal-assistant) | `main` | 50 | 0 | Legal source and evidence reasoning |
| [Scientia Universalis](https://github.com/Footloose9/scientia-universalis) | `main` | 70 | 0 | Structural research and falsification |
| [Clawmas Repository Archaeologist](https://github.com/Footloose9/clawmas-repository-archaeologist) | `main` | 36 | 0 | Archaeology, restoration, and preservation |

The unusually large branch count in Agent Conformance Lab is primarily generated evidence refs (984 observed `evidence/*` branches). Hyperfabric Evolution has substantial domain branch diversity across research, integration, QA, review, and feature families.

All six repositories currently expose the branch names `engineering/federation-capabilities-v1` and `docs/reconcile-governance-paths-r001`. This establishes a common workstream, not proof that the work is integrated into every `main`.

## Required common contract

Every repository should eventually publish a machine-readable manifest containing:

1. canonical default branch and current head receipt;
2. branch-role classification;
3. evidence and provenance schema version;
4. deterministic validation gate;
5. replay/idempotence behavior;
6. protected-main publication boundary;
7. explicit `unknown`, `blocked`, and `not_applicable` states;
8. references to cross-repository receipts.

## Domain tracks

- Hyperfabric: chain/network identity, issued-asset identity, cross-chain mapping provenance, market/depth evidence, and separation of control, data/strategy, and security/execution planes.
- Legal: jurisdiction, authority/source identity, citation and effective dates, version/hash lineage, and conflict qualification.
- Agent: provider/model/runtime identity, protocol and tool capability, normalized traces, typed outcomes, and side-effect boundaries.
- Scientia: challenge identity, observations, falsifiers, proof/evaluation state, provenance, and replayable evaluators.
- ACPX: protocol/profile identity, session lifecycle, compatibility, replay, and recovery evidence.
- RaRa: source identity, pinned revision, historical/current classification, restoration evidence, and rights/publication qualification.

For XRPL issued assets, identity must remain `(currency, issuer)`; a ticker or symbol alone is insufficient. Native XRP has no issuer. Cross-chain equivalence must therefore be an explicit, evidenced mapping rather than a name match.

## Findings and limitation

The first census did not capture branch head SHAs, ancestry to `main`, or last successful workflow receipts. Those are the next deterministic reconciliation inputs. No branch deletion, merge, close, or rewrite was performed.

The machine-readable record is [federation-capability-matrix-v1.json](../portfolio-ledger/federation-capability-matrix-v1.json).
