"""Derive advisory result routes; never mutate an originating repository."""
import argparse
import hashlib
import json
from pathlib import Path
from portfolio_request import PORTFOLIO


def routes(queue, results):
    packets = {}
    for path in sorted(queue.glob("*.json")):
        packet = json.loads(path.read_text(encoding="utf-8"))
        packet["approved_for_external_inference"] = True
        digest = hashlib.sha256(json.dumps(packet, sort_keys=True,
                                           ensure_ascii=False).encode()).hexdigest()
        packets[digest] = packet
    for path in sorted(results.glob("*.json")):
        raw = path.read_bytes()
        result = json.loads(raw)
        packet = packets.get(result.get("packet_sha256"))
        if packet is None or result.get("status") != "completed":
            continue
        for row in packet["evidence"]:
            repo, issue = row.get("repository"), row.get("issue")
            if repo not in PORTFOLIO or type(issue) is not int or issue <= 0:
                continue
            yield {"repository": repo, "issue": issue,
                   "issue_url": "https://github.com/" + repo + "/issues/" + str(issue),
                   "review_key": result["review_key"],
                   "result_sha256": hashlib.sha256(raw).hexdigest(),
                   "authority": "advisory", "delivery": "pending"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("queue", type=Path)
    p.add_argument("results", type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"schema": "portfolio-result-routes.v1",
        "routes": list(routes(args.queue, args.results))}, indent=2, sort_keys=True)+"\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
