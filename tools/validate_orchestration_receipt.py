#!/usr/bin/env python3
"""Independently validate a Public Integrity orchestration receipt."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

RECEIPT_SCHEMA = "public-integrity.orchestration-receipt.v1"
DIGEST_SCHEMA = "public-integrity.orchestration-digests.v1"
SHA256 = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_STAGES = {"census", "discovery", "reconciliation", "qualification"}
ALLOWED_STAGE_STATUS = {"complete", "incomplete", "missing"}


class ReceiptValidationError(ValueError):
    """Raised when a receipt or its digest manifest is not self-consistent."""


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ReceiptValidationError(f"missing JSON file: {path}") from exc
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReceiptValidationError(f"invalid JSON file: {path}: {exc}") from exc


def _fail(message: str) -> None:
    raise ReceiptValidationError(message)


def _validate_sha256(value: Any, label: str) -> None:
    if not isinstance(value, str) or not SHA256.fullmatch(value):
        _fail(f"{label} must be a lowercase 64-hex SHA-256 digest")


def _validate_file_records(
    *,
    stage: str,
    artifact_group: str | None,
    artifacts: dict[str, Any],
) -> list[dict[str, Any]]:
    status = artifacts.get("status")
    if status not in ALLOWED_STAGE_STATUS:
        _fail(f"{stage}: invalid artifact status {status!r}")

    files = artifacts.get("files")
    if not isinstance(files, list):
        _fail(f"{stage}: artifacts.files must be a list")

    total_bytes = 0
    records: list[dict[str, Any]] = []
    for index, record in enumerate(files):
        if not isinstance(record, dict):
            _fail(f"{stage}: digest record {index} must be an object")
        path = record.get("path")
        if not isinstance(path, str) or not path:
            _fail(f"{stage}: digest record {index} has no path")
        if Path(path).is_absolute() or ".." in Path(path).parts:
            _fail(f"{stage}: digest path must be relative: {path!r}")
        _validate_sha256(record.get("sha256"), f"{stage}/{path}")
        size = record.get("size_bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            _fail(f"{stage}/{path}: size_bytes must be a non-negative integer")
        if record.get("schema") is not None and not isinstance(record["schema"], str):
            _fail(f"{stage}/{path}: schema must be a string when present")
        total_bytes += size
        enriched = dict(record, stage=stage)
        if artifact_group is not None:
            enriched["artifact_group"] = artifact_group
        records.append(enriched)

    declared_count = artifacts.get("file_count")
    if declared_count is not None and declared_count != len(files):
        _fail(
            f"{stage}: file_count {declared_count!r} does not match "
            f"{len(files)} digest records"
        )
    declared_bytes = artifacts.get("total_bytes")
    if declared_bytes is not None and declared_bytes != total_bytes:
        _fail(
            f"{stage}: total_bytes {declared_bytes!r} does not match "
            f"{total_bytes}"
        )
    return records


def _validate_stage_artifacts(stage: str, artifacts: Any) -> list[dict[str, Any]]:
    if stage != "reconciliation":
        if not isinstance(artifacts, dict):
            _fail(f"{stage}: artifacts must be an object")
        return _validate_file_records(stage=stage, artifact_group=None, artifacts=artifacts)

    if not isinstance(artifacts, dict) or not artifacts:
        _fail("reconciliation: artifacts must contain at least one artifact group")
    records: list[dict[str, Any]] = []
    for group, group_artifacts in artifacts.items():
        if not isinstance(group, str) or not group:
            _fail("reconciliation: artifact group names must be non-empty strings")
        if not isinstance(group_artifacts, dict):
            _fail(f"reconciliation/{group}: artifacts must be an object")
        records.extend(
            _validate_file_records(
                stage=stage,
                artifact_group=group,
                artifacts=group_artifacts,
            )
        )
    return records


def _manifest_orchestrations(
    manifest: dict[str, Any],
    repository: str,
) -> set[tuple[str, str]]:
    if manifest.get("schema_version") != "public-integrity.federation-manifest.v1":
        _fail("federation manifest has an unexpected schema")
    active = manifest.get("active_repositories")
    if not isinstance(active, list):
        _fail("federation manifest active_repositories must be a list")
    active_repositories = {
        row.get("repository")
        for row in active
        if isinstance(row, dict) and isinstance(row.get("repository"), str)
    }
    if repository not in active_repositories:
        _fail(f"receipt repository is not active in the federation manifest: {repository}")

    policy = manifest.get("execution_policy")
    if not isinstance(policy, dict):
        _fail("federation manifest execution_policy must be an object")
    rows = policy.get("orchestrated_capabilities")
    if not isinstance(rows, list):
        _fail("federation manifest orchestrated_capabilities must be a list")

    declared: set[tuple[str, str]] = set()
    for row in rows:
        if not isinstance(row, dict):
            _fail("federation manifest orchestration records must be objects")
        row_repository = row.get("repository")
        capability = row.get("capability")
        if row.get("receipt_schema") != RECEIPT_SCHEMA:
            _fail(
                f"{row_repository}/{capability}: orchestration receipt schema "
                "does not match the verifier"
            )
        if row.get("status") != "enabled":
            _fail(f"{row_repository}/{capability}: orchestration is not enabled")
        if row_repository == repository:
            if not isinstance(capability, str) or not capability:
                _fail("federation manifest orchestration capability is required")
            declared.add((row_repository, capability))

    if not declared:
        _fail(f"federation manifest declares no orchestration for {repository}")

    adapters = manifest.get("execution_adapters")
    if not isinstance(adapters, list):
        _fail("federation manifest execution_adapters must be a list")
    adapter_keys = {
        (row.get("producer"), row.get("capability"))
        for row in adapters
        if isinstance(row, dict)
    }
    overlap = declared & adapter_keys
    if overlap:
        _fail(
            "capability cannot be both orchestrated and adapted: "
            + ", ".join(f"{repo}/{cap}" for repo, cap in sorted(overlap))
        )
    return declared


def validate_receipt(
    receipt: dict[str, Any],
    digests: dict[str, Any],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    if receipt.get("schema") != RECEIPT_SCHEMA:
        _fail("receipt has an unexpected schema")
    if digests.get("schema") != DIGEST_SCHEMA:
        _fail("digest manifest has an unexpected schema")
    if digests.get("receipt_schema") != RECEIPT_SCHEMA:
        _fail("digest manifest receipt_schema does not match the receipt schema")

    repository = receipt.get("repository")
    if not isinstance(repository, str) or not repository:
        _fail("receipt repository is required")
    declared_orchestrations = _manifest_orchestrations(manifest, repository)

    scope = receipt.get("orchestration_scope")
    if not isinstance(scope, list) or not scope or not all(
        isinstance(value, str) and value for value in scope
    ):
        _fail("receipt orchestration_scope must be a non-empty list of strings")
    scope_set = set(scope)
    missing_orchestrations = {
        capability for _, capability in declared_orchestrations
    } - scope_set
    if missing_orchestrations:
        _fail(
            "receipt orchestration_scope omits manifest declarations: "
            + ", ".join(sorted(missing_orchestrations))
        )

    stages = receipt.get("stages")
    if not isinstance(stages, dict):
        _fail("receipt stages must be an object")
    missing_stages = REQUIRED_STAGES - set(stages)
    if missing_stages:
        _fail("receipt is missing required stages: " + ", ".join(sorted(missing_stages)))

    expected_records: list[dict[str, Any]] = []
    for stage in sorted(REQUIRED_STAGES):
        expected_records.extend(
            _validate_stage_artifacts(stage, stages[stage].get("artifacts"))
            if isinstance(stages[stage], dict)
            else _fail(f"{stage}: stage must be an object")
        )

    digest_records = receipt.get("digests")
    if not isinstance(digest_records, list):
        _fail("receipt digests must be a list")
    if receipt.get("digest_count") != len(digest_records):
        _fail(
            f"receipt digest_count {receipt.get('digest_count')!r} does not match "
            f"{len(digest_records)} digest records"
        )

    paths: set[str] = set()
    for index, record in enumerate(digest_records):
        if not isinstance(record, dict):
            _fail(f"receipt digest record {index} must be an object")
        path = record.get("path")
        if not isinstance(path, str) or not path:
            _fail(f"receipt digest record {index} has no path")
        if path in paths:
            _fail(f"duplicate digest path: {path}")
        paths.add(path)
        _validate_sha256(record.get("sha256"), f"receipt/{path}")

    sort_key = lambda record: (
        record.get("stage", ""),
        record.get("path", ""),
        record.get("artifact_group", ""),
    )
    if sorted(digest_records, key=sort_key) != sorted(expected_records, key=sort_key):
        _fail("receipt digests do not match the stage artifact records")

    expected_digest_stages = {
        stage: stages[stage]["artifacts"] for stage in REQUIRED_STAGES
    }
    if digests.get("stages") != expected_digest_stages:
        _fail("digest manifest stages do not match receipt artifacts")

    _validate_sha256(digests.get("receipt_sha256"), "digest manifest receipt_sha256")
    canonical = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")
    actual_hash = hashlib.sha256(canonical).hexdigest()
    if digests["receipt_sha256"] != actual_hash:
        _fail("digest manifest receipt_sha256 does not match the receipt")

    return {
        "schema": RECEIPT_SCHEMA,
        "repository": repository,
        "digest_count": len(digest_records),
        "stages": {
            stage: len(
                _validate_stage_artifacts(
                    stage,
                    stages[stage].get("artifacts"),
                )
            )
            for stage in sorted(REQUIRED_STAGES)
        },
        "manifest_orchestrations": sorted(
            f"{repo}/{capability}" for repo, capability in declared_orchestrations
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--digests", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args(argv)

    summary = validate_receipt(
        load_json(args.receipt),
        load_json(args.digests),
        load_json(args.manifest),
    )
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
