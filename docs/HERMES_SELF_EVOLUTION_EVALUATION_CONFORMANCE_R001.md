# Hermes self-evolution evaluation conformance R001

This offline fixture defines an integrity boundary for self-evolution experiments. It is designed around the failure modes represented by Hermes self-evolution work on routing transfer, evidence exposure, duplicate experiments, stale GEPA checkpoints, and order-only benchmark shortcuts.

A candidate edit may be called an improvement only when:

- baseline and candidate use explicit catalog hashes and the same pinned request split;
- the recorded model route is evaluated, not only lexical BM25 selection;
- held-out and control results are present;
- usage and cost receipts reconcile;
- an interrupted recorder cannot admit a duplicate experiment or duplicate cost;
- stale checkpoints are rejected;
- failed tool replies cannot create evidence credit or follow-up authority;
- order-only selection shortcuts are reported as diagnostics, not model improvement.

No provider, model, paid evaluation, checkpoint execution, or external side effect is used. All scores, hashes, receipts, and costs are synthetic.
