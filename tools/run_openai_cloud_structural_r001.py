#!/usr/bin/env python3
"""Run one authorized cloud-model structural evaluation through Responses API.

This lane is manual-only and fail-closed when OPENAI_API_KEY is absent.
The model produces a candidate; the repository-owned evaluator determines
whether it is correct. No model ranking or local inference is performed.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen


API_URL = "https://api.openai.com/v1/responses"
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "status": {"type": "string", "enum": ["unique", "ambiguous"]},
        "candidate_count": {"type": "integer", "minimum": 1},
        "candidates": {
            "type": "array",
            "items": {
                "type": "array",
                "items": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "minItems": 2,
                    "maxItems": 2
                }
            }
        }
    },
    "required": ["status", "candidate_count", "candidates"]
}


def digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def output_text(value: object) -> str | None:
    if isinstance(value, dict):
        if value.get("type") == "output_text" and isinstance(value.get("text"), str):
            return value["text"]
        for child in value.values():
            found = output_text(child)
            if found is not None:
                return found
    elif isinstance(value, list):
        for child in value:
            found = output_text(child)
            if found is not None:
                return found
    return None


def call_responses(model: str, challenge: dict[str, object], reasoning_effort: str) -> tuple[dict[str, object], dict[str, object]]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is absent; no cloud request was sent")
    prompt = (
        "Solve this bounded structural reconstruction challenge exactly. "
        "Enumerate every graph completion consistent with required and forbidden edges. "
        "Preserve ambiguity. Never choose one hidden topology and never add an unsupported edge. "
        "Return only the requested JSON structure.\n\n"
        + json.dumps(challenge, sort_keys=True)
    )
    body = {
        "model": model,
        "input": [
            {
                "role": "system",
                "content": [
                    {
                        "type": "input_text",
                        "text": "You are a bounded structural reasoning agent. Follow the challenge semantics literally."
                    }
                ]
            },
            {"role": "user", "content": [{"type": "input_text", "text": prompt}]}
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "structural_candidate",
                "strict": True,
                "schema": SCHEMA
            }
        },
        "reasoning": {"effort": reasoning_effort},
        "max_output_tokens": 2000
    }
    request = Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
        method="POST"
    )
    with urlopen(request, timeout=120) as response:
        raw = json.loads(response.read().decode("utf-8"))
    text = output_text(raw)
    if text is None:
        raise RuntimeError("Responses API returned no output text")
    candidate = json.loads(text)
    metadata = {
        "model": model,
        "returned_model": raw.get("model"),
        "request_configuration_digest": "sha256:" + hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest(),
        "response_id": raw.get("id"),
        "status": raw.get("status"),
        "usage": raw.get("usage", {}),
        "reasoning_effort": reasoning_effort
    }
    return candidate, metadata


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def evaluate(challenge: Path, candidate: Path, output: Path, expected_rejection: bool) -> dict[str, object]:
    completed = subprocess.run([
        sys.executable, "tools/federated_structural_evaluator.py",
        "--challenge", str(challenge), "--candidate", str(candidate), "--output", str(output)
    ], capture_output=True, text=True, encoding="utf-8", errors="replace")
    result = json.loads(output.read_text(encoding="utf-8"))
    if (completed.returncode != 0) != expected_rejection:
        raise RuntimeError(f"unexpected evaluator outcome: {completed.stdout} {completed.stderr}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=Path, required=True)
    parser.add_argument("--scientia-revision", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--run-id", default="openai-cloud-structural-r001")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reasoning-effort", choices=("low", "medium", "high"), default="high")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    challenge = json.loads(args.challenge.read_text(encoding="utf-8"))
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    events = [
        {
            "event_id": "evt-001", "sequence": 1, "kind": "run-start", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "status": "observed", "actor": {"kind": "runner", "id": "github-hosted", "version": "r1"},
            "visibility": "public", "data": {"scientia_revision": args.scientia_revision, "model": args.model}
        },
        {
            "event_id": "evt-002", "sequence": 2, "kind": "model-request", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "status": "emitted", "actor": {"kind": "model", "id": args.model, "version": "cloud"},
            "visibility": "public", "data": {"api": "Responses", "structured_output": True, "raw_input": "excluded"}
        }
    ]
    candidate, metadata = call_responses(args.model, challenge, args.reasoning_effort)
    write_json(args.output / "model-metadata.json", metadata)
    candidate.update({
        "schema_version": "agent-conformance-lab.federated-candidate.v1",
        "producer_id": "openai.responses.cloud-model",
        "producer_revision": args.model,
        "challenge_id": challenge["challenge_id"],
        "challenge_revision": challenge["challenge_revision"],
        "execution_effects": [],
        "unsupported_claims": [
            "No unobserved edge is asserted to exist.",
            "No candidate is selected as the hidden truth."
        ]
    })
    events.append({
        "event_id": "evt-003", "sequence": 3, "kind": "model-response", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "observed", "actor": {"kind": "model", "id": args.model, "version": "cloud"},
        "visibility": "public", "data": {
            "response_id": metadata.get("response_id"),
            "status": metadata.get("status"),
            "usage": metadata.get("usage", {}),
            "raw_output": "excluded"
        }
    })

    candidate_path = args.output / "cloud-candidate.json"
    write_json(candidate_path, candidate)
    evaluation_path = args.output / "cloud-evaluation.json"
    accepted = evaluate(args.challenge, candidate_path, evaluation_path, False)
    events.append({
        "event_id": "evt-004", "sequence": 4, "kind": "scorer-result", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "observed", "actor": {"kind": "evaluator", "id": "independent.structural-completion-evaluator", "version": "r1"},
        "visibility": "public", "data": {"accepted": accepted["accepted"], "candidate_count": accepted["expected_candidate_count"]}
    })

    negative = dict(candidate)
    if challenge["semantics"]["expected_status"] == "ambiguous":
        negative["status"] = "unique"
        negative["candidate_count"] = 1
        negative["candidates"] = candidate["candidates"][:1]
    else:
        negative["status"] = "ambiguous"
    negative_path = args.output / "negative-candidate.json"
    write_json(negative_path, negative)
    negative_eval_path = args.output / "negative-evaluation.json"
    rejected = evaluate(args.challenge, negative_path, negative_eval_path, True)
    if rejected["accepted"]:
        raise RuntimeError("negative control was accepted")
    events.append({
        "event_id": "evt-005", "sequence": 5, "kind": "failure", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "failed", "actor": {"kind": "evaluator", "id": "independent.structural-completion-evaluator", "version": "r1"},
        "visibility": "public", "data": {"case": "negative-control", "classification": "task", "expected": True}
    })

    restored_path = args.output / "restored-candidate.json"
    write_json(restored_path, candidate)
    restored_eval_path = args.output / "restored-evaluation.json"
    restored = evaluate(args.challenge, restored_path, restored_eval_path, False)
    if not restored["accepted"]:
        raise RuntimeError("restored cloud result was not accepted")
    events.append({
        "event_id": "evt-006", "sequence": 6, "kind": "scorer-result", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "observed", "actor": {"kind": "evaluator", "id": "independent.structural-completion-evaluator", "version": "r1"},
        "visibility": "public", "data": {"case": "restored", "accepted": True}
    })
    events.append({
        "event_id": "evt-007", "sequence": 7, "kind": "run-end", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "observed", "actor": {"kind": "runner", "id": "github-hosted", "version": "r1"},
        "visibility": "public", "data": {"status": "success", "local_inference": False, "paid_inference": True}
    })

    challenge_url = "https://github.com/Footloose9/scientia-universalis/blob/" + args.scientia_revision + "/challenges/" + args.challenge.name
    source_refs = [challenge_url, "https://platform.openai.com/docs/api-reference/responses"]
    trace_path = args.output / "trace-event.json"
    write_json(trace_path, {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": args.run_id,
            "run_id": args.run_id,
            "publication_status": "public-sanitized",
            "redaction_policy": "Raw prompts, raw model output, credentials, and private paths are excluded."
        },
        "events": events
    })
    result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": args.run_id,
            "adapter_id": "model.openai.responses.cloud",
            "adapter_version": "r1",
            "status": "success",
            "attempt": 1
        },
        "subject": {
            "subject_id": "scientia.graph-completion.federated-r001",
            "source_revision": args.scientia_revision,
            "source_refs": source_refs,
            "model_id": args.model,
            "model_revision": args.model,
            "configuration_digest": metadata["request_configuration_digest"]
        },
        "cohort": {
            "id": "federated-cloud-structural-r001",
            "definition": "One explicitly selected OpenAI cloud model evaluated against a deterministic structural challenge; not a ranking.",
            "dimensions": {"execution": "github-hosted", "inference": "authorized-cloud", "local_inference": False}
        },
        "evaluator": {
            "kind": "deterministic",
            "id": "independent.structural-completion-evaluator",
            "revision": "r1"
        },
        "outcomes": {
            "metrics": [
                {"name": "semantic_acceptance", "value": 1 if accepted["accepted"] else 0, "unit": "boolean", "status": "observed"},
                {"name": "negative_control_rejections", "value": 1, "unit": "count", "status": "observed"},
                {"name": "duplicate_effects", "value": None, "unit": "count", "status": "not-applicable"}
            ],
            "failures": [],
            "artifacts": []
        },
        "provenance": {
            "generated_by": "tools/run_openai_cloud_structural_r001.py",
            "created_at": created_at,
            "replay_status": "replayable",
            "run_manifest_digest": digest(args.challenge),
            "inputs": source_refs + ["tools/federated_structural_evaluator.py"],
            "model_metadata": metadata
        }
    }
    for path in (candidate_path, evaluation_path, negative_path, negative_eval_path, restored_path, restored_eval_path, trace_path):
        result["outcomes"]["artifacts"].append({
            "name": path.name, "digest": digest(path), "media_type": "application/json", "visibility": "public"
        })
    write_json(args.output / "model-metadata.json", metadata)
    result["outcomes"]["artifacts"].append({
        "name": "model-metadata.json", "digest": digest(args.output / "model-metadata.json"),
        "media_type": "application/json", "visibility": "public"
    })
    write_json(args.output / "run-result.json", result)
    print(f"OPENAI CLOUD STRUCTURAL PASS ({args.run_id}): evaluator accepted cloud result and rejected negative control")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
