# Community Assurance Comparison

Observed 2026-12-27. This is a comparative research note for the six-repository
portfolio. It records public GitHub projects that overlap with particular
components of our design and identifies practices worth assimilating.

This is not a claim that the portfolio is globally unique. GitHub search cannot
prove universal absence, and repository README claims are not independent
certifications. The defensible conclusion is narrower: no directly comparable
public repository was identified in this category-wide sweep that combines all
of the portfolio's current layers in one estate.

## Search scope

The sweep covered:

- agent conformance, governance, and behavioral controls;
- signed action receipts, evidence levels, provenance, and independent
  verification;
- replayable vectors, mutation testing, and cross-project evidence matrices;
- repository archaeology, history graphs, and maintenance automation;
- agent security, tool safety, adversarial evaluation, and supply-chain
  assurance;
- autonomous pull-request and multi-repository orchestration.

The comparison distinguishes direct analogues from adjacent projects. Similar
terminology is not treated as functional equivalence.

## Closest precedents

| Project | Overlap | Lesson for this portfolio |
| --- | --- | --- |
| [pipelab-org/agent-evidence-levels](https://github.com/pipelab-org/agent-evidence-levels) | Vendor-neutral evidence grades, independent checker, fixture corpus, perturbed artifacts, signed verification packages | Make evidence grades earned by an independent verifier, not declared by the producer. Ship the checker and rejection fixtures with the specification. |
| [probityai/agent-evidence-vectors](https://github.com/probityai/agent-evidence-vectors) | Fixed conformance corpus, external-verifier contract, known outcomes, altered-byte and uncertain-effect cases | Give every execution path a replayable vector set, including lost-reply/retry cases. Separate conformance from reason-code agreement. |
| [probityai/agent-evidence-matrix](https://github.com/probityai/agent-evidence-matrix) | Cross-project matrix with per-cell verdicts and replay commands | Add a portfolio evidence matrix with AGREES, CONTRADICTED, CANNOT_TELL, UNSUPPORTED, and NOT_RUN, rather than one portfolio score. |
| [Agent-Authority-Conformance/aps-conformance-suite](https://github.com/Agent-Authority-Conformance/aps-conformance-suite) | Byte-level identity, delegation, and signed decision vectors; explicit run identity | Record the runner, revision, execution mode, and whether a result is author-produced or independently produced. |
| [ScopeBlind/agent-governance-testvectors](https://github.com/ScopeBlind/agent-governance-testvectors) | Shared signed-receipt vectors and expected outcomes | Keep the vector corpus shared across producers and verifiers, while stating clearly what the corpus does not certify. |
| [sudan5/agentfabric-conformance](https://github.com/sudan5/agentfabric-conformance) | Package identity, permissions, approval, idempotency, and path-safety checks | Treat declared capability, side effects, human approval, and retry safety as portable package contracts. |
| [responsibleai/agent-hooks](https://github.com/responsibleai/agent-hooks) | Versioned interception contract with allow/transform/deny semantics | Separate the control-plane contract from telemetry, policy engines, and runtime enforcement. |
| [opena2a-standards/agent-governance-spec](https://github.com/opena2a-standards/agent-governance-spec) | Versioned governance file and measurable behavioral domains | Make the portfolio's operational promises machine-readable and versioned, with explicit limits on what a scan establishes. |

## Receipts and independent audit

| Project | Overlap | Lesson |
| --- | --- | --- |
| [pipelab-org/pipelock](https://github.com/pipelab-org/pipelock) | Agent firewall, MCP proxy, egress controls, mediator-signed action receipts, adversarial gauntlet | Bind evidence to boundary decisions outside the agent runtime and test the protection layer with a continuously running attack corpus. |
| [provaneo/provaneo-recorder](https://github.com/provaneo/provaneo-recorder) | Offline-verifiable signed receipt per tool call | Record actor, declared principal, authorization context, and tamper evidence without pretending that a declared identity was cryptographically verified. |
| [verticecriativo/receipt-gate-evidence](https://github.com/verticecriativo/receipt-gate-evidence) | Public signed evidence packs, offline verifier, hash chains, external recomputation, timestamp anchors | Publish recomputable evidence packs and disclose failure modes. Its documented signing-key exposure is a useful reminder that key rotation and incident records are part of assurance. |
| [giskard09/argentum-core](https://github.com/giskard09/argentum-core) | Signed post-execution trail records with public anchoring | Public anchoring can strengthen independent verification, but it does not by itself establish authorization, correctness, or human review. |
| [blakegaucher/ai-activity-receipt](https://github.com/blakegaucher/ai-activity-receipt) | Human-facing model-neutral activity receipts and explicit evidence boundaries | State exactly what is synthetic, deterministic, reproduced, or unproven; do not let a receipt become a claim larger than its evidence. |

## Archaeology, evaluation, and orchestration

| Project | Overlap | Lesson |
| --- | --- | --- |
| [Charlie-Yong/HistoryKG](https://github.com/Charlie-Yong/HistoryKG) | Joins GitHub discussions, PRs, commits, source, and release tags into a queryable history graph | Keep official GitHub records, Git records, static source facts, author claims, and model inferences in separate evidence classes. |
| [himanshigarg06/ai-archaeologist](https://github.com/himanshigarg06/ai-archaeologist) | Repository-history reconstruction and maintenance/abandonment signals | RaRa's archaeology layer has a useful community analogue, but our restoration qualification and provenance requirements are stricter than maintenance scoring alone. |
| [jfrog/agent-belt](https://github.com/jfrog/agent-belt) | Black-box scenarios against actual binaries, repeated trials, paraphrase families, and separate judging | Test the actual executable and measure variance; do not rely only on unit-level or prompt-level evaluations. |
| [OpenHands/OpenHands](https://github.com/OpenHands/OpenHands) | Agent orchestration across repositories and services | Useful orchestration precedent, but orchestration is not assurance. Keep execution, evidence, rights, and merge policy as distinct layers. |
| [elbruno/repo-autopilot](https://github.com/elbruno/repo-autopilot) | Intent-driven repository maintenance with dry-run, rollback, risk scoring, and audit trails | Adopt dry-run, explicit rollback, protected-branch awareness, and transparent audit records. Do not adopt its scheduler-oriented operating model where it conflicts with our event-driven policy. |

## Security and supply-chain analogues

[AgentDojo](https://github.com/ethz-spylab/agentdojo) and
[mandreoni/agentseceval](https://github.com/mandreoni/agentseceval) provide
useful adversarial-instruction, tool-abuse, and isolation-test precedents. They test
security behavior; they do not provide portfolio governance or rights
qualification.

[OpenSSF Scorecard](https://github.com/ossf/scorecard), [SLSA](https://slsa.dev/),
and [Sigstore Cosign](https://github.com/sigstore/cosign) provide complementary
supply-chain controls. They should be used as per-repository dimensions, not
collapsed into a claim that a repository is safe or trustworthy. Scorecard
results are heuristics and require interpretation.

## What appears distinctive about our composition

The individual parts are not novel in isolation. The unusual part is the
composition across one maintained estate:

1. RaRa performs repository archaeology and candidate restoration.
2. The active repositories specialize the recovered work by domain.
3. Portfolio state is published as exact-head, repository-specific evidence.
4. Function, rights, integration, review, deployment, and provenance are kept
   as separate assurance dimensions.
5. Automatic merging is selective and path-restricted; substantive policy,
   source, test, dependency, publication, rights, and evidence changes remain
   human-gated.
6. Uncertainty is represented as PASS, FAIL, HOLD, or UNKNOWN rather than
   hidden inside a score.

That composition is defensibly uncommon in the public projects reviewed. It is
not a proof of uniqueness.

## Recommended assimilation order

1. Extend the portfolio manifest into a replayable evidence matrix with
   per-cell verdicts and replay commands.
2. Add explicit runner identity, revision, execution mode, and
   author-produced versus independent-produced labels.
3. Add mutation/falsifier fixtures for every verifier and require the expected
   verdict to change when one byte, identity, authorization, or head reference
   changes.
4. Define a versioned control-plane contract separately from telemetry and
   policy enforcement.
5. Add a reusable safety scenario catalog covering adversarial instructions,
   tool misuse, exfiltration, replay, wrong identity, lost replies, and duplicate
   execution.
6. Add machine-readable supply-chain observations, including action pinning,
   artifact provenance, and per-repository Scorecard-style checks.
7. Keep automatic merging limited to the current documentation-only lane until
   the evidence matrix and independent-verifier layer exist.

## Bottom line

The community has already built many of the components we need. The best path is
assimilation and composition, not reinvention: adopt their bounded evidence
semantics, replayable vectors, independent-verifier model, receipt discipline,
history-graph methods, and adversarial evaluation patterns while preserving the
portfolio-specific federation and restoration architecture.
