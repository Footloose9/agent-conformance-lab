#!/usr/bin/env python3
"""Bounded Launchpad worker for the local ChatGPT-backed Codex adapter.

The worker consumes explicit, source-pinned job envelopes.  It never reads
OPENAI_API_KEY, writes to GitHub, schedules itself, or publishes model output.
Only the existing deterministic adapter may produce a result, and only a
sanitized receipt is retained by this orchestration layer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any, Callable


SCHEMA = "agent-conformance-lab.local-inference-job.v1"
RECEIPT_SCHEMA = "agent-conformance-lab.local-inference-receipt.v1"
REFUSAL_SCHEMA = "agent-conformance-lab.local-inference-refusal.v1"
ADAPTER_ID = "model.openai.chatgpt-codex.local"
ADAPTER_REVISION = "r1"
MODEL_ID = "gpt-5.6-luna"
REASONING_EFFORT = "high"
SOURCE_REPOSITORY = "Footloose9/scientia-universalis"
SHA256 = 64


class RefusedJob(ValueError):
    """The job is not authorized for this worker."""

    def __init__(self, reason_code: str, message: str):
        super().__init__(message)
        self.reason_code = reason_code


class WorkerInterrupted(RuntimeError):
    """The adapter stopped before a completed receipt could be emitted."""


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest_json(value: Any) -> str:
    return digest_bytes(canonical(value))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _sha(value: Any, field: str) -> None:
    if not isinstance(value, str) or len(value) != SHA256 or any(char not in "0123456789abcdef" for char in value):
        raise RefusedJob("invalid_digest", f"{field} must be a lowercase SHA-256 digest")


def validate_job(job: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(job, dict) or job.get("schema") != SCHEMA:
        raise RefusedJob("schema_mismatch", "job schema is not supported")
    job_id = job.get("job_id")
    if not isinstance(job_id, str) or not job_id or len(job_id) > 200 or any(char in job_id for char in "/\\"):
        raise RefusedJob("invalid_job_id", "job_id must be a non-empty path-safe string")
    if job.get("approved_for_local_inference") is not True:
        raise RefusedJob("local_inference_not_approved", "job is not explicitly approved for local inference")
    adapter = job.get("adapter")
    if not isinstance(adapter, dict):
        raise RefusedJob("missing_adapter", "adapter declaration is required")
    expected = {"id": ADAPTER_ID, "revision": ADAPTER_REVISION, "model_id": MODEL_ID, "reasoning_effort": REASONING_EFFORT}
    if any(adapter.get(key) != value for key, value in expected.items()):
        raise RefusedJob("adapter_not_authorized", "adapter, model, or reasoning configuration is not authorized")
    source = job.get("source")
    if not isinstance(source, dict) or source.get("repository") != SOURCE_REPOSITORY:
        raise RefusedJob("source_not_authorized", "only the pinned Scientia Universalis source is authorized")
    revision = source.get("revision")
    if not isinstance(revision, str) or len(revision) != 40 or any(char not in "0123456789abcdef" for char in revision):
        raise RefusedJob("source_not_pinned", "source revision must be a 40-character lowercase commit SHA")
    challenge_path = source.get("challenge_path")
    if not isinstance(challenge_path, str) or not challenge_path:
        raise RefusedJob("challenge_missing", "source.challenge_path is required")
    challenge_digest = source.get("challenge_sha256")
    _sha(challenge_digest, "source.challenge_sha256")
    if job.get("task") != "structural_graph_completion":
        raise RefusedJob("task_not_authorized", "only the bounded structural graph task is authorized")
    return job


def load_challenge(job: dict[str, Any]) -> tuple[dict[str, Any], Path]:
    path = Path(job["source"]["challenge_path"]).expanduser().resolve()
    if not path.is_file():
        raise RefusedJob("challenge_missing", "pinned challenge file is not present")
    raw = path.read_bytes()
    if digest_bytes(raw) != job["source"]["challenge_sha256"]:
        raise RefusedJob("challenge_digest_mismatch", "challenge bytes do not match the pinned digest")
    try:
        challenge = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RefusedJob("challenge_invalid", "challenge is not valid JSON") from exc
    if not isinstance(challenge, dict) or not challenge.get("challenge_id") or not challenge.get("challenge_revision"):
        raise RefusedJob("challenge_invalid", "challenge identity is incomplete")
    return challenge, path


def default_runner(repo_root: Path, challenge: Path, source_revision: str, output: Path, run_id: str) -> None:
    adapter = repo_root / "tools" / "run_chatgpt_codex_structural_r001.py"
    if not adapter.is_file():
        raise WorkerInterrupted("local adapter is absent")
    command = [
        sys.executable,
        str(adapter),
        "--challenge", str(challenge),
        "--scientia-revision", source_revision,
        "--model", MODEL_ID,
        "--run-id", run_id,
        "--output", str(output),
    ]
    completed = subprocess.run(command, cwd=repo_root, capture_output=True, text=True, timeout=900, check=False)
    if completed.returncode != 0:
        raise WorkerInterrupted("local adapter failed before completion")


def _result_summary(output: Path, job: dict[str, Any], challenge: dict[str, Any]) -> dict[str, Any]:
    result_path = output / "run-result.json"
    if not result_path.is_file():
        raise WorkerInterrupted("adapter did not emit run-result.json")
    raw = result_path.read_bytes()
    result = json.loads(raw)
    run = result.get("run", {})
    subject = result.get("subject", {})
    if result.get("schema_version") != "agent-conformance-lab.run-result.v1" or run.get("status") != "success":
        raise WorkerInterrupted("adapter result is not a successful run-result")
    if subject.get("source_revision") != job["source"]["revision"] or subject.get("model_id") != MODEL_ID:
        raise WorkerInterrupted("adapter result does not match the authorized source or model")
    observed_manifest_digest = result.get("provenance", {}).get("run_manifest_digest")
    expected_manifest_digest = job["source"]["challenge_sha256"]
    if observed_manifest_digest not in {expected_manifest_digest, "sha256:" + expected_manifest_digest}:
        raise WorkerInterrupted("adapter result challenge digest does not match the job")
    return {
        "schema": RECEIPT_SCHEMA,
        "job_id": job["job_id"],
        "request_sha256": digest_json(job),
        "status": "completed",
        "run_id": run.get("run_id"),
        "adapter_id": run.get("adapter_id"),
        "adapter_revision": run.get("adapter_version"),
        "model_id": subject.get("model_id"),
        "reasoning_effort": REASONING_EFFORT,
        "source_repository": job["source"]["repository"],
        "source_revision": job["source"]["revision"],
        "challenge_id": challenge["challenge_id"],
        "challenge_revision": challenge["challenge_revision"],
        "result_sha256": digest_bytes(raw),
        "raw_output": "excluded",
        "credentials": "excluded",
        "github_writes": [],
    }


def process_job(
    job: dict[str, Any],
    state_root: Path,
    output_root: Path,
    repo_root: Path,
    runner: Callable[[Path, Path, str, Path, str], None] = default_runner,
) -> dict[str, Any]:
    job_id = job.get("job_id", "unidentified") if isinstance(job, dict) else "unidentified"
    target = output_root / job_id
    try:
        job = validate_job(job)
        challenge, challenge_path = load_challenge(job)
    except RefusedJob as exc:
        refusal = {"schema": REFUSAL_SCHEMA, "job_id": job_id, "status": "refused", "reason_code": exc.reason_code, "message": str(exc)}
        write_json(target / "refusal.json", refusal)
        return refusal

    target.mkdir(parents=True, exist_ok=True)
    receipt_path = target / "receipt.json"
    if receipt_path.is_file():
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt.get("request_sha256") != digest_json(job):
            raise RuntimeError("completed receipt does not match replayed job")
        return {**receipt, "replay": "duplicate"}

    state = {"schema": "agent-conformance-lab.local-inference-state.v1", "job_id": job["job_id"], "status": "started", "request_sha256": digest_json(job)}
    write_json(state_root / (job["job_id"] + ".json"), state)
    try:
        run_id = "chatgpt-codex-local-" + job["job_id"]
        runner(repo_root, challenge_path, job["source"]["revision"], target, run_id)
        receipt = _result_summary(target, job, challenge)
        write_json(receipt_path, receipt)
        write_json(state_root / (job["job_id"] + ".json"), {**state, "status": "completed"})
        return receipt
    except Exception as exc:
        write_json(state_root / (job["job_id"] + ".json"), {**state, "status": "interrupted", "error_class": type(exc).__name__})
        return {"schema": RECEIPT_SCHEMA, "job_id": job["job_id"], "status": "interrupted", "recovery": "replay_same_job"}


def process_queue(queue: Path, state_root: Path, output_root: Path, repo_root: Path) -> list[dict[str, Any]]:
    results = []
    for path in sorted(queue.glob("*.json")):
        results.append(process_job(json.loads(path.read_text(encoding="utf-8")), state_root, output_root, repo_root))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--watch", action="store_true", help="poll the local queue; no scheduler or GitHub write is created")
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    args = parser.parse_args()
    while True:
        process_queue(args.queue, args.state, args.output, args.repo_root)
        if not args.watch:
            return 0
        time.sleep(max(args.poll_seconds, 0.1))


if __name__ == "__main__":
    raise SystemExit(main())
