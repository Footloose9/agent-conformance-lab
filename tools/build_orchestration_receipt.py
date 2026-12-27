#!/usr/bin/env python3
"""Build a deterministic receipt for the multi-stage census/RaRa orchestration."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


RECEIPT_SCHEMA = "public-integrity.orchestration-receipt.v1"
DIGEST_SCHEMA = "public-integrity.orchestration-digests.v1"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _record(path: Path, relative: str) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError(f"symlink is not allowed in orchestration evidence: {path}")
    record: dict[str, Any] = {
        "path": relative,
        "sha256": _sha256(path),
        "size_bytes": path.stat().st_size,
    }
    if path.suffix == ".json":
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            value = None
        if isinstance(value, dict) and isinstance(value.get("schema"), str):
            record["schema"] = value["schema"]
    return record


def collect_tree(root: Path) -> dict[str, Any]:
    if not root.is_dir():
        return {"status": "missing", "files": [], "missing_root": str(root)}
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"symlink is not allowed in orchestration evidence: {path}")
        if path.is_file():
            files.append(_record(path, f"{root.name}/{path.relative_to(root).as_posix()}"))
    return {
        "status": "complete",
        "files": files,
        "file_count": len(files),
        "total_bytes": sum(item["size_bytes"] for item in files),
    }


def collect_named_files(paths: list[Path]) -> dict[str, Any]:
    files = []
    missing = []
    for path in paths:
        if path.is_file():
            files.append(_record(path, path.name))
        else:
            missing.append(str(path))
    return {
        "status": "complete" if not missing else "incomplete",
        "files": files,
        "missing": missing,
        "file_count": len(files),
        "total_bytes": sum(item["size_bytes"] for item in files),
    }


def build_receipt(
    *,
    repository: str,
    workflow: str,
    run_id: str,
    run_attempt: str,
    head_sha: str,
    event: str,
    needs: dict[str, Any],
    census_files: list[Path],
    discovery_root: Path,
    reconciliation_roots: list[Path],
    qualification_root: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    stages = {
        "census": {
            "mode": "workflow-orchestrated",
            "artifacts": collect_named_files(census_files),
        },
        "discovery": {
            "mode": "workflow-orchestrated",
            "artifacts": collect_tree(discovery_root),
        },
        "reconciliation": {
            "mode": "workflow-orchestrated",
            "artifacts": {
                root.name: collect_tree(root) for root in reconciliation_roots
            },
        },
        "qualification": {
            "mode": "workflow-orchestrated",
            "artifacts": collect_tree(qualification_root),
        },
    }
    all_files = []
    for stage_name, stage in stages.items():
        artifacts = stage["artifacts"]
        if stage_name == "reconciliation":
            for root_name, record in artifacts.items():
                all_files.extend(
                    dict(item, stage=stage_name, artifact_group=root_name)
                    for item in record.get("files", [])
                )
        else:
            all_files.extend(
                dict(item, stage=stage_name)
                for item in artifacts.get("files", [])
            )
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "authority": "Public Integrity",
        "repository": repository,
        "workflow": workflow,
        "orchestration_scope": [
            "integration-census",
            "rara-discovery",
            "rara-reconciliation",
            "rara-qualification",
        ],
        "workflow_run": {
            "run_id": str(run_id),
            "run_attempt": str(run_attempt),
            "event": event,
            "head_sha": head_sha,
        },
        "needs": needs,
        "stages": stages,
        "digest_count": len(all_files),
        "digests": sorted(all_files, key=lambda item: (item["stage"], item["path"])),
    }
    digest_manifest = {
        "schema": DIGEST_SCHEMA,
        "receipt_schema": RECEIPT_SCHEMA,
        "workflow_run": receipt["workflow_run"],
        "receipt_sha256": hashlib.sha256(
            (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")
        ).hexdigest(),
        "stages": {
            name: stage["artifacts"] for name, stage in stages.items()
        },
    }
    return receipt, digest_manifest


def write_outputs(receipt_path: Path, digest_path: Path, receipt: dict[str, Any], digests: dict[str, Any]) -> None:
    receipt_path.write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    digest_path.write_text(
        json.dumps(digests, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--digests-output", required=True, type=Path)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--workflow", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-attempt", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--event", required=True)
    parser.add_argument("--needs-json", required=True)
    parser.add_argument("--census-file", action="append", default=[])
    parser.add_argument("--discovery-root", required=True, type=Path)
    parser.add_argument("--reconciliation-root", action="append", default=[])
    parser.add_argument("--qualification-root", required=True, type=Path)
    args = parser.parse_args(argv)

    needs = json.loads(args.needs_json)
    receipt, digests = build_receipt(
        repository=args.repository,
        workflow=args.workflow,
        run_id=args.run_id,
        run_attempt=args.run_attempt,
        head_sha=args.head_sha,
        event=args.event,
        needs=needs,
        census_files=[Path(value) for value in args.census_file],
        discovery_root=args.discovery_root,
        reconciliation_roots=[Path(value) for value in args.reconciliation_root],
        qualification_root=args.qualification_root,
    )
    write_outputs(args.output, args.digests_output, receipt, digests)
    print(json.dumps({
        "schema": RECEIPT_SCHEMA,
        "digest_count": receipt["digest_count"],
        "receipt": str(args.output),
        "digests": str(args.digests_output),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
