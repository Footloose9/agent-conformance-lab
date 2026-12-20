#!/usr/bin/env python3
"""Run the offline synthetic adapter and emit normalized evidence artifacts."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


SOURCE_REF = "https://github.com/Footloose9/agent-conformance-lab"


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--run-id", default="synthetic-run-0001")
    parser.add_argument("--created-at", default="1970-01-01T00:00:00Z")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    normalized = json.dumps(
        {"fixture": "agent-conformance-lab.synthetic-v1", "cases_passed": 1},
        sort_keys=True,
    ).encode("utf-8")
    normalized_path = args.output_dir / "normalized-result.json"
    normalized_path.write_bytes(normalized)
    normalized_digest = digest(normalized)

    run_result = {
        "schema_version": "agent-conformance-lab.run-result.v1",
        "run": {
            "run_id": args.run_id,
            "adapter_id": "example.synthetic-adapter",
            "adapter_version": "0.1.0",
            "status": "success",
            "started_at": args.created_at,
            "finished_at": args.created_at,
            "attempt": 1,
        },
        "subject": {
            "subject_id": "agent-conformance-lab.synthetic-v1",
            "source_revision": "manifest-r1",
            "source_refs": [SOURCE_REF],
            "model_id": "synthetic-fixture",
            "model_revision": "fixture-r1",
            "configuration_digest": "sha256:synthetic-configuration",
        },
        "cohort": {
            "id": "synthetic-offline-fixtures-v1",
            "definition": "Offline synthetic fixtures only; not comparable to real-model runs.",
            "dimensions": {"execution": "offline", "modality": "structured-task"},
        },
        "evaluator": {
            "kind": "deterministic",
            "id": "example-fixture-evaluator",
            "revision": "r1",
        },
        "outcomes": {
            "metrics": [
                {
                    "name": "fixture_cases_passed",
                    "value": 1,
                    "unit": "count",
                    "status": "observed",
                }
            ],
            "failures": [],
            "artifacts": [
                {
                    "name": "normalized-result.json",
                    "digest": normalized_digest,
                    "media_type": "application/json",
                    "visibility": "public",
                }
            ],
        },
        "provenance": {
            "generated_by": "example.synthetic-adapter",
            "created_at": args.created_at,
            "replay_status": "replayable",
            "run_manifest_digest": "sha256:synthetic-run-manifest",
            "inputs": ["benchmarks/synthetic-v1/manifest.json"],
        },
    }

    trace = {
        "schema_version": "agent-conformance-lab.trace-event.v1",
        "trace": {
            "trace_id": f"trace-{args.run_id}",
            "run_id": args.run_id,
            "publication_status": "public-sanitized",
            "redaction_policy": "No credentials, raw private content, or sensitive tool arguments.",
        },
        "events": [
            {
                "event_id": "evt-001",
                "sequence": 1,
                "kind": "run-start",
                "timestamp": args.created_at,
                "status": "emitted",
                "actor": {"kind": "runner", "id": "example.synthetic-adapter", "version": "0.1.0"},
                "visibility": "public",
                "data": {"adapter_id": "example.synthetic-adapter"},
            },
            {
                "event_id": "evt-002",
                "sequence": 2,
                "kind": "adapter-start",
                "timestamp": args.created_at,
                "status": "observed",
                "actor": {"kind": "agent", "id": "example.synthetic-adapter", "version": "0.1.0"},
                "visibility": "public",
                "parent_event_id": "evt-001",
                "data": {"subject_id": "agent-conformance-lab.synthetic-v1"},
            },
            {
                "event_id": "evt-003",
                "sequence": 3,
                "kind": "scorer-result",
                "timestamp": args.created_at,
                "status": "observed",
                "actor": {"kind": "evaluator", "id": "example-fixture-evaluator", "version": "r1"},
                "visibility": "public",
                "parent_event_id": "evt-002",
                "data": {"metric_name": "fixture_cases_passed", "value": 1},
            },
            {
                "event_id": "evt-004",
                "sequence": 4,
                "kind": "run-end",
                "timestamp": args.created_at,
                "status": "emitted",
                "actor": {"kind": "runner", "id": "example.synthetic-adapter", "version": "0.1.0"},
                "visibility": "public",
                "parent_event_id": "evt-003",
                "data": {"outcome": "success", "artifact_digest": normalized_digest},
            },
        ],
    }

    write_json(args.output_dir / "run-result.json", run_result)
    write_json(args.output_dir / "trace-event.json", trace)
    print(f"SYNTHETIC ADAPTER COMPLETE: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
