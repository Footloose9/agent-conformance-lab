#!/usr/bin/env python3
"""Validate a neutral adapter manifest without network access."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ID = re.compile(r"^[a-z0-9][a-z0-9._-]+$")
REVISION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+\\-]{1,127}$")
URI = re.compile(r"^https?://")
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\\bghp_[A-Za-z0-9]{30,}\\b"),
    re.compile(r"\\bgithub_pat_[A-Za-z0-9_]{25,}\\b"),
)


class ManifestError(Exception):
    pass


def error(path: str, message: str) -> None:
    raise ManifestError(f"{path}: {message}")


def strings(value: Any, path: str = "$"):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, f"{path}[{index}]")


def require_object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        error(path, "must be an object")
    return value


def require_nonempty_string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        error(path, "must be a non-empty string")
    return value


def validate_manifest(path: Path) -> None:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        error(str(path), "file not found")
    except json.JSONDecodeError as exc:
        error(str(path), f"invalid JSON: {exc}")

    root = require_object(manifest, "$")
    if root.get("schema_version") != "agent-conformance-lab.adapter-manifest.v1":
        error("$.schema_version", "unexpected schema version")

    adapter = require_object(root.get("adapter"), "$.adapter")
    adapter_id = require_nonempty_string(adapter.get("id"), "$.adapter.id")
    if not ID.fullmatch(adapter_id):
        error("$.adapter.id", "must use lowercase identifier syntax")
    require_nonempty_string(adapter.get("version"), "$.adapter.version")
    if adapter.get("kind") not in {
        "benchmark", "protocol", "runner", "scorer", "telemetry",
        "model", "agent", "tool", "other",
    }:
        error("$.adapter.kind", "unsupported adapter kind")
    status = adapter.get("status")
    if status not in {"proposed", "experimental", "qualified", "deprecated"}:
        error("$.adapter.status", "unsupported adapter status")

    subject = require_object(root.get("subject"), "$.subject")
    for key in ("source_id", "title", "subject_kind"):
        require_nonempty_string(subject.get(key), f"$.subject.{key}")
    revision = subject.get("source_revision")
    if revision is not None and (
        not isinstance(revision, str) or not REVISION.fullmatch(revision)
    ):
        error("$.subject.source_revision", "must be a revision token or null")
    refs = subject.get("source_refs")
    if not isinstance(refs, list) or not refs:
        error("$.subject.source_refs", "must be a non-empty array")
    for index, ref in enumerate(refs):
        if not isinstance(ref, str) or not URI.match(ref):
            error(f"$.subject.source_refs[{index}]", "must use an http(s) URL")
    if status in {"experimental", "qualified"} and revision is None:
        error("$.subject.source_revision", "experimental and qualified adapters require a pinned revision")

    interface = require_object(root.get("interface"), "$.interface")
    require_nonempty_string(interface.get("contract_version"), "$.interface.contract_version")
    for key in ("input_modalities", "output_artifacts"):
        values = interface.get(key)
        if not isinstance(values, list) or not values or any(
            not isinstance(value, str) or not value.strip() for value in values
        ):
            error(f"$.interface.{key}", "must contain non-empty strings")

    execution = require_object(root.get("execution"), "$.execution")
    mode = execution.get("mode")
    if mode not in {"offline", "sandboxed", "manual-opt-in", "live-declared"}:
        error("$.execution.mode", "unsupported execution mode")
    if execution.get("network") not in {"disabled", "restricted", "declared", "unrestricted"}:
        error("$.execution.network", "unsupported network policy")
    if execution.get("credentials") not in {"none", "declared", "manual"}:
        error("$.execution.credentials", "unsupported credential policy")
    effects = execution.get("side_effects")
    if not isinstance(effects, list) or not effects or any(
        not isinstance(value, str) or not value.strip() for value in effects
    ):
        error("$.execution.side_effects", "must contain non-empty strings")
    if mode == "offline" and (
        execution["network"] != "disabled" or execution["credentials"] != "none"
    ):
        error("$.execution", "offline mode requires disabled network and no credentials")
    if mode == "sandboxed" and execution["network"] == "unrestricted":
        error("$.execution.network", "sandboxed mode cannot declare unrestricted network")

    evidence = require_object(root.get("evidence"), "$.evidence")
    evidence_status = evidence.get("status")
    if evidence_status not in {"observed", "reproduced", "proposed", "unknown"}:
        error("$.evidence.status", "unsupported evidence status")
    commands = evidence.get("test_commands")
    if not isinstance(commands, list) or any(
        not isinstance(value, str) or not value.strip() for value in commands
    ):
        error("$.evidence.test_commands", "must be an array of strings")
    limitations = evidence.get("limitations")
    if not isinstance(limitations, list) or not limitations or any(
        not isinstance(value, str) or not value.strip() for value in limitations
    ):
        error("$.evidence.limitations", "must contain non-empty strings")
    if status == "qualified" and evidence_status not in {"observed", "reproduced"}:
        error("$.evidence.status", "qualified adapters require observed or reproduced evidence")

    governance = require_object(root.get("governance"), "$.governance")
    if governance.get("license_status") not in {
        "observed", "review-required", "unknown", "not-applicable",
    }:
        error("$.governance.license_status", "unsupported license status")
    for key in ("public_artifacts", "excluded_material"):
        values = governance.get(key)
        if not isinstance(values, list) or any(
            not isinstance(value, str) or not value.strip() for value in values
        ):
            error(f"$.governance.{key}", "must be an array of strings")

    for text_path, text in strings(root):
        if "\\x00" in text or "REPLACE_WITH_" in text:
            error(text_path, "contains NUL or unresolved placeholder")
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            error(text_path, "contains a high-confidence secret marker")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        validate_manifest(args.manifest.resolve())
    except ManifestError as exc:
        print(f"ADAPTER MANIFEST INVALID: {exc}", file=sys.stderr)
        return 1
    print("ADAPTER MANIFEST VALID: neutral contract, provenance, execution policy, and evidence passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
