"""Classify discovered work without invoking inference or changing repositories."""
import argparse
import hashlib
import json
import re
from pathlib import Path

def reconcile(discovery, receipts):
    if discovery.get("schema") != "portfolio-discovery.v1":
        raise ValueError("unknown discovery schema")
    if receipts.get("schema") != "portfolio-work-receipts.v1":
        raise ValueError("unknown receipt schema")
    completed = {}
    for receipt in receipts["receipts"]:
        key = receipt["work_key"]
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("invalid work identity")
        if receipt.get("status") == "completed" and re.fullmatch(r"[0-9a-f]{64}", receipt.get("result_sha256", "")):
            completed.setdefault(key, set()).add(receipt["result_sha256"])
    rows = []
    for work in discovery["work"]:
        key = work["work_key"]
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("invalid work identity")
        matches = completed.get(key, set())
        state = "review_required" if not matches else "receipt_present" if len(matches) == 1 else "conflicting_receipts"
        rows.append({**work, "state": state, "result_digests": sorted(matches), "authority": "proposal"})
    return {"schema": "portfolio-work-reconciliation.v1", "work": rows}

def advisory_receipts(plan):
    """Correlate advisory observations without claiming revision execution."""
    if plan.get("schema") != "portfolio-dispatch-plan.v1":
        raise ValueError("unknown dispatch schema")
    rows = []
    for work in plan["work"]:
        if "execution_binding" not in work:
            continue
        key, packet = work["work_key"], work["packet_sha256"]
        expected = hashlib.sha256(json.dumps([key, packet], separators=(",", ":")).encode()).hexdigest()
        if work["execution_binding"] != expected:
            raise ValueError("execution binding mismatch")
        for receipt in work.get("advisory_receipts", []):
            if receipt["packet_sha256"] != packet:
                raise ValueError("receipt packet mismatch")
            if not all(isinstance(receipt.get(k), str) and re.fullmatch(r"[0-9a-f]{64}", receipt[k])
                       for k in ("review_key", "result_sha256")):
                continue
            rows.append({**receipt, "work_key": key, "execution_binding": expected,
                         "status": "completed", "scope": "issue-content-only",
                         "engineering_complete": False})
    return {"schema": "portfolio-work-receipts.v1", "receipts": rows}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("discovery", type=Path)
    p.add_argument("receipts", type=Path)
    a = p.parse_args()
    print(json.dumps(reconcile(json.loads(a.discovery.read_text()), json.loads(a.receipts.read_text())), indent=2))
