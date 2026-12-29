#!/usr/bin/env python3
"""Run one structural evaluation through the local ChatGPT-backed Codex session.

This adapter deliberately does not read OPENAI_API_KEY. It invokes the locally
authenticated Codex CLI, which uses the user's ChatGPT/Codex entitlement on the
Launchpad. It is intended for a Launchpad worker or an equivalent local runner;
GitHub-hosted Actions cannot consume a local ChatGPT session.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


from run_openai_cloud_structural_r001 import digest, evaluate, write_json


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
                    "maxItems": 2,
                },
            },
        },
    },
    "required": ["status", "candidate_count", "candidates"],
}


def run_codex(model: str, challenge: dict[str, object]) -> tuple[dict[str, object], dict[str, object]]:
    codex = shutil.which("codex")
    if not codex:
        raise SystemExit("codex CLI is absent; no inference request was sent")

    prompt = (
        "Solve this bounded structural reconstruction challenge exactly. "
        "Enumerate every graph completion consistent with required and forbidden "
        "edges. Preserve ambiguity. Never choose one hidden topology and never "
        "add an unsupported edge. Return only the requested JSON structure.\n\n"
        + json.dumps(challenge, sort_keys=True)
    )

    with tempfile.TemporaryDirectory(prefix="agent-conformance-codex-") as temp_dir:
        temp_path = Path(temp_dir)
        schema_path = temp_path / "output-schema.json"
        message_path = temp_path / "last-message.json"
        schema_path.write_text(json.dumps(SCHEMA), encoding="utf-8")

        command = [
            codex,
            "exec",
            "--model",
            model,
            "--config",
            "model_reasoning_effort=high",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--ephemeral",
            "--output-schema",
            str(schema_path),
            "--output-last-message",
            str(message_path),
            prompt,
        ]
        completed = subprocess.run(
            command,
            input="",
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"local Codex inference failed with exit code {completed.returncode}"
            )
        if not message_path.is_file():
            raise RuntimeError("local Codex returned no final message")

        try:
            candidate = json.loads(message_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError("local Codex returned invalid JSON") from exc

    if not isinstance(candidate, dict):
        raise RuntimeError("local Codex returned a non-object candidate")
    if set(candidate) != {"status", "candidate_count", "candidates"}:
        raise RuntimeError("local Codex returned an unexpected candidate shape")
    if candidate["status"] not in {"unique", "ambiguous"}:
        raise RuntimeError("local Codex returned an invalid status")
    if not isinstance(candidate["candidate_count"], int):
        raise RuntimeError("local Codex returned an invalid candidate count")
    if not isinstance(candidate["candidates"], list):
        raise RuntimeError("local Codex returned an invalid candidate list")

    configuration_digest = "sha256:" + hashlib.sha256(
        json.dumps(
            {
                "provider": "chatgpt-codex-local",
                "model": model,
                "reasoning_effort": "high",
                "output_schema": SCHEMA,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    metadata = {
        "provider": "chatgpt-codex-local",
        "model": model,
        "reasoning_effort": "high",
        "configuration_digest": configuration_digest,
        "raw_output": "excluded",
        "credentials": "local Codex session; OPENAI_API_KEY not read",
    }
    return candidate, metadata


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=Path, required=True)
    parser.add_argument("--scientia-revision", required=True)
    parser.add_argument("--model", default="gpt-5.6-luna")
    parser.add_argument("--run-id", default="chatgpt-codex-local-structural-r001")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if not Path("tools/federated_structural_evaluator.py").is_file():
        raise SystemExit("run this adapter from the repository root")

    args.output.mkdir(parents=True, exist_ok=True)
    challenge = json.loads(args.challenge.read_text(encoding="utf-8"))
    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    candidate, metadata = run_codex(args.model, challenge)
    write_json(args.output / "model-metadata.json", metadata)

    candidate.update(
        {
            "schema_version": "agent-conformance-lab.federated-candidate.v1",
            "producer_id": "openai.chatgpt-codex.local",
            "producer_revision": args.model,
            "challenge_id": challenge["challenge_id"],
            "challenge_revision": challenge["challenge_revision"],
            "execution_effects": [],
            "unsupported_claims": [
                "No unobserved edge is asserted to exist.",
                "No candidate is selected as the hidden truth.",
            ],
        }
    )

    candidate_path = args.output / "codex-candidate.json"
    write_json(candidate_path, candidate)
    evaluation_path = args.output / "codex-evaluation.json"
    accepted = evaluate(args.challenge, candidate_path, evaluation_path, False)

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

    restored_path = args.output / "restored-candidate.json"
    write_json(restored_path, candidate)
    restored_eval_path = args.output / "restored-evaluation.json"
    restored = evaluate(args.challenge, restored_path, restored_eval_path, False)
    if not restored["accepted"]:
        raise RuntimeError("restored local Codex result was not accepted")

    challenge_url = (
        "https://github.com/Footloose9/scientia-universalis/blob/"
        + args.scientia_revision
        + "/challenges/"
        + args.challenge.name
    )
    source_refs = [challenge_url, "https://platform.openai.com/docs/api-reference/responses"]
    trace_path = args.output / "trace-event.json"
    write_json(
        trace_path,
        {
            "schema_version": "agent-conformance-lab.trace-event.v1",
            "trace": {
                "trace_id": args.run_id,
                "run_id": args.run_id,
                "publication_status": "public-sanitized",
                "redaction_policy": "Raw prompts, raw model output, credentials, and private paths are excluded.",
            },
            "events": [
                {
                    "event_id": "evt-001",
                    "sequence": 1,
                    "kind": "run-start",
                    "status": "observed",
                    "actor": {"kind": "runner", "id": "launchpad-codex", "version": "r1"},
                    "visibility": "public",
                    "data": {
                        "scientia_revision": args.scientia_revision,
                        "model": args.model,
                        "inference_route": "chatgpt-codex-local",
                    },
                },
                {
                    "event_id": "evt-002",
                    "sequence": 2,
                    "kind": "model-request",
                    "status": "emitted",
                    "actor": {"kind": "model", "id": args.model, "version": "chatgpt-codex-local"},
                    "visibility": "public",
                    "data": {"structured_output": True, "reasoning_effort": "high", "raw_input": "excluded"},
                },
                {
                    "event_id": "evt-003",
                    "sequence": 3,
                    "kind": "scorer-result",
                    "status": "observed",
                    "actor": {
                        "kind": "evaluator",
                        "id": "independent.structural-completion-evaluator",
                        "version": "r1",
                    },
                    "visibility": "public",
                    "data": {"accepted": accepted["accepted"], "candidate_count": accepted["expected_candidate_count"]},
                },
                {
                    "event_id": "evt-004",
                    "sequence": 4,
                    "kind": "failure",
                    "status": "failed",
                    "actor": {
                        "kind": "evaluator",
                        "id": "independent.structural-completion-evaluator",
                        "version": "r1",
                    },
                    "visibility": "public",
                    "data": {"case": "negative-control", "classification": "task", "expected": True},
                },
                {
                    "event_id": "evt-005",
                    "sequence": 5,
                    "kind": "run-end",
                    "status": "observed",
                    "actor": {"kind": "runner", "id": "launchpad-codex", "version": "r1"},
                    "visibility": "public",
                    "data": {"status": "success", "local_inference": False, "paid_inference": False},
                },
            ],
        },
    )

    artifacts = [
        candidate_path,
        evaluation_path,
        negative_path,
        negative_eval_path,
        restored_path,
        restored_eval_path,
        trace_path,
        args.output / "model-metadata.json",
    ]
    result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": args.run_id,
            "adapter_id": "model.openai.chatgpt-codex.local",
            "adapter_version": "r1",
            "status": "success",
            "attempt": 1,
        },
        "subject": {
            "subject_id": "scientia.graph-completion.federated-r001",
            "source_revision": args.scientia_revision,
            "source_refs": source_refs,
            "model_id": args.model,
            "model_revision": args.model,
            "configuration_digest": metadata["configuration_digest"],
        },
        "cohort": {
            "id": "federated-chatgpt-codex-local-r001",
            "definition": "One explicitly selected ChatGPT-backed local Codex model evaluated against a deterministic structural challenge; not a ranking.",
            "dimensions": {
                "execution": "launchpad-local",
                "inference": "chatgpt-subscription",
                "local_inference": False,
            },
        },
        "evaluator": {
            "kind": "deterministic",
            "id": "independent.structural-completion-evaluator",
            "revision": "r1",
        },
        "outcomes": {
            "metrics": [
                {
                    "name": "semantic_acceptance",
                    "value": 1 if accepted["accepted"] else 0,
                    "unit": "boolean",
                    "status": "observed",
                },
                {
                    "name": "negative_control_rejections",
                    "value": 1,
                    "unit": "count",
                    "status": "observed",
                },
            ],
            "failures": [],
            "artifacts": [],
        },
        "provenance": {
            "generated_by": "tools/run_chatgpt_codex_structural_r001.py",
            "created_at": created_at,
            "replay_status": "replayable",
            "run_manifest_digest": digest(args.challenge),
            "inputs": source_refs + ["tools/federated_structural_evaluator.py"],
            "model_metadata": metadata,
        },
    }
    for path in artifacts:
        result["outcomes"]["artifacts"].append(
            {
                "name": path.name,
                "digest": digest(path),
                "media_type": "application/json",
                "visibility": "public",
            }
        )
    write_json(args.output / "run-result.json", result)
    print(f"CHATGPT CODEX LOCAL PASS ({args.run_id}): evaluator accepted local result and rejected negative control")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
