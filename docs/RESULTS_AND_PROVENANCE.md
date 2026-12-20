# Append-Only Results and Provenance

The result store records neutral benchmark outcomes without retrieving sources, invoking adapters, calculating scores, or rewriting prior evidence.

## Record boundary

Each JSONL record contains:

- schema identifier;
- recording timestamp supplied by the caller;
- previous-record identifier;
- neutral result identity and adapter revision;
- explicit lifecycle status;
- named metrics, if the adapter produced them;
- structured failures and opaque receipts;
- declared provenance.

Provenance requires a source, source revision, observation date, free-form classification, and may include method and limitations. Classifications remain open-ended so future evidence systems are not forced into a closed ontology.

## Integrity behavior

Every record receives a SHA-256 content identifier and links to the preceding record. Reading the store verifies:

- JSON syntax;
- record identifier against canonical record content;
- hash-chain continuity;
- supported record schema;
- nonempty recording metadata;
- required provenance;
- complete result identity and lifecycle status;
- credential-like fields across the entire record.

Tampered, malformed, blank, reordered, or middle-deleted records fail closed. A standalone log cannot prove that its final tail was not truncated; external checkpoints or signed heads are required for that claim.

The implementation uses process-local locking, append mode, flush, and filesystem synchronization. Cross-process callers must use one writer per store unless an external locking/checkpoint mechanism is supplied.

## Privacy boundary

Credential-like fields are rejected in provenance, results, failures, metrics, receipts, and nested extension data. Adapter exceptions are sanitized by the runner. Output references and receipts should be opaque hashes or separately authorized public references, never raw private output.

The store does not retrieve URLs, inspect credentials, infer source truth, or publish private data.

## Scoring boundary

The store preserves statuses such as refused, failed, timed out, cancelled, and invalidated. It does not convert them to zero, success, or a universal score. A separate benchmark-specific comparison layer must justify any metric aggregation.
