"""Consume the pinned RaRa core and retain its evidence in the incumbent ledger."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from tools.reconciliation_store import retain

REVISION = "76741414d2cfa6023bc5b27d9ac3cb91e5557a37"

def execute(source, packet, ledger):
    source = Path(source).resolve()
    head = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if head != REVISION:
        raise ValueError("unexpected RaRa source revision")
    result = json.loads(subprocess.check_output(
        [sys.executable, str(source / "tools/engineering_handoff.py"), str(Path(packet).resolve())],
        text=True))
    if result.get("schema") != "rara.federated-cycle.v1":
        raise ValueError("unexpected RaRa result schema")
    envelope = {"schema": "portfolio-rara-evidence.v1", "source_revision": head,
                "result": result, "engineering_complete": False}
    return retain(ledger, envelope)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("packet")
    parser.add_argument("ledger")
    args = parser.parse_args()
    print(execute(args.source, args.packet, args.ledger))
