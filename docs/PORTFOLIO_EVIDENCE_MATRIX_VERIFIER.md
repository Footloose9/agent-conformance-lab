# Portfolio Evidence Matrix Verifier Contract

The reference validator at
tools/validate_portfolio_evidence_matrix.py checks cross-field invariants
that are difficult to express safely in a structural schema alone.

It currently rejects:

- unsupported verdicts, runner modes, or producer relationships;
- malformed or duplicate cell identities;
- malformed exact-head SHAs;
- AGREES cells with no evidence references;
- CONTRADICTED cells without a textual basis;
- claims of independent production from a repository-owned runner;
- missing replay commands or limits.

The mutation fixtures in
portfolio-ledger/portfolio-evidence-matrix-mutation-fixtures-20261227.json are
the minimum falsification catalog for the next verifier revision. They include
wrong-head, missing-evidence, false-independence, unqualified-rights,
lost-reply/duplicate-effect, and unrecorded-runner-revision mutations.

A future independent implementation must:

1. run against the same fixtures;
2. identify its own implementation and revision;
3. publish a machine-readable result;
4. preserve the original matrix and mutation inputs;
5. demonstrate that the expected verdict changes when a mutation invalidates a
claim.

The reference validator is not an independent verifier. It is the first
executable contract for building and testing one.

## Live branch-head verifier

M001 is implemented by `tools/verify_live_branch_heads.py`. It resolves each
public branch with `git ls-remote` and compares pinned entries to the public
reference in `portfolio-ledger/portfolio-live-branch-heads-20261227.json`.
Control repositories use `verification_mode: live_only` because a manifest
cannot pin the SHA of the commit that contains itself; the other four
repositories remain freshness-sensitive pinned snapshots. The mutation harness
requires the unmutated snapshot to match live state, then replaces the ACPX
expected head with its previous commit and requires the live verifier to reject
the mutation.

The snapshot is intentionally freshness-sensitive. A legitimate advancement of
a pinned default branch requires a new observation and manifest update; a stale
snapshot is a failed verification, not an implicit pass.

## M005 runtime effect observer

M005 is implemented by `tools/m005_runtime_effect_observer.py` and exercised
through `tools/execute_portfolio_evidence_mutations.py`. The observer executes
the repository's real `Inbox` and `drain` path with a synthetic effect sink:
the first delivery commits an effect and raises a simulated lost-reply error.
The remediated path moves the identity into a durable `delivery_unknown` hold,
and a retry does not invoke the effect a second time.

The qualified result is `REPLAY_SAFETY_GUARD_CONFIRMED`: at-most-once behavior
under an ambiguous reply is established for this path, while completion of the
held obligation still requires explicit reconciliation. This does not establish
downstream GitHub idempotency or cryptographic provenance. The prior M005
observation on the pre-remediation commit remains a durable record of the
replay-safety defect that motivated the guard.


## M006 runner-registry verifier

M006 is implemented by `tools/verify_portfolio_runner_registry.py` and
exercised by the mutation harness. The dated registry at
`portfolio-ledger/portfolio-runner-registry-20261227.json` records exact
runner identity/mode pairs, a human-readable runner revision, the cells to which
each entry applies, and the supporting evidence references.

The verifier requires exact registry membership and a registry entry that points
back to the matrix cell. It therefore refuses an unrecorded runner identity or
mode instead of attributing the cell to an unqualified independent replay. The
registry is an attribution record, not cryptographic attestation; a recorded
repository runner is not an independent review, and the snapshot must be
refreshed when runner identities change.
