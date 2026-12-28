# Hermes routing and cost conformance R001

This offline fixture covers deterministic provider inference, model-alias resolution, and cost reconciliation for Hermes-compatible adapters. It directly addresses the silent-zero failure mode described in Hermes issue #3525.

The contract requires:

- a bare model name to resolve through an explicit provider-inference rule;
- a short model alias to resolve to a canonical pricing identity;
- a versioned pricing snapshot and declared pricing basis;
- input and output usage receipts with reconciled line-item costs;
- fallback attempts to retain their own route and receipt identities;
- unresolved pricing or missing usage to remain explicit rather than becoming a false $0.00 result.

No inference, provider call, credential, or paid request is made. All prices and usage values are synthetic fixture data.
