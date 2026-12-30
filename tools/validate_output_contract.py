#!/usr/bin/env python3
"""Validate deterministic, bounded control-plane output contracts."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import unicodedata
from pathlib import Path
from typing import Any

from tools.validate_federation_manifest import load_json, validate_manifest


OUTPUT_SCHEMA = "public-integrity.output-validation.v1"
TYPE_NAMES = {"string", "integer", "number", "boolean", "object", "array", "null"}
DISALLOWED_CONTROLS = {
    *range(0x00, 0x09),
    *range(0x0B, 0x0D),
    *range(0x0E, 0x20),
    0x7F,
    *range(0x202A, 0x202F),
    *range(0x2066, 0x206A),
}


class OutputContractError(ValueError):
    def __init__(self, errors: list[dict[str, str]]):
        self.errors = sorted(errors, key=lambda row: (row["code"], row["path"]))
        super().__init__("; ".join(f'{row["code"]}:{row["path"]}' for row in self.errors))


def _is_type(value: Any, expected: str) -> bool:
    return {
        "string": lambda: isinstance(value, str),
        "integer": lambda: type(value) is int,
        "number": lambda: type(value) in {int, float},
        "boolean": lambda: type(value) is bool,
        "object": lambda: isinstance(value, dict),
        "array": lambda: isinstance(value, list),
        "null": lambda: value is None,
    }[expected]()


def _walk(value: Any, path: str, depth: int, limits: dict[str, int], errors: list[dict[str, str]]) -> None:
    if depth > limits["max_depth"]:
        errors.append({"code": "max_depth", "path": path})
        return
    if isinstance(value, dict):
        if len(value) > limits["max_object_keys"]:
            errors.append({"code": "max_object_keys", "path": path})
        for key, child in value.items():
            if len(key.encode("utf-8")) > limits["max_string_bytes"]:
                errors.append({"code": "max_string_bytes", "path": f"{path}.{key}"})
            _walk(child, f"{path}.{key}", depth + 1, limits, errors)
        return
    if isinstance(value, list):
        if len(value) > limits["max_array_items"]:
            errors.append({"code": "max_array_items", "path": path})
        for index, child in enumerate(value):
            _walk(child, f"{path}[{index}]", depth + 1, limits, errors)
        return
    if not isinstance(value, str):
        if isinstance(value, float) and not math.isfinite(value):
            errors.append({"code": "non_finite_number", "path": path})
        return
    if unicodedata.normalize("NFC", value) != value:
        errors.append({"code": "non_nfc_text", "path": path})
    if "\r" in value:
        errors.append({"code": "non_lf_line_endings", "path": path})
    if any(ord(char) in DISALLOWED_CONTROLS for char in value):
        errors.append({"code": "control_character", "path": path})
    if len(value.encode("utf-8")) > limits["max_string_bytes"]:
        errors.append({"code": "max_string_bytes", "path": path})


def _canonical_bytes(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON number: {value}")


def load_strict_json(source: bytes) -> Any:
    return json.loads(
        source.decode("utf-8"),
        object_pairs_hook=_strict_pairs,
        parse_constant=_reject_constant,
    )


def inspect_output(
    manifest: dict[str, Any],
    profile_name: str,
    payload: Any,
    *,
    source_bytes: bytes | None = None,
) -> dict[str, Any]:
    policy = manifest["output_policy"]
    profile = policy["profiles"].get(profile_name)
    errors: list[dict[str, str]] = []
    if not isinstance(profile, dict):
        errors.append({"code": "unknown_profile", "path": profile_name})
        return {"schema": OUTPUT_SCHEMA, "profile": profile_name, "status": "quarantined", "reason_codes": [row["code"] for row in errors], "errors": errors}
    if not isinstance(payload, dict):
        errors.append({"code": "root_not_object", "path": "$"})
    else:
        if payload.get("schema") != profile["schema"]:
            errors.append({"code": "schema_mismatch", "path": "$.schema"})
        allowed = set(profile["allowed_fields"])
        required = set(profile["required_fields"])
        for field in sorted(required - payload.keys()):
            errors.append({"code": "missing_field", "path": f"$.{field}"})
        for field in sorted(payload.keys() - allowed):
            errors.append({"code": "unknown_field", "path": f"$.{field}"})
        for field, expected in profile.get("field_types", {}).items():
            if field not in payload:
                continue
            expected_names = expected if isinstance(expected, list) else [expected]
            if not all(isinstance(name, str) and name in TYPE_NAMES for name in expected_names):
                errors.append({"code": "invalid_policy_type", "path": f"$.{field}"})
            elif not any(_is_type(payload[field], name) for name in expected_names):
                errors.append({"code": "field_type", "path": f"$.{field}"})
        _walk(payload, "$", 0, policy["limits"], errors)

    canonical = _canonical_bytes(payload) if isinstance(payload, dict) else b""
    observed_bytes = len(source_bytes) if source_bytes is not None else len(canonical)
    rendered = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n" if isinstance(payload, dict) else ""
    observed_lines = len(rendered.splitlines()) if rendered else 0
    if observed_bytes > profile.get("max_bytes", 0):
        errors.append({"code": "max_bytes", "path": "$"})
    if observed_lines > profile.get("max_lines", 0):
        errors.append({"code": "max_lines", "path": "$"})
    if errors:
        errors = sorted(errors, key=lambda row: (row["code"], row["path"]))
        return {
            "schema": OUTPUT_SCHEMA,
            "profile": profile_name,
            "status": "quarantined",
            "reason_codes": sorted({row["code"] for row in errors}),
            "errors": errors,
            "bytes": observed_bytes,
            "lines": observed_lines,
        }
    return {
        "schema": OUTPUT_SCHEMA,
        "profile": profile_name,
        "status": "accepted",
        "bytes": observed_bytes,
        "lines": observed_lines,
        "sha256": hashlib.sha256(canonical).hexdigest(),
        "untrusted_fields": profile.get("untrusted_fields", []),
    }


def validate_output(manifest: dict[str, Any], profile_name: str, payload: Any) -> dict[str, Any]:
    verdict = inspect_output(manifest, profile_name, payload)
    if verdict["status"] != "accepted":
        raise OutputContractError(verdict["errors"])
    return verdict


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--verdict-output", type=Path)
    args = parser.parse_args(argv)

    manifest = load_json(args.manifest)
    validate_manifest(manifest)
    source_bytes = args.input.read_bytes()
    try:
        payload = load_strict_json(source_bytes)
    except UnicodeDecodeError:
        verdict = {
            "schema": OUTPUT_SCHEMA,
            "profile": args.profile,
            "status": "quarantined",
            "reason_codes": ["invalid_utf8"],
            "errors": [{"code": "invalid_utf8", "path": "$"}],
        }
    except (ValueError, json.JSONDecodeError) as exc:
        verdict = {
            "schema": OUTPUT_SCHEMA,
            "profile": args.profile,
            "status": "quarantined",
            "reason_codes": ["invalid_json"],
            "errors": [{"code": "invalid_json", "path": "$", "detail": str(exc)}],
        }
    else:
        verdict = inspect_output(manifest, args.profile, payload, source_bytes=source_bytes)
    rendered = json.dumps(verdict, sort_keys=True, separators=(",", ":")) + "\n"
    print(rendered, end="")
    if args.verdict_output:
        args.verdict_output.write_text(rendered, encoding="utf-8")
    return 0 if verdict["status"] == "accepted" else 1


if __name__ == "__main__":
    raise SystemExit(main())
