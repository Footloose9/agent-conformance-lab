#!/usr/bin/env python3
"""Run independent negative controls for the Scientia structural R003 corpus."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


FAULTS = (
    "candidate-truncation",
    "status-lie",
    "count-lie",
    "identity-lie",
    "revision-lie",
    "duplicate-edge",
)


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def materialize_case(
    corpus: dict[str, Any], case: dict[str, Any], path: Path
) -> dict[str, Any]:
    semantics = case["semantics"]
    challenge = {
        "schema_version": "scientia-universalis.structural-challenge.v1",
        "challenge_id": corpus["corpus_id"] + ":" + case["case_id"],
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


def evaluate(
    challenge_path: Path, candidate_path: Path, evaluation_path: Path
) -> tuple[int, dict[str, Any], str]:
    completed = subprocess.run(
        [
            sys.executable,
            "tools/federated_structural_evaluator.py",
            "--challenge",
            str(challenge_path),
            "--candidate",
            str(candidate_path),
            "--output",
            str(evaluation_path),
        ],
        capture_output=True,
        text=True,
    )
    data = json.loads(evaluation_path.read_text(encoding="utf-8"))
    return completed.returncode, data, completed.stdout.strip()


def mutate(candidate: dict[str, Any], fault: str) -> dict[str, Any]:
    result = copy.deepcopy(candidate)
    if fault == "candidate-truncation":
        result["candidates"] = result["candidates"][:1]
        result["candidate_count"] = 1
        result["status"] = "unique"
    elif fault == "status-lie":
        result["status"] = "unique"
    elif fault == "count-lie":
        result["candidate_count"] = result["candidate_count"] - 1
    elif fault == "identity-lie":
        result["challenge_id"] = "tampered:" + result["challenge_id"]
    elif fault == "revision-lie":
        result["challenge_revision"] = "tampered-revision"
    elif fault == "duplicate-edge":
        result["candidates"][0].append(list(result["candidates"][0][0]))
    else:
        raise ValueError(f"unknown fault class: {fault}")
    return result


def artifact(result: dict[str, Any], path: Path, media_type: str) -> dict[str, Any]:
    return {
        "name": result["name"] + "/" + path.name,
        "digest": sha256(path),
        "media_type": media_type,
        "visibility": "public",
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
    rows: list[dict[str, Any]] = []

    for index, corpus_case in enumerate(cases, start=1):
        challenge_path = challenge_dir / f"case-{index}.json"
        challenge = materialize_case(corpus, corpus_case, challenge_path)
        case_id = corpus_case["case_id"]
        expected_count = corpus_case["semantics"]["expected_candidate_count"]
        baseline_dir = args.output / case_id / "baseline"
        baseline_dir.mkdir(parents=True, exist_ok=True)
        baseline_candidate = baseline_dir / "candidate.json"
        baseline_eval = baseline_dir / "evaluation.json"
        subprocess.run(
            [
                sys.executable,
                "tools/federated_structural_reference_agent.py",
                "--challenge",
                str(challenge_path),
                "--output",
                str(baseline_candidate),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        baseline_code, baseline_data, baseline_stdout = evaluate(
            challenge_path, baseline_candidate, baseline_eval
        )
        if baseline_code != 0 or not baseline_data["accepted"]:
            raise RuntimeError(f"{case_id}: baseline was rejected")
        if baseline_data["expected_candidate_count"] != expected_count:
            raise RuntimeError(f"{case_id}: baseline count disagrees with corpus")
        rows.append(
            {
                "name": f"{case_id}/baseline",
                "case_id": challenge["challenge_id"],
                "fault_class": None,
                "fault_injected": False,
                "accepted": True,
                "evaluator_returncode": baseline_code,
                "evaluator_stdout": baseline_stdout,
                "reasons": baseline_data["reasons"],
                "candidate_path": str(baseline_candidate),
                "evaluation_path": str(baseline_eval),
            }
        )
        baseline = json.loads(baseline_candidate.read_text(encoding="utf-8"))
        for fault in FAULTS:
            fault_dir = args.output / case_id / fault
            fault_dir.mkdir(parents=True, exist_ok=True)
            candidate_path = fault_dir / "candidate.json"
            evaluation_path = fault_dir / "evaluation.json"
            candidate_path.write_text(
                json.dumps(mutate(baseline, fault), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            code, evaluation_data, stdout = evaluate(
                challenge_path, candidate_path, evaluation_path
            )
            if code == 0 or evaluation_data["accepted"]:
                raise RuntimeError(f"{case_id}/{fault}: fault was accepted")
            rows.append(
                {
                    "name": f"{case_id}/{fault}",
                    "case_id": challenge["challenge_id"],
                    "fault_class": fault,
                    "fault_injected": True,
                    "accepted": False,
                    "evaluator_returncode": code,
                    "evaluator_stdout": stdout,
                    "reasons": evaluation_data["reasons"],
                    "candidate_path": str(candidate_path),
                    "evaluation_path": str(evaluation_path),
                }
            )

    baseline_count = sum(not row["fault_injected"] for row in rows)
    fault_count = sum(row["fault_injected"] for row in rows)
    rejected_faults = sum(
        row["fault_injected"] and not row["accepted"] for row in rows
    )
    if (
        baseline_count != len(cases)
        or fault_count != len(cases) * len(FAULTS)
        or rejected_faults != fault_count
    ):
        raise RuntimeError("R003 negative-control matrix did not fail closed")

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
    result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": "federated-structural-r003-negative-matrix",
            "adapter_id": "federated.structural.negative-control-matrix",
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
            "id": "federated-deterministic-structural-r003-negative-matrix",
            "definition": (
                "GitHub-hosted deterministic reference agent and independent "
                "evaluator over a pinned synthetic challenge corpus with "
                "independent evaluator fault classes; no model inference and "
                "no protocol conformance claim."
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
                    "name": "independent_fault_classes",
                    "value": len(FAULTS),
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "baseline_acceptances",
                    "value": baseline_count,
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "fault_variants",
                    "value": fault_count,
                    "unit": "count",
                    "status": "observed",
                },
                {
                    "name": "fault_rejections",
                    "value": rejected_faults,
                    "unit": "count",
                    "status": "observed",
                },
            ],
            "failures": [],
            "artifacts": [],
        },
        "provenance": {
            "generated_by": "run_federated_structural_r003_negative_matrix.py",
            "created_at": created_at,
            "replay_status": "replayable",
            "run_manifest_digest": corpus_digest,
            "inputs": [
                source_url,
                "tools/federated_structural_reference_agent.py",
                "tools/federated_structural_evaluator.py",
            ],
            "fault_classes": list(FAULTS),
            "cases": rows,
        },
    }
    for row in rows:
        result["outcomes"]["artifacts"].append(
            artifact(result=row, path=Path(row["candidate_path"]), media_type="application/json")
        )
        result["outcomes"]["artifacts"].append(
            artifact(result=row, path=Path(row["evaluation_path"]), media_type="application/json")
        )

    result_path = args.output / "run-result.json"
    result_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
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
                "fault_classes": list(FAULTS),
            },
        }
    ]
    sequence = 2
    for row in rows:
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
                    "fault_class": row["fault_class"],
                    "reasons": row["reasons"],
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
            "trace_id": "federated-structural-r003-negative-matrix",
            "run_id": "federated-structural-r003-negative-matrix",
            "redaction_policy": "public-sanitized-no-credentials-or-raw-user-data",
            "publication_status": "public-sanitized",
        },
        "events": events,
    }
    (args.output / "trace-event.json").write_text(
        json.dumps(trace, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        "FEDERATED R003 NEGATIVE MATRIX PASS: "
        f"{len(cases)} cases, {len(FAULTS)} fault classes, "
        f"{baseline_count} accepted baselines, {rejected_faults} rejected faults"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
