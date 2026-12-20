#!/usr/bin/env python3
"""Validate a redaction-first normalized trace without network access."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{25,}\b"),
)
SENSITIVE_KEYS = {
    "password", "passwd", "api_key", "apikey", "access_token", "refresh_token",
    "client_secret", "private_key", "secret",
}
KINDS = {
    "run-start", "adapter-start", "model-request", "model-response",
    "tool-request", "tool-response", "protocol-message", "scorer-result",
    "failure", "run-end", "redaction",
}
ACTOR_KINDS = {"model", "agent", "tool", "runner", "evaluator", "protocol", "system", "unknown"}


class TraceError(Exception):
    pass


def error(path: str, message: str) -> None:
    raise TraceError(f"{path}: {message}")


def strings(value: Any, path: str = "$"):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, f"{path}[{index}]")


def obj(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        error(path, "must be an object")
    return value


def nonempty(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        error(path, "must be a non-empty string")
    return value


def validate_sensitive_keys(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key.lower() in SENSITIVE_KEYS:
                error(f"{path}.{key}", "sensitive credential field is not allowed in a normalized trace")
            validate_sensitive_keys(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            validate_sensitive_keys(child, f"{path}[{index}]")


def validate_trace(path: Path) -> None:
    try:
        trace = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        error(str(path), "file not found")
    except json.JSONDecodeError as exc:
        error(str(path), f"invalid JSON: {exc}")

    root = obj(trace, "$")
    if root.get("schema_version") != "agent-conformance-lab.trace-event.v1":
        error("$.schema_version", "unexpected schema version")
    header = obj(root.get("trace"), "$.trace")
    for key in ("trace_id", "run_id", "redaction_policy"):
        nonempty(header.get(key), f"$.trace.{key}")
    if header.get("publication_status") not in {"public-sanitized", "private", "unpublished"}:
        error("$.trace.publication_status", "unsupported publication status")

    events = root.get("events")
    if not isinstance(events, list) or not events:
        error("$.events", "must be a non-empty array")
    seen_ids: set[str] = set()
    for expected_sequence, event in enumerate(events, start=1):
        path_prefix = f"$.events[{expected_sequence - 1}]"
        event = obj(event, path_prefix)
        event_id = nonempty(event.get("event_id"), f"{path_prefix}.event_id")
        if event_id in seen_ids:
            error(f"{path_prefix}.event_id", "duplicate event identifier")
        seen_ids.add(event_id)
        if event.get("sequence") != expected_sequence:
            error(f"{path_prefix}.sequence", "event sequence must be contiguous and ordered")
        if event.get("kind") not in KINDS:
            error(f"{path_prefix}.kind", "unsupported event kind")
        nonempty(event.get("timestamp"), f"{path_prefix}.timestamp")
        if event.get("status") not in {"observed", "emitted", "failed", "redacted"}:
            error(f"{path_prefix}.status", "unsupported event status")
        actor = obj(event.get("actor"), f"{path_prefix}.actor")
        if actor.get("kind") not in ACTOR_KINDS:
            error(f"{path_prefix}.actor.kind", "unsupported actor kind")
        nonempty(actor.get("id"), f"{path_prefix}.actor.id")
        if event.get("visibility") not in {"public", "sanitized", "private", "excluded"}:
            error(f"{path_prefix}.visibility", "unsupported visibility")
        data = event.get("data")
        if not isinstance(data, dict):
            error(f"{path_prefix}.data", "must be an object")
        if event.get("parent_event_id") and event["parent_event_id"] not in seen_ids:
            error(f"{path_prefix}.parent_event_id", "parent must precede child event")
        if header["publication_status"] == "public-sanitized" and event["visibility"] in {"private", "excluded"}:
            error(f"{path_prefix}.visibility", "public-sanitized traces cannot contain private or excluded events")
        validate_sensitive_keys(data, f"{path_prefix}.data")
        validate_sensitive_keys(event.get("attributes", {}), f"{path_prefix}.attributes")

    for text_path, text in strings(root):
        if "\x00" in text or "REPLACE_WITH_" in text:
            error(text_path, "contains NUL or unresolved placeholder")
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            error(text_path, "contains a high-confidence secret marker")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args(argv)
    try:
        validate_trace(args.trace.resolve())
    except TraceError as exc:
        print(f"TRACE INVALID: {exc}", file=sys.stderr)
        return 1
    print("TRACE VALID: ordered lifecycle events, actor identities, visibility, and redaction checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
