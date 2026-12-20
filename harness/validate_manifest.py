"""Validate an Agent Conformance Lab benchmark manifest.

Uses only the Python standard library. It checks structural and secret-boundary
rules before an adapter executes. It does not execute a model or contact a
provider.
"""

from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REQUIRED_TOP_LEVEL = {
    "schema_version", "run_id", "observed_at_utc", "model", "interface",
    "benchmark", "execution", "provenance",
}
SECRET_KEY = re.compile(r"(?:^|\\.)(?:secret|token|password|credential|access[_-]?token|refresh[_-]?token|api[_-]?key|private[_-]?key)$", re.I)
SECRET_VALUE = re.compile(r"(^|\b)(sk-[A-Za-z0-9]|gh[pousr]_[A-Za-z0-9]|Bearer\s+\S+)", re.I)
UTC_TIMESTAMP = re.compile(r"Z$")


def _walk(value: Any, path: str = "$"):
    yield path, value
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _walk(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _walk(child, f"{path}[{index}]")


def validate_manifest(manifest: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return ["$ must be a JSON object"]

    missing = sorted(REQUIRED_TOP_LEVEL - set(manifest))
    if missing:
        errors.append("missing required fields: " + ", ".join(missing))
    if manifest.get("schema_version") != "1.0":
        errors.append("$.schema_version must equal '1.0'")

    run_id = manifest.get("run_id")
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{2,127}", run_id):
        errors.append("$.run_id must be a safe nonempty identifier")

    observed = manifest.get("observed_at_utc")
    if not isinstance(observed, str) or not UTC_TIMESTAMP.search(observed):
        errors.append("$.observed_at_utc must be an ISO-8601 UTC timestamp ending in Z")
    else:
        try:
            datetime.fromisoformat(observed.replace("Z", "+00:00"))
        except ValueError:
            errors.append("$.observed_at_utc is not a valid ISO-8601 timestamp")

    for section, fields in {
        "model": ("model_id", "revision"),
        "interface": ("adapter_id", "adapter_revision", "transport_family", "runtime_label"),
        "benchmark": ("suite_id", "suite_revision", "harness_id", "harness_revision"),
        "execution": ("os", "architecture", "seed", "temperature", "max_output_tokens"),
        "provenance": ("source_class", "source_urls"),
    }.items():
        value = manifest.get(section)
        if not isinstance(value, dict):
            errors.append(f"$.{section} must be an object")
            continue
        for field in fields:
            if field not in value:
                errors.append(f"$.{section}.{field} is required")

    execution = manifest.get("execution")
    if isinstance(execution, dict):
        max_tokens = execution.get("max_output_tokens")
        if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens < 1:
            errors.append("$.execution.max_output_tokens must be a positive integer")
        temperature = execution.get("temperature")
        if temperature is not None and (
            not isinstance(temperature, (int, float))
            or isinstance(temperature, bool)
            or not math.isfinite(float(temperature))
            or temperature < 0
        ):
            errors.append("$.execution.temperature must be a finite nonnegative number or null")

    provenance = manifest.get("provenance")
    if isinstance(provenance, dict):
        urls = provenance.get("source_urls")
        if not isinstance(urls, list) or not urls or not all(isinstance(url, str) and "://" in url for url in urls):
            errors.append("$.provenance.source_urls must contain at least one absolute URL")

    for path, value in _walk(manifest):
        if SECRET_KEY.search(path):
            errors.append(f"{path} uses a prohibited secret-like field name")
        if isinstance(value, str) and SECRET_VALUE.search(value):
            errors.append(f"{path} contains a prohibited credential-like value")

    metrics = manifest.get("metrics")
    if metrics is not None:
        if not isinstance(metrics, dict):
            errors.append("$.metrics must be an object")
        else:
            for name, value in metrics.items():
                if not isinstance(name, str) or not isinstance(value, (int, float)) or isinstance(value, bool):
                    errors.append(f"$.metrics.{name} must be numeric")
                elif not math.isfinite(float(value)):
                    errors.append(f"$.metrics.{name} must be finite")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(f"usage: {argv[0]} MANIFEST.json", file=sys.stderr)
        return 2
    path = Path(argv[1])
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read {path}: {exc}", file=sys.stderr)
        return 2
    errors = validate_manifest(manifest)
    if errors:
        print("INVALID")
        for error in errors:
            print(f"- {error}")
        return 1
    print("VALID")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
