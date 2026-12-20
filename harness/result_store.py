"""Append-only neutral result storage.

The store writes one self-identifying JSON record per line. It never truncates,
rewrites, scores, imports from a network, or silently drops non-success states.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterator, Mapping

from .adapter_contract import RunResult, RunStatus
from .provenance import Provenance, validate_provenance


class ResultStoreError(ValueError):
    """Raised when a result or evidence record cannot be safely stored."""


def _canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _record_id(payload: Mapping[str, Any]) -> str:
    digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _result_mapping(result: RunResult) -> dict[str, Any]:
    if not isinstance(result, RunResult):
        raise ResultStoreError("result must be a RunResult")
    if not isinstance(result.status, RunStatus):
        raise ResultStoreError("result status must be a RunStatus")

    return {
        "run_id": result.run_id,
        "adapter_id": result.adapter_id,
        "adapter_revision": result.adapter_revision,
        "status": result.status.value,
        "metrics": dict(result.metrics),
        "failures": [dict(item) for item in result.failures],
        "receipts": dict(result.receipts),
        "output_reference": result.output_reference,
    }


def _validated_record(record: Any, line_number: int) -> dict[str, Any]:
    if not isinstance(record, Mapping):
        raise ResultStoreError(f"line {line_number}: record must be an object")

    record_id = record.get("record_id")
    if not isinstance(record_id, str) or not record_id:
        raise ResultStoreError(f"line {line_number}: record_id is required")

    payload = {key: value for key, value in record.items() if key != "record_id"}
    if _record_id(payload) != record_id:
        raise ResultStoreError(f"line {line_number}: record_id does not match content")

    if payload.get("schema") != "agent-conformance-lab.result.v1":
        raise ResultStoreError(f"line {line_number}: unsupported record schema")

    provenance_errors = validate_provenance(payload.get("provenance"))
    if provenance_errors:
        raise ResultStoreError(
            f"line {line_number}: invalid provenance: {'; '.join(provenance_errors)}"
        )

    result = payload.get("result")
    if not isinstance(result, Mapping):
        raise ResultStoreError(f"line {line_number}: result must be an object")
    if result.get("status") not in {item.value for item in RunStatus}:
        raise ResultStoreError(f"line {line_number}: invalid result status")

    return dict(record)


class AppendOnlyResultStore:
    """Store neutral result records in an append-only JSONL file."""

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

        payload: dict[str, Any] = {
            "schema": "agent-conformance-lab.result.v1",
            "recorded_at": recorded_at,
            "result": _result_mapping(result),
            "provenance": dict(provenance_value),
        }

        try:
            line = _canonical_json(payload)
        except (TypeError, ValueError) as error:
            raise ResultStoreError(
                f"result record must be JSON-serializable: {type(error).__name__}"
            ) from error

        document = {"record_id": _record_id(payload), **payload}
        serialized = _canonical_json(document)

        if self.path.exists() and self.path.is_dir():
            raise ResultStoreError("result store path is a directory")
        if not self.path.parent.exists():
            raise ResultStoreError("result store parent directory does not exist")

        with self.path.open("a", encoding="utf-8", newline="") as handle:
            handle.write(serialized)
            handle.write("\n")
            handle.flush()

        return document["record_id"]

    def read(self) -> Iterator[dict[str, Any]]:
        """Yield verified records without changing the store."""
        if not self.path.exists():
            return
        if self.path.is_dir():
            raise ResultStoreError("result store path is a directory")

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
                yield _validated_record(record, line_number)
