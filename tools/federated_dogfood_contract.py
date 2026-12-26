#!/usr/bin/env python3
"""Run the non-promoting exact-head federation contract exercise.

This phase verifies that each declared capability and profile exists at the
resolved repository head, then emits one content-addressed receipt per
producer/consumer pair. It intentionally does not execute declared commands.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from tools.validate_federation_manifest import (
    build_plan,
    load_json,
    validate_capabilities,
    validate_manifest,
    validate_resolved_heads,
)


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--capability-dir", type=Path, required=True)
    parser.add_argument("--checkouts", type=Path, required=True)
    parser.add_argument("--resolved-heads", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    manifest = load_json(args.manifest)
    rows = validate_manifest(manifest)
    heads = validate_resolved_heads(load_json(args.resolved_heads), rows)
    capabilities: dict[str, list[dict[str, Any]]] = {}
    digests: dict[str, str] = {}
    roots: dict[str, Path] = {}
    failures: list[str] = []

    for row in rows:
        repository = row["repository"]
        slug = repository.split("/", 1)[1]
        root = args.checkouts / slug
        roots[repository] = root
        try:
            actual = git(root, "rev-parse", "HEAD")
        except (OSError, subprocess.CalledProcessError) as exc:
            failures.append(f"{repository}: checkout unavailable: {exc}")
            continue
        if actual != heads[repository]:
            failures.append(f"{repository}: checkout head {actual} != resolved head {heads[repository]}")
        cap_path = args.capability_dir / slug / row["capability_manifest"]
        try:
            capabilities[repository] = validate_capabilities(load_json(cap_path), repository)
            digests[repository] = hashlib.sha256(cap_path.read_bytes()).hexdigest()
        except ValueError as exc:
            failures.append(str(exc))
            capabilities[repository] = []
        profile = root / row["profile"]
        if not profile.is_file():
            failures.append(f"{repository}: missing profile at exact head: {row['profile']}")
        for capability in capabilities[repository]:
            path = root / capability["path"]
            if not path.exists():
                failures.append(f"{repository}/{capability['id']}: missing declared path {capability['path']}")

    plan = build_plan(manifest, capabilities, heads, digests)
    receipts = []
    for pair in plan["pairs"]:
        producer = pair["producer"]
        consumer = pair["consumer"]
        producer_ok = producer not in failures and producer in roots and roots[producer].is_dir()
        consumer_ok = consumer not in failures and consumer in roots and roots[consumer].is_dir()
        checks = {
            "producer_head_bound": producer_ok and git(roots[producer], "rev-parse", "HEAD") == heads[producer],
            "consumer_head_bound": consumer_ok and git(roots[consumer], "rev-parse", "HEAD") == heads[consumer],
            "producer_capabilities_declared": producer in capabilities and bool(capabilities[producer]),
            "consumer_profile_present": consumer_ok and (roots[consumer] / "conformance-profile.json").is_file(),
            "promotion_blocked": True,
        }
        receipts.append({
            **pair,
            "schema": "public-integrity.federated-dogfood-receipt.v1",
            "execution": "contract-exercise",
            "command_execution": "deferred-until-capability-adapter-qualified",
            "checks": checks,
            "status": "passed" if all(checks.values()) else "failed",
        })

    result = {
        "schema": "public-integrity.federated-dogfood-receipts.v1",
        "mode": "contract-exercise",
        "execution_authority": "Public Integrity",
        "repository_heads": heads,
        "capability_manifest_sha256": digests,
        "pair_count": len(receipts),
        "passed": sum(row["status"] == "passed" for row in receipts),
        "failed": sum(row["status"] == "failed" for row in receipts),
        "failures": failures,
        "receipts": receipts,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 1 if failures or result["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
