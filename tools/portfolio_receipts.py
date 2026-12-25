"""Derive accounting receipts from hosted review results without executing inference."""
import argparse
import hashlib
import json
import re
from pathlib import Path

HEX = re.compile(r"[0-9a-f]{64}")


def receipt(path):
    raw = path.read_bytes()
    result = json.loads(raw)
    key = result["review_key"]
    if not isinstance(key, str) or not HEX.fullmatch(key) or path.stem != key:
        raise ValueError("review identity mismatch")
    if result.get("status") != "completed":
        raise ValueError("response not completed")
    usage = result["usage"]
    counts = {k: usage[k] for k in ("input_tokens", "output_tokens", "total_tokens")}
    if any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError("invalid token counts")
    if counts["input_tokens"] + counts["output_tokens"] != counts["total_tokens"]:
        raise ValueError("inconsistent token counts")
    return {"review_key": key, "result_sha256": hashlib.sha256(raw).hexdigest(),
            "usage": counts, "response_metadata": {k: result[k] for k in
            ("packet_sha256", "requested_model", "reported_model", "response_id") if k in result},
            "monetary_cost": None, "authority": "advisory"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    rows = [receipt(path) for path in sorted(args.results.glob("*.json"))]
    if not rows:
        raise ValueError("no completed review receipts")
    totals = {k: sum(row["usage"][k] for row in rows) for k in
              ("input_tokens", "output_tokens", "total_tokens")}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"schema": "portfolio-inference-receipts.v1",
        "receipts": rows, "totals": totals}, sort_keys=True, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
