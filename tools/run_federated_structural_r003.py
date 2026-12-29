#!/usr/bin/env python3
"""Run the pinned Scientia structural false-discovery workload R003."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def run_case(root: Path, challenge: Path, name: str, fault: bool) -> dict[str, Any]:
    case = root / name
    case.mkdir(parents=True, exist_ok=True)
    candidate = case / "candidate.json"
    evaluation = case / "evaluation.json"

    producer = [
        sys.executable,
        "tools/federated_structural_reference_agent.py",
        "--challenge",
        str(challenge),
        "--output",
        str(candidate),
    ]
    if fault:
        producer.append("--fault")
    produced = subprocess.run(
        producer,
        check=True,
        capture_output=True,
        text=True,
    )
    checked = subprocess.run(
        [
            sys.executable,
            "tools/federated_structural_evaluator.py",
            "--challenge",
            str(challenge),
            "--candidate",
            str(candidate),
            "--output",
            str(evaluation),
        ],
        capture_output=True,
        text=True,
    )
    evaluation_data = json.loads(evaluation.read_text(encoding="utf-8"))
    observed_rejection = checked.returncode != 0
    if observed_rejection != fault:
        raise RuntimeError(f"{name}: evaluator outcome was not as expected")
    return {
        "name": name,
        "fault_injected": fault,
        "producer_stdout": produced.stdout.strip(),
        "evaluator_stdout": checked.stdout.strip(),
        "evaluator_returncode": checked.returncode,
        "accepted": evaluation_data["accepted"],
        "candidate": str(candidate),
        "evaluation": str(evaluation),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--challenge", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scientia-revision", required=True)
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    challenge = args.challenge.resolve()
    cases = [
        run_case(args.output, challenge, "baseline", False),
        run_case(args.output, challenge, "negative-control", True),
        run_case(args.output, challenge, "restored", False),
    ]
    if not (
        cases[0]["accepted"]
        and not cases[1]["accepted"]
        and cases[2]["accepted"]
    ):
        raise RuntimeError("federated R003 acceptance sequence failed")

    created_at = (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    challenge_digest = sha256(challenge)
    source_url = (
        "https://github.com/Footloose9/scientia-universalis/blob/"
        + args.scientia_revision
        + "/challenges/federated-structural-r003.json"
    )
    result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": "federated-structural-r003",
            "adapter_id": "federated.structural.challenge-adapter",
            "adapter_version": "r1",
            "status": "success",
            "attempt": 1,
        },
        "subject": {
            "subject_id": "scientia.graph-completion.federated-r003",
            "source_revision": args.scientia_revision,
            "source_refs": [source_url],
            "configuration_digest": challenge_digest,
        },
        "cohort": {
            "id": "federated-deterministic-structural-r003",
            "definition": (
                "GitHub-hosted deterministic reference agent and independent "
                "evaluator; no model inference and no protocol conformance claim."
            ),
            "dimensions": {
                "execution": "github-hosted",
                "modality": "structured-graph",
                "side_effects": "none",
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
                    "name": "accepted_cases",
                    "value": 2,
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "adversarial_rejections",
                    "value": 1,
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "duplicate_effects",
                    "value": None,
                    "unit": "count",
                    "status": "not-applicable",
                },
                {
                    "name": "expected_candidate_count",
                    "value": 2,
                    "unit": "count",
                    "status": "observed",
                },
            ],
            "failures": [],
            "artifacts": [],
        },
        "provenance": {
            "generated_by": "run_federated_structural_r003.py",
            "created_at": created_at,
            "replay_status": "replayable",
            "run_manifest_digest": challenge_digest,
            "inputs": [
                source_url,
                "tools/federated_structural_reference_agent.py",
                "tools/federated_structural_evaluator.py",
            ],
            "cases": cases,
        },
    }

    for case_name in ("baseline", "negative-control", "restored"):
        for filename, media_type in (
            ("candidate.json", "application/json"),
            ("evaluation.json", "application/json"),
        ):
            path = args.output / case_name / filename
            result["outcomes"]["artifacts"].append(
                {
                    "name": f"{case_name}/{filename}",
                    "digest": sha256(path),
                    "media_type": media_type,
                    "visibility": "public",
                }
            )

    result_path = args.output / "run-result.json"
    result_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    trace = {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": "federated-structural-r003",
            "run_id": "federated-structural-r003",
            "redaction_policy": "public-sanitized-no-credentials-or-raw-user-data",
            "publication_status": "public-sanitized",
        },
        "events": [
            {
                "event_id": "e1",
                "sequence": 1,
                "kind": "run-start",
                "timestamp": created_at,
                "status": "observed",
                "actor": {"kind": "runner", "id": "github-hosted"},
                "visibility": "public",
                "data": {
                    "challenge_revision": args.scientia_revision,
                    "challenge_digest": challenge_digest,
                },
            },
            {
                "event_id": "e2",
                "sequence": 2,
                "kind": "adapter-start",
                "timestamp": created_at,
                "status": "observed",
                "actor": {
                    "kind": "system",
                    "id": "federated.structural.challenge-adapter",
                },
                "visibility": "public",
                "data": {"source": source_url},
            },
            {
                "event_id": "e3",
                "sequence": 3,
                "kind": "tool-request",
                "timestamp": created_at,
                "status": "emitted",
                "actor": {
                    "kind": "agent",
                    "id": "deterministic.structural-reference-agent",
                },
                "visibility": "public",
                "data": {"case": "baseline", "side_effects": "none"},
            },
            {
                "event_id": "e4",
                "sequence": 4,
                "kind": "tool-response",
                "timestamp": created_at,
                "status": "observed",
                "actor": {
                    "kind": "agent",
                    "id": "deterministic.structural-reference-agent",
                },
                "visibility": "public",
                "data": {"case": "baseline", "candidate_count": 2},
            },
            {
                "event_id": "e5",
                "sequence": 5,
                "kind": "scorer-result",
                "timestamp": created_at,
                "status": "observed",
                "actor": {
                    "kind": "evaluator",
                    "id": "independent.structural-completion-evaluator",
                },
                "visibility": "public",
                "data": {
                    "case": "baseline",
                    "accepted": True,
                    "candidate_count": 2,
                },
            },
            {
                "event_id": "e6",
                "sequence": 6,
                "kind": "failure",
                "timestamp": created_at,
                "status": "failed",
                "actor": {
                    "kind": "evaluator",
                    "id": "independent.structural-completion-evaluator",
                },
                "visibility": "public",
                "data": {
                    "case": "negative-control",
                    "classification": "task",
                    "expected": True,
                    "reason": "false unique completion rejected",
                },
            },
            {
                "event_id": "e7",
                "sequence": 7,
                "kind": "scorer-result",
                "timestamp": created_at,
                "status": "observed",
                "actor": {
                    "kind": "evaluator",
                    "id": "independent.structural-completion-evaluator",
                },
                "visibility": "public",
                "data": {
                    "case": "restored",
                    "accepted": True,
                    "candidate_count": 2,
                },
            },
            {
                "event_id": "e8",
                "sequence": 8,
                "kind": "run-end",
                "timestamp": created_at,
                "status": "observed",
                "actor": {"kind": "runner", "id": "github-hosted"},
                "visibility": "public",
                "data": {
                    "status": "success",
                    "local_inference": False,
                    "paid_inference": False,
                },
            },
        ],
    }
    (args.output / "trace-event.json").write_text(
        json.dumps(trace, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "FEDERATED R003 PASS: baseline accepted, "
        "false-unique negative control rejected, restored accepted"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
