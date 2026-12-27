#!/usr/bin/env python3
"""Inspect or explicitly reconcile Public Integrity unknown deliveries.

The command never retries an external effect. Reconciliation accepts an
identity-bound central event-ingress proof only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from public_integrity_webhook import Inbox


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--evidence-ref")
    parser.add_argument("--identity")
    parser.add_argument(
        "--reconcile",
        action="store_true",
        help="accept one unknown identity after validating central ingress proof",
    )
    args = parser.parse_args()

    inbox = Inbox(args.database)
    if not args.reconcile:
        rows = inbox.unknown()
        if args.identity:
            rows = [row for row in rows if row["identity"] == args.identity]
        print(json.dumps({
            "schema": "public-integrity-reconciliation-inspection.v1",
            "unknown_count": len(rows),
            "records": rows,
            "action": "inspection_only",
        }, indent=2, sort_keys=True))
        return 0

    if args.evidence is None or not args.evidence_ref or not args.identity:
        parser.error("--reconcile requires --identity, --evidence, and --evidence-ref")
    raw = args.evidence.read_bytes()
    evidence = json.loads(raw)
    source = evidence.get("source_event", {})
    if source.get("identity") != args.identity:
        raise ValueError("evidence identity does not match --identity")
    digest = hashlib.sha256(raw).hexdigest()
    expected_ref = (
        f"refs/heads/evidence/event-ingress/{args.identity}/{digest}"
    )
    if args.evidence_ref != expected_ref:
        raise ValueError("evidence ref does not match the supplied evidence bytes")
    inbox.accept_reconciled(args.identity, evidence, args.evidence_ref)
    print(json.dumps({
        "schema": "public-integrity-reconciliation-result.v1",
        "identity": args.identity,
        "state": "dispatch_accepted",
        "resolution_ref": args.evidence_ref,
        "action": "accepted_from_identity_bound_ingress_proof",
        "retry_performed": False,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
