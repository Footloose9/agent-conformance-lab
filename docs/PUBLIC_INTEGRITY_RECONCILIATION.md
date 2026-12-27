# Public Integrity Unknown-Delivery Reconciliation

The webhook consumer is intentionally fail-closed.

When a delivery attempt has an ambiguous outcome, the durable inbox moves the
identity to `delivery_unknown`. The consumer does not retry it automatically.
This prevents a lost acknowledgement from duplicating an external effect.

## Reconciliation proof

`tools/reconcile_public_integrity_inbox.py` has two modes:

- inspection prints the current unknown identities and their durable errors;
- reconciliation accepts one identity only when the supplied
  `portfolio-event-ingress.v1` record is exact and its bytes hash to the
  identity-bound ref
  `refs/heads/evidence/event-ingress/<identity>/<sha256>`.

The evidence must be produced by the central
`Portfolio app dispatch` ingress. It must bind the same repository, run,
attempt, head, conclusion, workflow path, completed status, and dispatch
identity as the inbox record. The reconciler then marks the record
`dispatch_accepted` with the evidence ref. It never performs a retry.

If the proof is absent, mismatched, or malformed, the record remains
`delivery_unknown` and requires further investigation. A future retry path,
if needed, must be a separate explicit operation backed by proof that no
external effect was committed; it is not part of this automatic reconciler.

## Example

Inspect the host-local inbox:

```sh
python3 tools/reconcile_public_integrity_inbox.py \
  --database /path/to/public-integrity-inbox.db
```

After independently fetching and verifying the exact event-ingress ref:

```sh
python3 tools/reconcile_public_integrity_inbox.py \
  --database /path/to/public-integrity-inbox.db \
  --identity <identity> \
  --evidence /path/to/event.json \
  --evidence-ref refs/heads/evidence/event-ingress/<identity>/<sha256> \
  --reconcile
```

The command reports `retry_performed: false` on every successful
reconciliation.
