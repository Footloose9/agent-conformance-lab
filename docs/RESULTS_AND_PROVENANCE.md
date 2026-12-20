# Append-Only Results and Provenance

The result store records neutral benchmark outcomes without retrieving sources, invoking adapters, calculating scores, or rewriting prior evidence.

## Record boundary

Each JSONL record contains:

- schema identifier;
- recording timestamp supplied by the caller;
- neutral result identity and adapter revision;
- explicit lifecycle status;
- named metrics, if the adapter produced them;
- structured failures and opaque receipts;
- declared provenance.

Provenance requires a source, source revision, observation date, free-form classification, and may include method and limitations. Classifications remain open-ended so future evidence systems are not forced into a closed ontology.

## Integrity behavior

Every record receives a SHA-256 content identifier. Reading the store verifies:

- JSON syntax;
- record identifier against canonical record content;
- supported record schema;
- required provenance;
- valid lifecycle status.

Tampered, malformed, blank, or unsupported records fail closed. The store appends using file append mode and never truncates or rewrites an existing record.

## Privacy boundary

Credential-like fields are rejected from provenance. Adapter exceptions are already sanitized by the runner. Output references and receipts should be opaque hashes or separately authorized public references, never raw private output.

The store does not retrieve URLs, inspect credentials, infer source truth, or publish private data.

## Scoring boundary

The store preserves statuses such as refused, failed, timed out, cancelled, and invalidated. It does not convert them to zero, success, or a universal score. A separate benchmark-specific comparison layer must justify any metric aggregation.
