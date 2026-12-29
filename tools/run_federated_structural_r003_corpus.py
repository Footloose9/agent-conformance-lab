#!/usr/bin/env python3
"""Run the pinned Scientia structural false-discovery corpus R003."""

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


def materialize_case(
    corpus: dict[str, Any], case: dict[str, Any], path: Path
) -> dict[str, Any]:
    semantics = case["semantics"]
    challenge = {
        "schema_version": "scientia-universalis.structural-challenge.v1",
        "challenge_id": (
            corpus["corpus_id"] + ":" + case["case_id"]
        ),
        "challenge_revision": case["challenge_revision"],
        "title": corpus["title"],
        "semantics": {
            "node_count": semantics["node_count"],
            "required_edges": semantics["required_edges"],
            "forbidden_edges": semantics["forbidden_edges"],
        },
        "limits": case["limits"],
    }
    path.write_text(
        json.dumps(challenge, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return challenge


def run_case(
    root: Path,
    challenge: dict[str, Any],
    challenge_path: Path,
    name: str,
    fault: bool,
    expected_count: int,
) -> dict[str, Any]:
    case = root / name
    case.mkdir(parents=True, exist_ok=True)
    candidate = case / "candidate.json"
    evaluation = case / "evaluation.json"

    producer = [
        sys.executable,
        "tools/federated_structural_reference_agent.py",
        "--challenge",
        str(challenge_path),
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
            str(challenge_path),
            "--candidate",
            str(candidate),
            "--output",
            str(evaluation),
        ],
        capture_output=True,
        text=True,
    )
    evaluation_data = json.loads(evaluation.read_text(encoding="utf-8"))
    if evaluation_data.get("expected_candidate_count") != expected_count:
        raise RuntimeError(f"{name}: evaluator count disagrees with corpus")
    if evaluation_data.get("expected_status") != "ambiguous":
        raise RuntimeError(f"{name}: evaluator status disagrees with corpus")
    observed_rejection = checked.returncode != 0
    if observed_rejection != fault:
        raise RuntimeError(f"{name}: evaluator outcome was not as expected")
    return {
        "name": name,
        "case_id": challenge["challenge_id"],
        "fault_injected": fault,
        "producer_stdout": produced.stdout.strip(),
        "evaluator_stdout": checked.stdout.strip(),
        "evaluator_returncode": checked.returncode,
        "accepted": evaluation_data["accepted"],
        "expected_candidate_count": expected_count,
        "candidate": str(candidate),
        "evaluation": str(evaluation),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scientia-revision", required=True)
    args = parser.parse_args()

    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    cases = corpus.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("corpus must contain a non-empty cases array")

    args.output.mkdir(parents=True, exist_ok=True)
    challenge_dir = args.output / "_challenges"
    challenge_dir.mkdir(parents=True, exist_ok=True)
    case_results: list[dict[str, Any]] = []
    for index, corpus_case in enumerate(cases, start=1):
        challenge_path = challenge_dir / f"case-{index}.json"
        challenge = materialize_case(corpus, corpus_case, challenge_path)
        expected_count = corpus_case["semantics"]["expected_candidate_count"]
        case_id = corpus_case["case_id"]
        for label, fault in (
            ("baseline", False),
            ("negative-control", True),
            ("restored", False),
        ):
            case_results.append(
                run_case(
                    args.output,
                    challenge,
                    challenge_path,
                    f"{case_id}/{label}",
                    fault,
                    expected_count,
                )
            )

    accepted = sum(1 for row in case_results if row["accepted"])
    rejected = sum(1 for row in case_results if not row["accepted"])
    expected_accepted = len(cases) * 2
    expected_rejected = len(cases)
    if accepted != expected_accepted or rejected != expected_rejected:
        raise RuntimeError("R003 corpus acceptance sequence failed")

    created_at = (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    corpus_digest = sha256(args.corpus)
    source_url = (
        "https://github.com/Footloose9/scientia-universalis/blob/"
        + args.scientia_revision
        + "/challenges/federated-structural-r003-corpus.json"
    )
    counts = [
        row["expected_candidate_count"]
        for row in case_results
        if row["name"].endswith("/baseline")
    ]
    result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": "federated-structural-r003-corpus",
            "adapter_id": "federated.structural.challenge-corpus-adapter",
            "adapter_version": "r1",
            "status": "success",
            "attempt": 1,
        },
        "subject": {
            "subject_id": corpus["corpus_id"],
            "source_revision": args.scientia_revision,
            "source_refs": [source_url],
            "configuration_digest": corpus_digest,
        },
        "cohort": {
            "id": "federated-deterministic-structural-r003-corpus",
            "definition": (
                "GitHub-hosted deterministic reference agent and independent "
                "evaluator over a pinned synthetic challenge corpus; no model "
                "inference and no protocol conformance claim."
            ),
            "dimensions": {
                "execution": "github-hosted",
                "modality": "structured-graph-corpus",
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
                    "name": "corpus_cases",
                    "value": len(cases),
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "accepted_cases",
                    "value": accepted,
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "adversarial_rejections",
                    "value": rejected,
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "minimum_completion_count",
                    "value": min(counts),
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "maximum_completion_count",
                    "value": max(counts),
                    "unit": "count",
                    "status": "observed",
                },
            ],
            "failures": [],
            "artifacts": [],
        },
        "provenance": {
            "generated_by": "run_federated_structural_r003_corpus.py",
            "created_at": created_at,
            "replay_status": "replayable",
            "run_manifest_digest": corpus_digest,
            "inputs": [
                source_url,
                "tools/federated_structural_reference_agent.py",
                "tools/federated_structural_evaluator.py",
            ],
            "cases": case_results,
        },
    }

    for row in case_results:
        for filename, media_type in (
            ("candidate.json", "application/json"),
            ("evaluation.json", "application/json"),
        ):
            path = Path(row[filename[:-5]])
            result["outcomes"]["artifacts"].append(
                {
                    "name": f"{row['name']}/{filename}",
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

    events = [
        {
            "event_id": "e1",
            "sequence": 1,
            "kind": "run-start",
            "timestamp": created_at,
            "status": "observed",
            "actor": {"kind": "runner", "id": "github-hosted"},
            "visibility": "public",
            "data": {
                "corpus_revision": args.scientia_revision,
                "corpus_digest": corpus_digest,
                "corpus_cases": len(cases),
            },
        }
    ]
    sequence = 2
    for row in case_results:
        events.append(
            {
                "event_id": f"e{sequence}",
                "sequence": sequence,
                "kind": "scorer-result",
                "timestamp": created_at,
                "status": "failed" if row["fault_injected"] else "observed",
                "actor": {
                    "kind": "evaluator",
                    "id": "independent.structural-completion-evaluator",
                },
                "visibility": "public",
                "data": {
                    "case": row["name"],
                    "accepted": row["accepted"],
                    "expected_candidate_count": row[
                        "expected_candidate_count"
                    ],
                    "fault_injected": row["fault_injected"],
                },
            }
        )
        sequence += 1
    events.append(
        {
            "event_id": f"e{sequence}",
            "sequence": sequence,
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
        }
    )
    trace = {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": "federated-structural-r003-corpus",
            "run_id": "federated-structural-r003-corpus",
            "redaction_policy": "public-sanitized-no-credentials-or-raw-user-data",
            "publication_status": "public-sanitized",
        },
        "events": events,
    }
    (args.output / "trace-event.json").write_text(
        json.dumps(trace, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "FEDERATED R003 CORPUS PASS: "
        f"{len(cases)} cases, {accepted} accepted, {rejected} rejected"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
