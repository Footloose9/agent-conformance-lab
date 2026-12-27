"""Prepare issue review proposals with explicit dependency closure."""
import hashlib
import json
import re
from pathlib import Path
from portfolio_discovery import get
from portfolio_request import build

DEPENDENCY_MARKER = re.compile(r"^\s*federation-depends-on\s*:\s*(.*?)\s*$", re.IGNORECASE | re.MULTILINE)


def declared_dependencies(body):
    """Read only explicit issue declarations; never infer dependencies from prose."""
    values = []
    for match in DEPENDENCY_MARKER.finditer(body or ""):
        values.extend(part.strip() for part in match.group(1).split(","))
    if any(not value or len(value) > 256 for value in values):
        raise ValueError("invalid dependency declaration")
    return sorted(set(values))


def obligation_key(repository, issue, issue_body_sha256):
    """Stable issue-content identity, not proof of semantic equivalence or execution reuse."""
    identity = {"repository": repository.casefold(), "issue": int(issue),
                "issue_body_sha256": issue_body_sha256}
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


def plan(discovery, queue, results):
    known = {}
    receipts = {}
    for path in sorted(queue.glob("*.json")):
        packet = json.loads(path.read_text(encoding="utf-8"))
        packet["approved_for_external_inference"] = True
        packet_digest = hashlib.sha256(json.dumps(packet, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        known[packet_digest] = []
    for path in sorted(results.glob("*.json")):
        raw = path.read_bytes()
        result = json.loads(raw)
        if result.get("status") == "completed" and result.get("packet_sha256") in known:
            result_digest = hashlib.sha256(raw).hexdigest()
            known[result["packet_sha256"]].append(result_digest)
            receipts[result_digest] = {
                "review_key": result.get("review_key"),
                "packet_sha256": result["packet_sha256"],
                "result_sha256": result_digest,
                "authority": "advisory",
            }
    rows = []
    for work in discovery["work"]:
        repo, number = work["repository"], work["issue"]
        identity = {k: work[k] for k in ("repository", "issue", "source_head", "issue_body_sha256")}
        if hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest() != work["work_key"]:
            raise ValueError("discovery work identity mismatch")
        meta = get(f"repos/{repo}")
        head = get(f"repos/{repo}/commits/{meta['default_branch']}")["sha"]
        if head != work["source_head"]:
            rows.append({**work, "state": "rediscover"})
            continue
        issue = get(f"repos/{repo}/issues/{number}")
        body = issue.get("body") or ""
        if issue.get("state") != "open" or hashlib.sha256(body.encode()).hexdigest() != work["issue_body_sha256"]:
            rows.append({**work, "state": "rediscover"})
            continue
        try:
            _, packet = build(repo, number, body)
            dependencies = declared_dependencies(body)
        except ValueError:
            rows.append({**work, "state": "unsupported_excerpt"})
            continue
        approved = {**packet, "approved_for_external_inference": True}
        packet_digest = hashlib.sha256(json.dumps(approved, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        matches = sorted(set(known.get(packet_digest, [])))
        execution_binding = hashlib.sha256(
            json.dumps([work["work_key"], packet_digest, dependencies], separators=(",", ":")).encode()
        ).hexdigest()
        rows.append({
            **work,
            "state": "reuse_advisory" if matches else "review_proposed",
            "packet": packet,
            "packet_sha256": packet_digest,
            "advisory_digests": matches,
            "dependencies": dependencies,
            "source_revision_verified_by_advisory": False,
            "engineering_complete": False,
            "advisory_receipts": [receipts[m] for m in matches],
            "result_scope": "issue-content-only",
            "execution_binding": execution_binding,
        })
    engineering = []
    for row in rows:
        if row["state"] not in ("reuse_advisory", "review_proposed"):
            continue
        binding = {
            "repository": row["repository"],
            "source_head": row["source_head"],
            "work_key": row["work_key"],
            "issue": row["issue"],
            "issue_body_sha256": row["issue_body_sha256"],
            "dependencies": row.get("dependencies", []),
            "execution_binding": row["execution_binding"],
        }
        engineering.append({
            **binding,
            "schema": "portfolio-engineering-work.v1",
            "obligation_key": obligation_key(row["repository"], row["issue"], row["issue_body_sha256"]),
            "engineering_key": hashlib.sha256(json.dumps(binding, sort_keys=True).encode()).hexdigest(),
            "advisory_receipts": row["advisory_receipts"],
            "required_verification": ["exact_destination_revision", "independent_review", "destination_native_ci"],
            "state": "source_discovery_required",
            "engineering_complete": False,
        })
    return {"schema": "portfolio-dispatch-plan.v1", "work": rows, "engineering_work": engineering}


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("discovery", type=Path)
    p.add_argument("queue", type=Path)
    p.add_argument("results", type=Path)
    a = p.parse_args()
    print(json.dumps(plan(json.loads(a.discovery.read_text()), a.queue, a.results), indent=2))
