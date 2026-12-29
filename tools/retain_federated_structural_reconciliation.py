#!/usr/bin/env python3
"""Retain a reconciled federation report by its exact content digest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


SCHEMA = "public-integrity.federated-structural-artifact-reconciliation.v1"


def report_digest(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def validate_report(report: dict[str, Any]) -> None:
    if report.get("schema_version") != SCHEMA:
        raise ValueError("unexpected reconciliation report schema")
    if report.get("status") != "reconciled":
        raise ValueError("only reconciled reports may be retained")
    if report.get("promotion_status") != "not-promoted":
        raise ValueError("retention cannot authorize promotion")
    summary = report.get("summary")
    if not isinstance(summary, dict) or summary.get("failed_count") != 0:
        raise ValueError("report contains reconciliation failures")
    if summary.get("entry_count") != summary.get("reconciled_count"):
        raise ValueError("report entry counts are inconsistent")


def retain(report_path: Path, destination_root: Path) -> dict[str, Any]:
    raw = report_path.read_bytes()
    report = json.loads(raw)
    validate_report(report)
    digest = report_digest(raw)
    destination_root.mkdir(parents=True, exist_ok=True)
    target = destination_root / f"{digest.removeprefix('sha256:')}.json"
    state = "created"
    if target.exists():
        if target.read_bytes() != raw:
            raise ValueError("content-addressed retention collision")
        state = "reused"
    else:
        with tempfile.NamedTemporaryFile(
            dir=destination_root, delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            try:
                os.link(temporary, target)
            except FileExistsError:
                if target.read_bytes() != raw:
                    raise ValueError("concurrent retention collision")
                state = "reused"
        finally:
            temporary.unlink(missing_ok=True)
    return {
        "schema_version": "public-integrity.federated-structural-evidence-publication.v1",
        "status": state,
        "report_digest": digest,
        "report_path": str(target),
        "bytes": len(raw),
        "index_id": report["index_id"],
        "source_revision": report["source_revision"],
        "destination_revision": report["destination_revision"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--destination-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    result = retain(args.report, args.destination_root)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "FEDERATED RECONCILIATION RETENTION "
        f"{result['status'].upper()}: {result['report_digest']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
