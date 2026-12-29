#!/usr/bin/env python3
"""Reconcile exact GitHub Actions artifacts against the federated R003 index."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from tools.validate_run_result import validate_result
    from tools.validate_trace_event import validate_trace
except ModuleNotFoundError:
    from validate_run_result import validate_result
    from validate_trace_event import validate_trace


def digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_digest(value: Any) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return "sha256:" + hashlib.sha256(data).hexdigest()


def parse_binding(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise ValueError("artifact binding must be ENTRY_ID=ZIP_PATH")
    entry_id, raw_path = value.split("=", 1)
    if not entry_id or not raw_path:
        raise ValueError("artifact binding contains an empty component")
    return entry_id, Path(raw_path)


def safe_member(name: str) -> bool:
    path = Path(name)
    return not path.is_absolute() and ".." not in path.parts


def extract_safe(archive: Path, destination: Path) -> list[str]:
    if not archive.is_file():
        raise ValueError(f"missing artifact archive: {archive}")
    destination.mkdir(parents=True, exist_ok=True)
    members = []
    with zipfile.ZipFile(archive) as handle:
        for member in handle.infolist():
            if not safe_member(member.filename):
                raise ValueError(f"unsafe artifact member: {member.filename}")
            if member.is_dir():
                continue
            target = destination / member.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(handle.read(member))
            members.append(member.filename)
    if not members:
        raise ValueError("artifact archive is empty")
    return sorted(members)


def find_unique(root: Path, name: str) -> Path:
    matches = sorted(path for path in root.rglob(name) if path.is_file())
    if len(matches) != 1:
        raise ValueError(f"expected one {name}, found {len(matches)}")
    return matches[0]


def metric_map(result: dict[str, Any]) -> dict[str, Any]:
    metrics = result.get("outcomes", {}).get("metrics")
    if not isinstance(metrics, list):
        raise ValueError("run-result metrics are missing")
    return {row["name"]: row["value"] for row in metrics}


def validate_entry(
    index: dict[str, Any],
    entry: dict[str, Any],
    archive: Path,
    output_root: Path,
) -> dict[str, Any]:
    artifact = entry.get("artifact")
    if not isinstance(artifact, dict):
        raise ValueError(f"{entry['entry_id']}: artifact binding is missing")
    if artifact.get("artifact_run_id") != entry["workflow"]["run_id"]:
        raise ValueError(f"{entry['entry_id']}: artifact/run binding mismatch")
    if digest(archive) != artifact.get("archive_digest"):
        raise ValueError(f"{entry['entry_id']}: artifact archive digest mismatch")

    extracted = output_root / entry["entry_id"].replace("/", "__")
    members = extract_safe(archive, extracted)
    run_result_path = find_unique(extracted, "run-result.json")
    trace_path = find_unique(extracted, "trace-event.json")
    validate_result(run_result_path)
    validate_trace(trace_path)
    result = json.loads(run_result_path.read_text(encoding="utf-8"))
    trace = json.loads(trace_path.read_text(encoding="utf-8"))

    source = index["source"]
    subject = result.get("subject", {})
    if subject.get("source_revision") != source["revision"]:
        raise ValueError(f"{entry['entry_id']}: source revision mismatch")
    if subject.get("configuration_digest") != source["corpus_digest"]:
        raise ValueError(f"{entry['entry_id']}: corpus digest mismatch")
    if result.get("run", {}).get("status") != "success":
        raise ValueError(f"{entry['entry_id']}: run result is not successful")
    if result.get("run", {}).get("run_id") != entry["entry_id"].replace(
        "scientia.graph-completion.federated-", "federated-structural-"
    ):
        raise ValueError(f"{entry['entry_id']}: run identity mismatch")
    if trace.get("trace", {}).get("run_id") != result["run"]["run_id"]:
        raise ValueError(f"{entry['entry_id']}: trace/run identity mismatch")
    events = trace.get("events")
    if not isinstance(events, list) or not events:
        raise ValueError(f"{entry['entry_id']}: trace events are missing")
    first_data = events[0].get("data", {})
    if first_data.get("corpus_revision") != source["revision"]:
        raise ValueError(f"{entry['entry_id']}: trace source revision mismatch")

    observed_metrics = metric_map(result)
    if observed_metrics != entry["metrics"]:
        raise ValueError(f"{entry['entry_id']}: observed metrics differ from index")
    member_digests = {
        name: digest(extracted / name) for name in members
    }
    return {
        "entry_id": entry["entry_id"],
        "artifact_id": artifact["artifact_id"],
        "artifact_name": artifact["artifact_name"],
        "artifact_run_id": artifact["artifact_run_id"],
        "archive_digest": artifact["archive_digest"],
        "members": members,
        "member_digests": member_digests,
        "run_result_digest": digest(run_result_path),
        "trace_digest": digest(trace_path),
        "status": "reconciled",
    }


def reconcile(index_path: Path, bindings: list[str], output: Path) -> dict[str, Any]:
    index_raw = index_path.read_bytes()
    index = json.loads(index_raw)
    if index.get("schema_version") != (
        "public-integrity.federated-structural-evidence-index.v1"
    ):
        raise ValueError("unexpected evidence index schema")
    entries = index.get("entries")
    if not isinstance(entries, list):
        raise ValueError("evidence index entries are missing")
    by_id = {entry.get("entry_id"): entry for entry in entries}
    parsed = dict(parse_binding(value) for value in bindings)
    expected = set(by_id)
    if set(parsed) != expected:
        raise ValueError("artifact binding coverage differs from index entries")

    with tempfile.TemporaryDirectory() as directory:
        rows = [
            validate_entry(index, by_id[entry_id], parsed[entry_id], Path(directory))
            for entry_id in sorted(expected)
        ]

    report = {
        "schema_version": (
            "public-integrity.federated-structural-artifact-reconciliation.v1"
        ),
        "status": "reconciled",
        "promotion_status": "not-promoted",
        "index_id": index["index_id"],
        "index_file_digest": "sha256:" + hashlib.sha256(index_raw).hexdigest(),
        "source_revision": index["source"]["revision"],
        "destination_revision": index["destination"]["integrated_revision"],
        "reconciled_at": (
            datetime.now(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        ),
        "entries": rows,
        "summary": {
            "entry_count": len(rows),
            "reconciled_count": len(rows),
            "failed_count": 0,
        },
        "limits": [
            "Artifact reconciliation verifies published evidence bytes and typed invariants.",
            "It does not authorize promotion, scientific uniqueness, or repository mutation.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--artifact", action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = reconcile(args.index, args.artifact, args.output)
    print(
        "FEDERATED ARTIFACT RECONCILIATION PASS: "
        f"{report['summary']['reconciled_count']} entries reconciled"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
