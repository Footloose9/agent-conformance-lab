"""Classify discovered work without invoking inference or changing repositories."""
import argparse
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

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("discovery", type=Path)
    p.add_argument("receipts", type=Path)
    a = p.parse_args()
    print(json.dumps(reconcile(json.loads(a.discovery.read_text()), json.loads(a.receipts.read_text())), indent=2))
