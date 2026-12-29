# Observation receipt contract v1

This contract is the neutral handoff between a provider-facing read-only adapter and the conformance/run-result layer. It records what response was observed and when, without claiming that the provider is authentic, current, consensus-final, or authorized.

Schema: [observation-receipt-v1.schema.json](../schemas/observation-receipt-v1.schema.json)

## Required fields

| Field | Meaning |
| --- | --- |
| `schema_version` | `agent-conformance-lab.observation-receipt.v1`. |
| `source` | HTTPS provider or public source endpoint. URL userinfo is rejected. |
| `source_method` | The provider method used, such as `ledger` or `account_lines`. |
| `captured_at_utc` | Explicit UTC capture time with a `Z` suffix. |
| `raw_response_sha256` | SHA-256 of the raw response text captured by the adapter. |
| `pagination` | `NOT_APPLICABLE`, `COMPLETE`, `PARTIAL`, or `UNKNOWN`. |
| `ledger_index` / `ledger_hash` | Optional chain-specific binding; when one is present, both are required. |
| `provider_reports_validated` | Optional provider claim, not independent finality. |

## Hyperfabric compatibility

Hyperfabric Evolution's manual XRPL read-only receipts map directly to this contract: its `source`, `source_method`, `captured_at_utc`, `raw_response_sha256`, `pagination`, `ledger_index`, `ledger_hash`, and `provider_reports_validated` fields are intentionally aligned. The contract does not import Hyperfabric code or assert that a receipt was independently verified.

The typed run-result schema may carry an array of these receipts at `provenance.observation_receipts`. This lets a conformance result preserve source evidence without placing raw responses, credentials, account secrets, or private traces in the public result.

## Negative boundary

A receipt is rejected when its digest is malformed, capture time is not explicit UTC, ledger binding is incomplete, pagination is unknown without being declared, a URL contains userinfo, an unallowlisted field appears, or a high-confidence secret marker is present.

A passing validator establishes only structural conformance. It does not authenticate the provider, recompute the digest against an external source, prove consensus, establish ownership, or authorize signing/submission.
