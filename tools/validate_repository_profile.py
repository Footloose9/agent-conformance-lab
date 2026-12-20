#!/usr/bin/env python3
"""Dependency-free validator for the public repository conformance profile.

This checks declaration integrity and publication hygiene. It does not certify
correctness, security, legal validity, interoperability, or authority.
"""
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
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)

ENUMS = {
    "visibility": {"public", "private", "internal", "unknown"},
    "publication_status": {
        "implemented", "adapter-ready", "cataloged", "proposed",
        "archival", "private", "excluded", "unknown",
    },
    "canonicality": {
        "canonical", "public-research", "derived", "noncanonical",
        "archive", "private", "unknown",
    },
    "lineage_kind": {
        "original", "fork", "mirror", "archive", "generated-site",
        "research-companion", "unknown",
    },
    "license_status": {"qualified", "declared-unverified", "missing", "unknown"},
    "side_effect_policy": {
        "offline", "read-only", "sandboxed", "manual-opt-in",
        "live-declared", "unknown",
    },
    "interface_kind": {
        "protocol", "cli", "library", "dataset", "runner",
        "website", "workflow", "other",
    },
    "evidence_status": {"observed", "reproduced", "proposed", "unknown"},
    "evidence_class": {
        "observed", "reproduced", "derived", "proposed",
        "unknown", "contradicted",
    },
    "integrity_review": {
        "not-reviewed", "advisory-reviewed", "reviewed", "unknown",
    },
}

HEX_COMMIT = re.compile(r"^[0-9a-fA-F]{7,64}$")
FULL_NAME = re.compile(r"^[^/\s]+/[^/\s]+$")


class ValidationError(Exception):
    pass


def fail(path: str, message: str) -> None:
    raise ValidationError(f"{path}: {message}")


def check_type(value: Any, expected: str, path: str) -> None:
    actual = (
        "null" if value is None else
        "boolean" if isinstance(value, bool) else
        "object" if isinstance(value, dict) else
        "array" if isinstance(value, list) else
        "number" if isinstance(value, (int, float)) else
        "string"
    )
    if actual != expected:
        fail(path, f"expected {expected}, got {actual}")


def validate_schema(value: Any, schema: dict[str, Any], path: str = "$") -> None:
    expected = schema.get("type")
    if expected is not None:
        allowed = expected if isinstance(expected, list) else [expected]
        if not any(
            (candidate == "null" and value is None)
            or (candidate == "boolean" and isinstance(value, bool))
            or (candidate == "object" and isinstance(value, dict))
            or (candidate == "array" and isinstance(value, list))
            or (candidate == "number" and isinstance(value, (int, float)) and not isinstance(value, bool))
            or (candidate == "string" and isinstance(value, str))
            for candidate in allowed
        ):
            fail(path, f"type must be one of {allowed}")

    if "const" in schema and value != schema["const"]:
        fail(path, f"must equal {schema['const']!r}")

    if "enum" in schema and value not in schema["enum"]:
        fail(path, f"must be one of {schema['enum']!r}")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            fail(path, f"must contain at least {schema['minLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            fail(path, f"does not match required pattern {schema['pattern']!r}")

    if isinstance(value, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in value:
                fail(path, f"missing required property {key!r}")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            unknown = sorted(set(value) - set(properties))
            if unknown:
                fail(path, f"unknown properties: {unknown!r}")
        for key, child in value.items():
            if key in properties:
                validate_schema(child, properties[key], f"{path}.{key}")

    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            validate_schema(item, schema["items"], f"{path}[{index}]")


def walk_strings(value: Any, path: str = "$"):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from walk_strings(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk_strings(child, f"{path}[{index}]")


def semantic_checks(profile: dict[str, Any], expected_repository: str | None) -> None:
    repository = profile["repository"]
    lineage = profile["lineage"]
    license_info = profile["license"]
    boundary = profile["boundary"]
    interfaces = profile["interfaces"]
    evidence = profile["evidence"]
    governance = profile["governance"]

    if expected_repository and repository["full_name"] != expected_repository:
        fail("repository.full_name", f"expected {expected_repository!r}")

    if not FULL_NAME.fullmatch(repository["full_name"]):
        fail("repository.full_name", "must use owner/name form")

    if not HEX_COMMIT.fullmatch(lineage["reviewed_commit"]):
        fail("lineage.reviewed_commit", "must be a hexadecimal commit identifier")

    if lineage["kind"] == "fork" and not lineage["upstream_refs"]:
        fail("lineage.upstream_refs", "forks must identify at least one upstream reference")

    if license_info["spdx_expression"] is None and license_info["reuse_status"] == "qualified":
        fail("license", "qualified REUSE status requires an SPDX expression")

    if boundary["side_effect_policy"] == "live-declared" and not boundary["private_dependency"]:
        fail("boundary", "live-declared profiles must state their dependency boundary")

    if not interfaces:
        # Empty interfaces are allowed for an unclassified repository, but only
        # if the profile says so explicitly through its unknown publication state.
        if repository["publication_status"] != "unknown":
            fail("interfaces", "non-unknown repositories must declare at least one interface")

    if not evidence["classes"]:
        fail("evidence.classes", "must not be empty")

    if governance["integrity_review"] == "reviewed" and not evidence["last_reviewed_commit"]:
        fail("governance.integrity_review", "reviewed status requires a reviewed commit")

    for path, text in walk_strings(profile):
        if "REPLACE_WITH_" in text or "\u0000" in text:
            fail(path, "contains an unresolved placeholder or NUL character")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                fail(path, "contains a high-confidence secret marker")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(str(path), "file not found")
    except json.JSONDecodeError as exc:
        fail(str(path), f"invalid JSON: {exc}")


def validate_repository(
    root: Path,
    expected_repository: str | None = None,
    schema_path: Path | None = None,
) -> None:
    schema_path = schema_path or (root / "schemas" / "conformance-profile-v1.schema.json")
    profile_path = root / "conformance-profile.json"
    publication_path = root / "PUBLICATION_STATUS.md"

    schema = load_json(schema_path)
    profile = load_json(profile_path)

    if not isinstance(profile, dict):
        fail("conformance-profile.json", "top level must be an object")

    validate_schema(profile, schema)
    semantic_checks(profile, expected_repository)

    if not publication_path.is_file():
        fail(str(publication_path), "required publication status file is missing")

    publication = publication_path.read_text(encoding="utf-8")
    if "REPLACE_WITH_" in publication:
        fail(str(publication_path), "contains an unresolved placeholder")
    for pattern in SECRET_PATTERNS:
        if pattern.search(publication):
            fail(str(publication_path), "contains a high-confidence secret marker")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--repository", help="expected owner/name identity")
    parser.add_argument(
        "--schema",
        type=Path,
        help="optional schema path; defaults to schemas/conformance-profile-v1.schema.json under --root",
    )
    args = parser.parse_args(argv)
    try:
        validate_repository(
            args.root.resolve(),
            args.repository,
            args.schema.resolve() if args.schema else None,
        )
    except ValidationError as exc:
        print(f"PROFILE INVALID: {exc}", file=sys.stderr)
        return 1
    print("PROFILE VALID: declaration, provenance fields, and publication hygiene passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
