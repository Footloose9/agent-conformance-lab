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
    repository_ok: dict[str, bool] = {}
    profile_ok: dict[str, bool] = {}
    capability_paths_ok: dict[str, bool] = {}
    failures: list[str] = []

    for row in rows:
        repository = row["repository"]
        slug = repository.split("/", 1)[1]
        root = args.checkouts / slug
        roots[repository] = root
        current_ok = True
        try:
            actual = git(root, "rev-parse", "HEAD")
        except (OSError, subprocess.CalledProcessError) as exc:
            failures.append(f"{repository}: checkout unavailable: {exc}")
            current_ok = False
            actual = ""
        if actual != heads[repository]:
            failures.append(f"{repository}: checkout head {actual} != resolved head {heads[repository]}")
            current_ok = False
        repository_ok[repository] = current_ok

        cap_path = args.capability_dir / slug / row["capability_manifest"]
        try:
            capabilities[repository] = validate_capabilities(load_json(cap_path), repository)
            digests[repository] = hashlib.sha256(cap_path.read_bytes()).hexdigest()
        except ValueError as exc:
            failures.append(str(exc))
            capabilities[repository] = []
            current_ok = False

        profile = root / row["profile"]
        profile_ok[repository] = profile.is_file()
        if not profile_ok[repository]:
            failures.append(f"{repository}: missing profile at exact head: {row['profile']}")
            current_ok = False

        paths_ok = True
        for capability in capabilities[repository]:
            path = root / capability["path"]
            if not path.exists():
                failures.append(f"{repository}/{capability['id']}: missing declared path {capability['path']}")
                paths_ok = False
                current_ok = False
        capability_paths_ok[repository] = paths_ok
        repository_ok[repository] = current_ok

    plan = build_plan(manifest, capabilities, heads, digests)
    receipts = []
    for pair in plan["pairs"]:
        producer = pair["producer"]
        consumer = pair["consumer"]
        checks = {
            "producer_head_bound": repository_ok.get(producer, False),
            "consumer_head_bound": repository_ok.get(consumer, False),
            "producer_capabilities_declared": producer in capabilities and bool(capabilities[producer]),
            "producer_capability_paths_present": capability_paths_ok.get(producer, False),
            "consumer_profile_present": profile_ok.get(consumer, False),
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
