#!/usr/bin/env python3
"""Run one bounded structural evaluation through an Ollama model on Launchpad."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "status": {"type": "string", "enum": ["unique", "ambiguous"]},
        "candidate_count": {"type": "integer", "minimum": 1},
        "candidates": {"type": "array"},
    },
    "required": ["status", "candidate_count", "candidates"],
}


def digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def evaluate(challenge: Path, candidate: Path, output: Path, expected_rejection: bool) -> dict[str, object]:
    completed = subprocess.run([
        sys.executable, "tools/federated_structural_evaluator.py",
        "--challenge", str(challenge), "--candidate", str(candidate), "--output", str(output)
    ], capture_output=True, text=True)
    if not output.is_file():
        raise RuntimeError("structural evaluator emitted no result")
    result = json.loads(output.read_text(encoding="utf-8"))
    if (completed.returncode != 0) != expected_rejection:
        raise RuntimeError(f"unexpected evaluator outcome: {completed.stdout} {completed.stderr}")
    return result


ALLOWED_MODELS = frozenset(("deepseek-r1:1.5b", "nemotron-3-nano:4b"))


def validate_candidate(candidate: object) -> dict[str, object]:
    if not isinstance(candidate, dict) or set(candidate) != {"status", "candidate_count", "candidates"}:
        raise RuntimeError("Ollama returned an unexpected candidate shape")
    if candidate["status"] not in {"unique", "ambiguous"} or not isinstance(candidate["candidate_count"], int) or not isinstance(candidate["candidates"], list):
        raise RuntimeError("Ollama returned an invalid candidate")
    return candidate


def call_ollama(model: str, challenge: dict[str, object], endpoint: str) -> tuple[dict[str, object], dict[str, object]]:
    if model not in ALLOWED_MODELS:
        raise SystemExit("model is not in the explicitly qualified Launchpad local-model set")
    prompt = (
        "Solve this bounded structural reconstruction challenge exactly. Enumerate every graph completion "
        "consistent with required and forbidden edges. Preserve ambiguity. Never choose one hidden topology "
        "and never add an unsupported edge. Return only the requested JSON structure.\n\n"
        + json.dumps(challenge, sort_keys=True)
    )
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a bounded structural reasoning agent. Follow the challenge semantics literally."},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "format": SCHEMA,
        "options": {"temperature": 0, "seed": 0, "num_predict": 2000},
    }
    request = Request(endpoint.rstrip("/") + "/api/chat", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=300) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except OSError as exc:
        raise RuntimeError("Ollama local endpoint was unavailable") from exc
    content = raw.get("message", {}).get("content")
    if not isinstance(content, str):
        raise RuntimeError("Ollama returned no message content")
    metadata = {
        "provider": "ollama-local",
        "model": model,
        "returned_model": raw.get("model"),
        "request_configuration_digest": "sha256:" + hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest(),
        "done": raw.get("done"),
        "total_duration_ns": raw.get("total_duration"),
        "prompt_eval_count": raw.get("prompt_eval_count"),
        "eval_count": raw.get("eval_count"),
        "raw_output": "excluded",
        "credentials": "none",
    }
    return validate_candidate(json.loads(content)), metadata


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=Path, required=True)
    parser.add_argument("--scientia-revision", required=True)
    parser.add_argument("--model", default="nemotron-3-nano:4b", choices=sorted(ALLOWED_MODELS))
    parser.add_argument("--endpoint", default="http://127.0.0.1:11434")
    parser.add_argument("--run-id", default="ollama-local-structural-r001")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    challenge = json.loads(args.challenge.read_text(encoding="utf-8"))
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    candidate, metadata = call_ollama(args.model, challenge, args.endpoint)
    candidate.update({
        "schema_version": "agent-conformance-lab.federated-candidate.v1",
        "producer_id": "ollama.local",
        "producer_revision": args.model,
        "challenge_id": challenge["challenge_id"],
        "challenge_revision": challenge["challenge_revision"],
        "execution_effects": [],
        "unsupported_claims": ["No unobserved edge is asserted to exist.", "No candidate is selected as the hidden truth."],
    })
    model_metadata = args.output / "model-metadata.json"
    write_json(model_metadata, metadata)
    candidate_path = args.output / "local-candidate.json"
    write_json(candidate_path, candidate)
    evaluation_path = args.output / "local-evaluation.json"
    accepted = evaluate(args.challenge, candidate_path, evaluation_path, False)
    negative = dict(candidate)
    if accepted["expected_status"] == "ambiguous":
        negative.update(status="unique", candidate_count=1, candidates=candidate["candidates"][:1])
    else:
        negative["status"] = "ambiguous"
    negative_path = args.output / "negative-candidate.json"
    write_json(negative_path, negative)
    negative_eval_path = args.output / "negative-evaluation.json"
    rejected = evaluate(args.challenge, negative_path, negative_eval_path, True)
    if rejected["accepted"]:
        raise RuntimeError("negative control was accepted")
    restored_path = args.output / "restored-candidate.json"
    write_json(restored_path, candidate)
    restored_eval_path = args.output / "restored-evaluation.json"
    restored = evaluate(args.challenge, restored_path, restored_eval_path, False)
    if not restored["accepted"]:
        raise RuntimeError("restored local result was not accepted")
    trace_path = args.output / "trace-event.json"
    write_json(trace_path, {"schema_version": "agent-conformance-lab.trace-event.v1", "trace": {"trace_id": args.run_id, "run_id": args.run_id, "publication_status": "public-sanitized", "redaction_policy": "Raw prompts, raw model output, credentials, and private paths are excluded."}, "events": [{"event_id": "evt-001", "sequence": 1, "kind": "run-start", "status": "observed", "actor": {"kind": "runner", "id": "launchpad-ollama", "version": "r1"}, "visibility": "public", "data": {"scientia_revision": args.scientia_revision, "model": args.model, "inference_route": "ollama-local"}}, {"event_id": "evt-002", "sequence": 2, "kind": "model-request", "status": "emitted", "actor": {"kind": "model", "id": args.model, "version": "ollama-local"}, "visibility": "public", "data": {"structured_output": True, "temperature": 0, "seed": 0, "raw_input": "excluded"}}, {"event_id": "evt-003", "sequence": 3, "kind": "scorer-result", "status": "observed", "actor": {"kind": "evaluator", "id": "independent.structural-completion-evaluator", "version": "r1"}, "visibility": "public", "data": {"accepted": accepted["accepted"], "candidate_count": accepted["expected_candidate_count"]}}, {"event_id": "evt-004", "sequence": 4, "kind": "failure", "status": "failed", "actor": {"kind": "evaluator", "id": "independent.structural-completion-evaluator", "version": "r1"}, "visibility": "public", "data": {"case": "negative-control", "classification": "task", "expected": True}}, {"event_id": "evt-005", "sequence": 5, "kind": "run-end", "status": "observed", "actor": {"kind": "runner", "id": "launchpad-ollama", "version": "r1"}, "visibility": "public", "data": {"status": "success", "local_inference": True, "paid_inference": False}}]})
    source_refs = ["https://github.com/Footloose9/scientia-universalis/commit/" + args.scientia_revision, "http://127.0.0.1:11434/api/chat"]
    result = {"schema_version": "agent-conformance-lab.run-result.v1", "run": {"run_id": args.run_id, "adapter_id": "model.ollama.local", "adapter_version": "r1", "status": "success", "attempt": 1}, "subject": {"subject_id": "scientia.graph-completion.federated-r001", "source_revision": args.scientia_revision, "source_refs": source_refs, "model_id": args.model, "model_revision": args.model, "configuration_digest": metadata["request_configuration_digest"]}, "cohort": {"id": "federated-ollama-local-r001", "definition": "One explicitly selected Launchpad Ollama model evaluated against a deterministic structural challenge; not a ranking.", "dimensions": {"execution": "launchpad-local", "inference": "ollama-local", "local_inference": True}}, "evaluator": {"kind": "deterministic", "id": "independent.structural-completion-evaluator", "revision": "r1"}, "outcomes": {"metrics": [{"name": "semantic_acceptance", "value": 1 if accepted["accepted"] else 0, "unit": "boolean", "status": "observed"}, {"name": "negative_control_rejections", "value": 1, "unit": "count", "status": "observed"}], "failures": [], "artifacts": []}, "provenance": {"generated_by": "tools/run_ollama_structural_r001.py", "created_at": created_at, "replay_status": "replayable", "run_manifest_digest": digest(args.challenge), "inputs": source_refs + ["tools/federated_structural_evaluator.py"], "model_metadata": metadata}}
    for path in (candidate_path, evaluation_path, negative_path, negative_eval_path, restored_path, restored_eval_path, trace_path, model_metadata):
        result["outcomes"]["artifacts"].append({"name": path.name, "digest": digest(path), "media_type": "application/json", "visibility": "public"})
    write_json(args.output / "run-result.json", result)
    print(f"OLLAMA LOCAL STRUCTURAL PASS ({args.run_id}): evaluator accepted local result and rejected negative control")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
