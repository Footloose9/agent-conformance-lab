#!/usr/bin/env python3
"""Observe duplicate effects after a lost delivery reply and retry."""

from __future__ import annotations

import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from tools.public_integrity_webhook import Inbox, drain


class LostReply(RuntimeError):
    """The effect committed, but the delivery acknowledgement was lost."""


def _record() -> dict[str, Any]:
    identity = hashlib.sha256(
        b"synthetic-m005:footloose9/acpx:123:1:" + b"a" * 40
    ).hexdigest()
    return {
        "repository": "footloose9/acpx",
        "run": 123,
        "attempt": 1,
        "head": "a" * 40,
        "identity": identity,
        "conclusion": "success",
    }


def observe() -> dict[str, Any]:
    record = _record()
    effects: list[dict[str, Any]] = []
    first_delivery = True

    with tempfile.TemporaryDirectory() as temporary:
        inbox = Inbox(Path(temporary) / "m005-inbox.db")
        inbox.admit(record)

        def deliver(event: dict[str, Any], _token: str) -> None:
            nonlocal first_delivery
            effects.append({
                "effect_identity": event["identity"],
                "effect_ordinal": len(effects) + 1,
            })
            if first_delivery:
                first_delivery = False
                raise LostReply("synthetic reply loss after effect commit")

        interruption_observed = False
        try:
            drain(inbox, lambda: "synthetic-token", deliver)
        except LostReply:
            interruption_observed = True

        pending_after_lost_reply = inbox.pending()
        drain(inbox, lambda: "synthetic-token", deliver)
        pending_after_retry = inbox.pending()

    counts = Counter(effect["effect_identity"] for effect in effects)
    duplicate_effect_count = sum(max(count - 1, 0) for count in counts.values())
    detected = (
        interruption_observed
        and len(pending_after_lost_reply) == 1
        and len(pending_after_retry) == 0
        and duplicate_effect_count == 1
    )
    return {
        "observer_id": "portfolio-m005-runtime-effect-observer",
        "observer_revision": "1.0",
        "valid": detected,
        "verdict": "CONTRADICTED" if detected else "NOT_DETECTED",
        "scenario": "effect commits, reply is lost, retry repeats the effect",
        "effect_count": len(effects),
        "effects_by_identity": dict(counts),
        "duplicate_effect_count": duplicate_effect_count,
        "interruption_observed": interruption_observed,
        "pending_after_lost_reply": len(pending_after_lost_reply),
        "pending_after_retry": len(pending_after_retry),
        "limits": [
            "The observer exercises the real drain and Inbox code with a synthetic effect sink.",
            "The observer detects replay safety failure; it does not claim downstream GitHub idempotency.",
        ],
    }


def main() -> int:
    report = observe()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
