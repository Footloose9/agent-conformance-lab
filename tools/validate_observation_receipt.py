#!/usr/bin/env python3
"""Validate a neutral source-observation receipt without network access."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


DIGEST = re.compile(r"^[0-9A-Fa-f]{64}$")
LEDGER_HASH = DIGEST
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{25,}\b"),
)
ALLOWED_FIELDS = frozenset({
    "schema_version", "source", "source_method", "captured_at_utc",
    "raw_response_sha256", "pagination", "ledger_index", "ledger_hash",
    "provider_reports_validated",
})
PAGINATION = frozenset({"NOT_APPLICABLE", "COMPLETE", "PARTIAL", "UNKNOWN"})


class ReceiptError(Exception):
    pass


def error(path: str, message: str) -> None:
    raise ReceiptError(f"{path}: {message}")


def nonempty(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        error(path, "must be a non-empty string")
    return value


def validate_receipt(receipt: Any, path: str = "$") -> None:
    if not isinstance(receipt, dict):
        error(path, "must be an object")
    unknown = set(receipt) - ALLOWED_FIELDS
    if unknown:
        error(path, "unknown fields: " + ", ".join(sorted(unknown)))
    if receipt.get("schema_version") != "agent-conformance-lab.observation-receipt.v1":
        error(path + ".schema_version", "unexpected schema version")
    source = nonempty(receipt.get("source"), path + ".source")
    parsed = urlsplit(source)
    if parsed.scheme != "https" or not parsed.netloc:
        error(path + ".source", "must be an https URL")
    if parsed.username is not None or parsed.password is not None:
        error(path + ".source", "URL userinfo is not permitted")
    nonempty(receipt.get("source_method"), path + ".source_method")

    captured = nonempty(receipt.get("captured_at_utc"), path + ".captured_at_utc")
    if not captured.endswith("Z"):
        error(path + ".captured_at_utc", "must use an explicit UTC Z suffix")
    try:
        parsed_time = datetime.fromisoformat(captured[:-1] + "+00:00")
    except ValueError:
        error(path + ".captured_at_utc", "must be ISO-8601 UTC")
    if parsed_time.utcoffset() != timedelta(0):
        error(path + ".captured_at_utc", "must be UTC")

    digest = nonempty(receipt.get("raw_response_sha256"), path + ".raw_response_sha256")
    if DIGEST.fullmatch(digest) is None:
        error(path + ".raw_response_sha256", "must be a 64-character SHA-256 hex digest")
    if receipt.get("pagination") not in PAGINATION:
        error(path + ".pagination", "unsupported pagination state")

    has_index = "ledger_index" in receipt
    has_hash = "ledger_hash" in receipt
    if has_index != has_hash:
        error(path, "ledger_index and ledger_hash must be supplied together")
    if has_index:
        index = receipt["ledger_index"]
        if type(index) is not int or index < 1:
            error(path + ".ledger_index", "must be a positive integer, not a boolean")
        ledger_hash = receipt["ledger_hash"]
        if not isinstance(ledger_hash, str) or LEDGER_HASH.fullmatch(ledger_hash) is None:
            error(path + ".ledger_hash", "must be a 64-character hex digest")
    if "provider_reports_validated" in receipt and type(receipt["provider_reports_validated"]) is not bool:
        error(path + ".provider_reports_validated", "must be boolean")

    for key, value in receipt.items():
        if isinstance(value, str):
            if "\x00" in value or "REPLACE_WITH_" in value:
                error(path + "." + key, "contains NUL or unresolved placeholder")
            if any(pattern.search(value) for pattern in SECRET_PATTERNS):
                error(path + "." + key, "contains a high-confidence secret marker")


def validate_receipt_file(path: Path) -> None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        error(str(path), "file not found")
    except json.JSONDecodeError as exc:
        error(str(path), f"invalid JSON: {exc}")
    validate_receipt(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        validate_receipt_file(args.receipt.resolve())
    except ReceiptError as exc:
        print(f"OBSERVATION RECEIPT INVALID: {exc}", file=sys.stderr)
        return 1
    print("OBSERVATION RECEIPT VALID: source, capture, digest, pagination, and ledger binding passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
