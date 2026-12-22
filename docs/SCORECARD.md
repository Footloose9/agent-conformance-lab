# Local evidence scorecard

Run `python -m harness.scorecard path/to/results.jsonl` from the repository root.
Use `--expected-tip sha256:...` with an independently retained chain tip to
detect a changed or truncated store relative to that pin.

The report retains every record in append order, with source, declared evidence
classification, adapter and subject identity, status, failure count, and
reported metrics. A missing metric is not a zero. Declared execution-binding
evaluation metadata is shown separately, never independently verified by the
scorecard. The generic result schema does not require task or scorer identity;
where it is unavailable the report does not infer it from run names. Where the
subject declares task, scorer, reducer, version, few-shot or sample counts,
the scorecard projects those allowlisted fields separately from the metrics.
A declared source ID is also retained; these additions do not qualify
comparison or establish the meaning of a metric. Status
counts describe records, not success rates or benchmark scores.

The scorecard does not rank, average metrics, compare models, infer missing
evidence, execute a benchmark, contact providers, or qualify publication.
A valid chain is not authenticity proof. An unpinned chain cannot establish
completeness. Finite numeric metrics are required; rejected input yields no
report. No stored receipt contents, failure details, output references, or
arbitrary subject metadata are projected. The report is local, not a
sanitization boundary: declared identity, source and metric names may themselves
contain sensitive text. Review before sharing.

Synthetic, imported and other evidence classifications remain distinct
declared labels; no automatic promotion or cross-source comparison occurs.
