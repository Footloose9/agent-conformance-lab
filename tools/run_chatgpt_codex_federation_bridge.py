#!/usr/bin/env python3
"""Bridge approved Launchpad Codex receipts into the federation handoff queue.

This module deliberately stops at a sanitized handoff. It does not publish to
GitHub, read OPENAI_API_KEY, or promote inference results. The existing local
worker remains the only component allowed to execute the adapter.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
from typing import Any, Callable

import run_chatgpt_codex_local_worker as worker


HANDOFF_SCHEMA = "agent-conformance-lab.local-inference-federation-handoff.v1"
HANDOFF_AUTHORITY = "launchpad-local-codex"
_ALLOWED_RECEIPT_FIELDS = (
    "schema",
    "job_id",
    "request_sha256",
    "status",
    "run_id",
    "adapter_id",
    "adapter_revision",
    "model_id",
    "reasoning_effort",
    "source_repository",
    "source_revision",
    "challenge_id",
    "challenge_revision",
    "result_sha256",
    "raw_output",
    "credentials",
    "github_writes",
)


def sanitize_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Keep only the worker's bounded, non-secret completion fields."""
    sanitized = {key: receipt[key] for key in _ALLOWED_RECEIPT_FIELDS if key in receipt}
    if sanitized.get("schema") != worker.RECEIPT_SCHEMA:
        raise RuntimeError("worker returned an unsupported receipt schema")
    if sanitized.get("status") != "completed":
        raise RuntimeError("only completed worker receipts may enter the handoff queue")
    if sanitized.get("raw_output") != "excluded" or sanitized.get("credentials") != "excluded":
        raise RuntimeError("worker receipt is not sanitized")
    if sanitized.get("github_writes") != []:
        raise RuntimeError("worker receipt claims a GitHub write")
    return sanitized


def handoff_for(receipt: dict[str, Any]) -> dict[str, Any]:
    sanitized = sanitize_receipt(receipt)
    receipt_sha256 = worker.digest_json(sanitized)
    return {
        "schema": HANDOFF_SCHEMA,
        "job_id": sanitized["job_id"],
        "request_sha256": sanitized["request_sha256"],
        "receipt_sha256": receipt_sha256,
        "receipt": sanitized,
        "publication": "pending",
        "authority": HANDOFF_AUTHORITY,
        "raw_output": "excluded",
        "credentials": "excluded",
        "github_writes": [],
    }


def retain_handoff(path: Path, handoff: dict[str, Any]) -> dict[str, Any]:
    """Write once, or verify an identical prior handoff on replay."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if worker.canonical(existing) != worker.canonical(handoff):
            raise RuntimeError(f"conflicting federation handoff exists: {path}")
        return existing
    worker.write_json(path, handoff)
    return handoff


def process_job(
    job: dict[str, Any],
    state_root: Path,
    output_root: Path,
    handoff_root: Path,
    repo_root: Path,
    runner: Callable[[Path, Path, str, Path, str], None] = worker.default_runner,
) -> dict[str, Any]:
    receipt = worker.process_job(job, state_root, output_root, repo_root, runner)
    if receipt.get("status") != "completed":
        return receipt
    handoff = handoff_for(receipt)
    retained = retain_handoff(handoff_root / f"{handoff['job_id']}.json", handoff)
    return {
        "schema": HANDOFF_SCHEMA,
        "job_id": retained["job_id"],
        "status": "handed_off",
        "handoff": str(handoff_root / f"{handoff['job_id']}.json"),
        "receipt_sha256": retained["receipt_sha256"],
        "replay": "duplicate" if receipt.get("replay") == "duplicate" else "new",
    }


def process_queue(
    queue: Path,
    state_root: Path,
    output_root: Path,
    handoff_root: Path,
    repo_root: Path,
    runner: Callable[[Path, Path, str, Path, str], None] = worker.default_runner,
) -> list[dict[str, Any]]:
    results = []
    for path in sorted(queue.glob("*.json")):
        job = json.loads(path.read_text(encoding="utf-8"))
        results.append(process_job(job, state_root, output_root, handoff_root, repo_root, runner))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--watch", action="store_true", help="poll the queue; no scheduler or GitHub write is created")
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    args = parser.parse_args()
    while True:
        for result in process_queue(args.queue, args.state, args.output, args.handoff, args.repo_root):
            print(json.dumps(result, sort_keys=True), flush=True)
        if not args.watch:
            return 0
        time.sleep(max(args.poll_seconds, 0.1))


if __name__ == "__main__":
    raise SystemExit(main())
