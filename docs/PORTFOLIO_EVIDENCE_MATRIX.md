# Portfolio Evidence Matrix

This matrix is the portfolio's first replay-oriented evidence register. It
records bounded claims, exact heads, evidence references, replay commands, and
the relationship between the runner and the repository producer.

It deliberately does not calculate a trust score. A successful functional
workflow cannot establish rights, deployment, provenance, or independent human
review.

## Verdicts

- AGREES: the cited evidence supports the stated bounded claim.
- CONTRADICTED: the cited evidence conflicts with the claim and the basis is
  recorded.
- CANNOT_TELL: evidence exists but is insufficient to decide the claim.
- UNSUPPORTED: the current verifier does not cover the claim.
- NOT_RUN: no verifier was run for the claim.

These verdicts are about evidence and verifier coverage, not about the intrinsic
quality of a repository.

## Independence

Every cell records:

- the exact repository head;
- the runner identity and execution mode;
- whether the result is author-produced, independently produced, mixed, or
  unknown;
- evidence references;
- a replay command;
- explicit limits.

A GitHub Actions run owned by the repository maintainer is author-produced.
A same-account observation is not independent human review. Zero open pull
requests is not evidence of independent review.

## Initial matrix

The initial file is
portfolio-ledger/portfolio-evidence-matrix-20261227.json. It covers six
repositories across head identity, function, integration, rights, review,
deployment, and provenance.

The current matrix intentionally contains many CANNOT_TELL and NOT_RUN cells.
That is a successful outcome of the design: it prevents unrelated passing
checks from being silently promoted into claims they do not test.

## Required evolution

The next verifier revision should:

1. replay each cell from a clean environment;
2. publish a signed run report with runner identity and revision;
3. include mutation fixtures for head identity, authorization, evidence bytes,
   and retry/lost-reply behavior;
4. require a verdict change when a mutation should invalidate a claim;
5. add independent implementations for at least the critical identity and
   receipt checks.

Until those conditions exist, the matrix is an evidence register and planning
contract, not a conformance certification.
