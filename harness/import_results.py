"""Import explicitly declared local result records.

The importer reads a local JSON document only. It never retrieves a source URL,
contacts an adapter, resolves a model, or invents provenance.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from .adapter_contract import RunResult, RunStatus, validate_result
from .provenance import Provenance, validate_provenance
from .result_store import AppendOnlyResultStore, ResultStoreError


class ResultImportError(ResultStoreError):
    """Raised when a local import payload is incomplete or invalid."""


def _as_result(value: Any) -> RunResult:
    if not isinstance(value, Mapping):
        raise ResultImportError("result must be an object")

    required = ("run_id", "adapter_id", "adapter_revision", "status")
    missing = [
        field
        for field in required
        if not isinstance(value.get(field), str) or not value[field].strip()
    ]
    if missing:
        raise ResultImportError("result fields must be nonempty strings: " + ", ".join(missing))

    try:
        status = RunStatus(value["status"])
    except ValueError as error:
        raise ResultImportError(f"unsupported result status: {value['status']}") from error

    subject = value.get("subject", {})
    metrics = value.get("metrics", {})
    failures = value.get("failures", [])
    receipts = value.get("receipts", {})
    if not isinstance(subject, Mapping):
        raise ResultImportError("result subject must be an object")
    if not isinstance(metrics, Mapping):
        raise ResultImportError("result metrics must be an object")
    if not isinstance(failures, list) or any(not isinstance(item, Mapping) for item in failures):
        raise ResultImportError("result failures must be an array of objects")
    if not isinstance(receipts, Mapping):
        raise ResultImportError("result receipts must be an object")

    result = RunResult(
        run_id=value["run_id"],
        adapter_id=value["adapter_id"],
        adapter_revision=value["adapter_revision"],
        status=status,
        subject=dict(subject),
        metrics=dict(metrics),
        failures=tuple(dict(item) for item in failures),
        receipts=dict(receipts),
        output_reference=value.get("output_reference"),
    )
    errors = validate_result(result)
    if errors:
        raise ResultImportError("; ".join(errors))
    return result


def import_payload(
    payload: Mapping[str, Any],
    store: AppendOnlyResultStore,
    *,
    recorded_at: str | None = None,
) -> str:
    if not isinstance(payload, Mapping):
        raise ResultImportError("import payload must be an object")

    result = _as_result(payload.get("result"))
    provenance_value = payload.get("provenance")
    provenance_errors = validate_provenance(provenance_value)
    if provenance_errors:
        raise ResultImportError("; ".join(provenance_errors))

    timestamp = recorded_at if recorded_at is not None else payload.get("recorded_at")
    if not isinstance(timestamp, str) or not timestamp.strip():
        raise ResultImportError("recorded_at must be supplied or present in the payload")

    return store.append(
        result,
        Provenance(
            source=provenance_value["source"],
            source_revision=provenance_value["source_revision"],
            observed_at=provenance_value["observed_at"],
            classification=provenance_value["classification"],
            method=provenance_value.get("method", ""),
            limitations=tuple(provenance_value.get("limitations", ())),
            extra={
                key: value
                for key, value in provenance_value.items()
                if key not in {
                    "source",
                    "source_revision",
                    "observed_at",
                    "classification",
                    "method",
                    "limitations",
                }
            },
        ),
        recorded_at=timestamp,
    )


def import_json_file(input_path: str | Path, store_path: str | Path) -> str:
    path = Path(input_path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ResultImportError(f"cannot read import file: {type(error).__name__}") from error
    except json.JSONDecodeError as error:
        raise ResultImportError("import file is not valid JSON") from error

    return import_payload(payload, AppendOnlyResultStore(store_path))


def main() -> int:
    parser = argparse.ArgumentParser(description="Import one declared result record locally.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--store", required=True, type=Path)
    args = parser.parse_args()
    print(import_json_file(args.input, args.store))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
