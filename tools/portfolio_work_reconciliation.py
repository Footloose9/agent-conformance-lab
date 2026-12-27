"""Classify discovered work without invoking inference or changing repositories."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def _execution_binding(work):
    """Verify both legacy plans and dependency-aware plans."""
    identity = [work["work_key"], work["packet_sha256"]]
    if "dependencies" in work:
        dependencies = work["dependencies"]
        if not isinstance(dependencies, list) or any(not isinstance(value, str) or not value for value in dependencies):
            raise ValueError("invalid dependency declaration")
        identity.append(sorted(set(dependencies)))
    return hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest()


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
        expected = _execution_binding(work)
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


def federation_observations(dispatches, observations, completions):
    """Join exact historical dispatch identities; profile success is not engineering completion."""
    fields = ("repository", "expected_revision", "workflow_id", "previous_run_id", "origin_run_id")

    def identity(row):
        return tuple(row[k] for k in fields)

    indexed = {}
    for row in observations:
        if row.get("schema") != "portfolio-destination-observation.v1":
            raise ValueError("unknown observation schema")
        key = identity(row)
        if key in indexed:
            raise ValueError("duplicate observation identity")
        indexed[key] = row
    if completions.get("schema") != "portfolio-destination-job-reconciliation.v1":
        raise ValueError("unknown completion schema")
    jobs = {}
    for row in completions["observations"]:
        key = (row["repository"], str(row["run_id"]))
        if key in jobs:
            raise ValueError("duplicate job observation")
        jobs[key] = row
    rows = []
    seen = set()
    for receipt in dispatches:
        if receipt.get("schema") != "portfolio-dispatch-receipt.v1":
            raise ValueError("unknown dispatch schema")
        key = identity(receipt)
        if key in seen:
            raise ValueError("duplicate dispatch identity")
        seen.add(key)
        observed = indexed.get(key, {})
        runs = []
        for run in observed.get("observations", []):
            if run["head_sha"] != receipt["expected_revision"] or int(run["id"]) <= int(receipt["previous_run_id"]):
                raise ValueError("destination revision or run boundary mismatch")
            completion = jobs.get((receipt["repository"], str(run["id"])), {}) if str(receipt["origin_run_id"]) == str(completions["origin_run_id"]) else {}
            profile = any(j["name"] == "profile / repository-profile" and j["status"] == "completed" and j["conclusion"] == "success" for j in completion.get("jobs", []))
            runs.append({**run, "profile_success_observed": profile})
        rows.append({**receipt, "observations": runs, "causal_binding": "not_established",
                     "engineering_complete": False, "authority": "observation",
                     "next_action": "reconcile_engineering_work" if any(r["profile_success_observed"] for r in runs) else "observe_destination"})
    if set(indexed) - seen:
        raise ValueError("unmatched destination observations")
    return {"schema": "portfolio-federation-reconciliation.v1", "work": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("discovery", type=Path)
    p.add_argument("receipts", type=Path)
    a = p.parse_args()
    print(json.dumps(reconcile(json.loads(a.discovery.read_text()), json.loads(a.receipts.read_text())), indent=2))
