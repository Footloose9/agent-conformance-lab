# Portfolio Inference R001 Evidence Persistence

Portfolio inference R001 does not write generated results directly to protected
`main`. Its persistence step creates one immutable evidence ref per workflow
run and attempt:

```
refs/heads/evidence/portfolio-inference-r001/<run_id>/<run_attempt>
```

The ref contains the generated review results, queue state, accounting and
delivery receipts, and `portfolio-inference-evidence-receipt.json`. The
receipt records the workflow run, attempt, source head, and exact evidence ref.

This is an observation/preservation channel. It does not automatically promote
generated material into the product branch. Promotion must occur through a
reviewable PR and the normal protected-branch governance checks. The
`.github/workflows/portfolio-inference-r001-promotion.yml` workflow validates
the ref and creates that PR; it does not merge it. A rerun gets a
new attempt-specific ref, so concurrent or repeated runs cannot overwrite one
another.
