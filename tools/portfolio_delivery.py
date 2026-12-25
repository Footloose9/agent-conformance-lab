"""Prepare advisory issue comments from verified result routes; no network writes."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from portfolio_request import PORTFOLIO

HEX = re.compile(r"[0-9a-f]{64}")


def prepare(route, results):
    repo, issue, key = route["repository"], route["issue"], route["review_key"]
    if repo not in PORTFOLIO or type(issue) is not int or issue <= 0:
        raise ValueError("invalid destination")
    if not isinstance(key, str) or not HEX.fullmatch(key):
        raise ValueError("invalid review key")
    raw = (results / (key + ".json")).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != route["result_sha256"]:
        raise ValueError("result digest mismatch")
    result = json.loads(raw)
    if result.get("review_key") != key or result.get("status") != "completed":
        raise ValueError("invalid completed result")
    # Publish provenance only; model-generated text is not an instruction.
    marker = "<!-- portfolio-review:" + key + " -->"
    body = (marker + "\nHosted advisory review completed.\n\n"
            + "Review key: `" + key + "`\n"
            + "Result SHA-256: `" + digest + "`\n"
            + "Token usage: `" + json.dumps(result["usage"], sort_keys=True) + "`\n\n"
            + "Engineering findings require independent review before implementation.")
    return {"repository": repo, "issue": issue, "review_key": key,
            "body": body, "idempotency_marker": marker, "delivery": "pending"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("routes", type=Path)
    p.add_argument("results", type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    manifest = json.loads(args.routes.read_text(encoding="utf-8"))
    if manifest["schema"] != "portfolio-result-routes.v1":
        raise ValueError("invalid route schema")
    envelopes = [prepare(route, args.results) for route in manifest["routes"]]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"schema": "portfolio-delivery.v1",
        "envelopes": envelopes}, indent=2, sort_keys=True)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
