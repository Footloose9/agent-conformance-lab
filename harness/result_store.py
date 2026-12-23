"""Append-only neutral result storage.

The store writes one self-identifying, hash-linked JSON record per line. It
never truncates, rewrites, scores, imports from a network, or silently drops
non-success states. Callers must use one writer per store across processes.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Any, Iterator, Mapping

from .adapter_contract import RunResult, RunStatus, validate_result, validate_result_mapping
from .metric_contract import serialize_metric_mapping
from .provenance import Provenance, find_secret_paths, validate_provenance


RESULT_SCHEMA = "agent-conformance-lab.result.v2"


class ResultStoreError(ValueError):
    """Raised when a result or evidence record cannot be safely stored."""


_LOCK_GUARD = threading.Lock()
_LOCKS: dict[Path, threading.Lock] = {}


def _lock_for(path: Path) -> threading.Lock:
    resolved = path.resolve()
    with _LOCK_GUARD:
        return _LOCKS.setdefault(resolved, threading.Lock())


def _canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _record_id(payload: Mapping[str, Any]) -> str:
    digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _result_mapping(result: RunResult) -> dict[str, Any]:
    errors = validate_result(result)
    if errors:
        raise ResultStoreError("; ".join(errors))

    return {
        "run_id": result.run_id,
        "adapter_id": result.adapter_id,
        "adapter_revision": result.adapter_revision,
        "status": result.status.value,
        "subject": dict(result.subject),
        "metrics": serialize_metric_mapping(result.metrics, allow_nonfinite_legacy=True),
        "failures": [dict(item) for item in result.failures],
        "receipts": dict(result.receipts),
        "output_reference": result.output_reference,
    }


def result_snapshot(result: RunResult) -> dict[str, Any]:
    """Return the canonical persisted result fields; exclude transient observation."""
    return _result_mapping(result)


def _validated_record(
    record: Any,
    line_number: int,
    expected_previous: str | None,
) -> dict[str, Any]:
    if not isinstance(record, Mapping):
        raise ResultStoreError(f"line {line_number}: record must be an object")

    record_id = record.get("record_id")
    if not isinstance(record_id, str) or not record_id:
        raise ResultStoreError(f"line {line_number}: record_id is required")

    payload = {key: value for key, value in record.items() if key != "record_id"}
    if _record_id(payload) != record_id:
        raise ResultStoreError(f"line {line_number}: record_id does not match content")

    if payload.get("previous_record_id") != expected_previous:
        raise ResultStoreError(f"line {line_number}: record chain does not match")

    if payload.get("schema") != RESULT_SCHEMA:
        raise ResultStoreError(f"line {line_number}: unsupported record schema")

    if not isinstance(payload.get("recorded_at"), str) or not payload["recorded_at"].strip():
        raise ResultStoreError(f"line {line_number}: recorded_at must be nonempty")

    provenance_errors = validate_provenance(payload.get("provenance"))
    if provenance_errors:
        raise ResultStoreError(
            f"line {line_number}: invalid provenance: {'; '.join(provenance_errors)}"
        )

    result = payload.get("result")
    result_errors = validate_result_mapping(result)
    if result_errors:
        raise ResultStoreError(
            f"line {line_number}: invalid result: {'; '.join(result_errors)}"
        )

    secret_paths = find_secret_paths(payload)
    if secret_paths:
        raise ResultStoreError(
            f"line {line_number}: credential-like fields are not permitted: "
            + ", ".join(secret_paths)
        )

    return dict(record)


class AppendOnlyResultStore:
    """Store neutral result records in an append-only, hash-linked JSONL file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(
        self,
        result: RunResult,
        provenance: Mapping[str, Any] | Provenance,
        *,
        recorded_at: str,
    ) -> str:
        if not isinstance(recorded_at, str) or not recorded_at.strip():
            raise ResultStoreError("recorded_at must be a nonempty string")

        provenance_value = (
            provenance.as_mapping() if isinstance(provenance, Provenance) else provenance
        )
        provenance_errors = validate_provenance(provenance_value)
        if provenance_errors:
            raise ResultStoreError("; ".join(provenance_errors))

        result_value = _result_mapping(result)

        if self.path.exists() and self.path.is_dir():
            raise ResultStoreError("result store path is a directory")
        if not self.path.parent.exists():
            raise ResultStoreError("result store parent directory does not exist")

        lock = _lock_for(self.path)
        with lock:
            existing = list(self.read()) if self.path.exists() else []
            previous_record_id = existing[-1]["record_id"] if existing else None
            payload: dict[str, Any] = {
                "schema": RESULT_SCHEMA,
                "recorded_at": recorded_at,
                "previous_record_id": previous_record_id,
                "result": result_value,
                "provenance": dict(provenance_value),
            }

            secret_paths = find_secret_paths(payload)
            if secret_paths:
                raise ResultStoreError(
                    "credential-like fields are not permitted: " + ", ".join(secret_paths)
                )

            try:
                document = {"record_id": _record_id(payload), **payload}
                serialized = _canonical_json(document)
            except (TypeError, ValueError) as error:
                raise ResultStoreError(
                    f"result record must be JSON-serializable: {type(error).__name__}"
                ) from error

            with self.path.open("a", encoding="utf-8", newline="") as handle:
                handle.write(serialized)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())

            return document["record_id"]

    def read(self) -> Iterator[dict[str, Any]]:
        """Yield verified records without changing the store."""
        if not self.path.exists():
            return
        if self.path.is_dir():
            raise ResultStoreError("result store path is a directory")

        expected_previous: str | None = None
        with self.path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    raise ResultStoreError(f"line {line_number}: blank records are invalid")
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ResultStoreError(
                        f"line {line_number}: invalid JSON"
                    ) from error
                verified = _validated_record(record, line_number, expected_previous)
                expected_previous = verified["record_id"]
                yield verified
