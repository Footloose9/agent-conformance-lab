"""Materialize public issue review proposals; never execute inference."""
import hashlib
import json
import sys
from pathlib import Path
from portfolio_request import build

def enqueue(plan, queue):
    if plan.get("schema") != "portfolio-dispatch-plan.v1":
        raise ValueError("invalid plan")
    queue.mkdir(parents=True, exist_ok=True)
    existing = set()
    for path in queue.glob("*.json"):
        packet = json.loads(path.read_text())
        existing.add(hashlib.sha256(json.dumps(packet, sort_keys=True, ensure_ascii=False).encode()).hexdigest())
    for row in plan["work"]:
        if row["state"] != "review_proposed":
            continue
        packet = row["packet"]
        key, expected = build(row["repository"], row["issue"], packet["evidence"][0]["public_issue_excerpt"])
        if packet != expected:
            raise ValueError("unexpected packet")
        if key in existing:
            continue
        with (queue / (key + ".json")).open("x", encoding="utf-8") as stream:
            json.dump(packet, stream, sort_keys=True, indent=2)
        existing.add(key)

if __name__ == "__main__":
    enqueue(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
