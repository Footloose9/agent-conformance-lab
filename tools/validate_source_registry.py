#!/usr/bin/env python3
"""Validate the benchmark and conformance source catalog without network access."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


SOURCE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]+$")
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
URI = re.compile(r"^https?://")
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{25,}\b"),
)
DISCOVERY_ONLY = "DISCOVERY_ONLY"

LICENSE_STATUSES = {
    "OBSERVED_LICENSE_FILE",
    "OBSERVED_REPOSITORY_LICENSE",
    "REVIEW_REQUIRED",
    "TRANSITION_REQUIRES_REVIEW",
    "NOT_APPLICABLE",
    "UNKNOWN",
}


class CatalogError(Exception):
    pass


def error(path: str, message: str) -> None:
    raise CatalogError(f"{path}: {message}")


def strings(value: Any, path: str = "$"):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, f"{path}[{index}]")


def validate_catalog(path: Path) -> None:
    try:
        catalog = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        error(str(path), "file not found")
    except json.JSONDecodeError as exc:
        error(str(path), f"invalid JSON: {exc}")

    if not isinstance(catalog, dict):
        error("$", "catalog must be an object")
    if catalog.get("schema_version") != "agent-conformance-lab.benchmark-source-catalog.v1":
        error("$.schema_version", "unexpected schema version")
    if "reviewed_on" in catalog and not DATE.fullmatch(catalog["reviewed_on"]):
        error("$.reviewed_on", "must use YYYY-MM-DD")
    sources = catalog.get("sources")
    if not isinstance(sources, list) or not sources:
        error("$.sources", "must be a non-empty array")

    seen: set[str] = set()
    for index, source in enumerate(sources):
        p = f"$.sources[{index}]"
        if not isinstance(source, dict):
            error(p, "must be an object")
        required = (
            "source_id", "source_revision", "title", "source_kind",
            "source_refs", "license", "license_status", "evidence_status",
            "qualification_status", "limitations",
        )
        for key in required:
            if key not in source:
                error(p, f"missing {key!r}")

        source_id = source["source_id"]
        if not isinstance(source_id, str) or not SOURCE_ID.fullmatch(source_id):
            error(f"{p}.source_id", "must use lowercase catalog identifier syntax")
        if source_id in seen:
            error(f"{p}.source_id", "duplicate source identifier")
        seen.add(source_id)

        revision = source["source_revision"]
        if revision is not None and (not isinstance(revision, str) or not revision):
            error(f"{p}.source_revision", "must be a non-empty string or null")

        qualification = source["qualification_status"]
        if not isinstance(qualification, str) or not qualification.strip():
            error(f"{p}.qualification_status", "must be a non-empty string")

        refs = source["source_refs"]
        if not isinstance(refs, list) or not refs:
            error(f"{p}.source_refs", "must be a non-empty array")
        for ref_index, ref in enumerate(refs):
            if not isinstance(ref, str) or not ref.strip():
                error(f"{p}.source_refs[{ref_index}]", "must be a non-empty string")
            if qualification != "SYNTHETIC_ONLY" and not URI.match(ref):
                error(f"{p}.source_refs[{ref_index}]", "external sources must use an http(s) URL")

        status = source["license_status"]
        if status not in LICENSE_STATUSES:
            error(f"{p}.license_status", f"unsupported status {status!r}")
        if status in {"OBSERVED_LICENSE_FILE", "OBSERVED_REPOSITORY_LICENSE"} and not source["license"]:
            error(f"{p}.license", "observed license status requires a license value")
        if status == "TRANSITION_REQUIRES_REVIEW" and not source["license"]:
            error(f"{p}.license", "transition status requires a descriptive license boundary")

        limitations = source["limitations"]
        if not isinstance(limitations, list) or not limitations:
            error(f"{p}.limitations", "must contain at least one limitation")
        if any(not isinstance(item, str) or not item.strip() for item in limitations):
            error(f"{p}.limitations", "entries must be non-empty strings")

        if source["qualification_status"] not in {"SYNTHETIC_ONLY", DISCOVERY_ONLY} and revision is None:
            error(f"{p}.source_revision", "qualified external sources require an exact revision")

        for text_path, text in strings(source, p):
            if "\x00" in text or "REPLACE_WITH_" in text:
                error(text_path, "contains NUL or unresolved placeholder")
            if any(pattern.search(text) for pattern in SECRET_PATTERNS):
                error(text_path, "contains a high-confidence secret marker")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "benchmarks" / "source-registry-v1.json",
    )
    args = parser.parse_args(argv)
    try:
        validate_catalog(args.catalog.resolve())
    except CatalogError as exc:
        print(f"CATALOG INVALID: {exc}", file=sys.stderr)
        return 1
    print("CATALOG VALID: source identity, revision, license status, qualification, and limitations passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
