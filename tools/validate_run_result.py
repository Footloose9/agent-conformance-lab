#!/usr/bin/env python3
"""Validate typed conformance run results without network access."""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any


URI = re.compile(r"^https?://")
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{25,}\b"),
)
TERMINAL_FAILURES = {
    "failure", "timeout", "refusal", "cancelled", "infrastructure-error",
}


_RECEIPT_SPEC = importlib.util.spec_from_file_location(
    "_observation_receipt_validator",
    Path(__file__).with_name("validate_observation_receipt.py"),
)
if _RECEIPT_SPEC is None or _RECEIPT_SPEC.loader is None:
    raise RuntimeError("observation receipt validator is unavailable")
_RECEIPT_MODULE = importlib.util.module_from_spec(_RECEIPT_SPEC)
_RECEIPT_SPEC.loader.exec_module(_RECEIPT_MODULE)


class ResultError(Exception):
    pass


def error(path: str, message: str) -> None:
    raise ResultError(f"{path}: {message}")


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


def validate_result(path: Path) -> None:
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        error(str(path), "file not found")
    except json.JSONDecodeError as exc:
        error(str(path), f"invalid JSON: {exc}")

    root = obj(result, "$")
    if root.get("schema_version") != "agent-conformance-lab.run-result.v1":
        error("$.schema_version", "unexpected schema version")

    run = obj(root.get("run"), "$.run")
    for key in ("run_id", "adapter_id", "adapter_version"):
        nonempty(run.get(key), f"$.run.{key}")
    status = run.get("status")
    if status not in {
        "success", "failure", "timeout", "refusal", "cancelled",
        "partial", "infrastructure-error", "not-run",
    }:
        error("$.run.status", "unsupported run status")

    subject = obj(root.get("subject"), "$.subject")
    for key in ("subject_id", "source_revision"):
        nonempty(subject.get(key), f"$.subject.{key}")
    refs = subject.get("source_refs")
    if not isinstance(refs, list) or not refs:
        error("$.subject.source_refs", "must be a non-empty array")
    for index, ref in enumerate(refs):
        if not isinstance(ref, str) or not URI.match(ref):
            error(f"$.subject.source_refs[{index}]", "must use an http(s) URL")

    cohort = obj(root.get("cohort"), "$.cohort")
    nonempty(cohort.get("id"), "$.cohort.id")
    nonempty(cohort.get("definition"), "$.cohort.definition")

    evaluator = obj(root.get("evaluator"), "$.evaluator")
    if evaluator.get("kind") not in {"deterministic", "judged", "hybrid", "manual", "none"}:
        error("$.evaluator.kind", "unsupported evaluator kind")
    for key in ("id", "revision"):
        nonempty(evaluator.get(key), f"$.evaluator.{key}")

    outcomes = obj(root.get("outcomes"), "$.outcomes")
    metrics = outcomes.get("metrics")
    failures = outcomes.get("failures")
    artifacts = outcomes.get("artifacts")
    if not isinstance(metrics, list) or not isinstance(failures, list) or not isinstance(artifacts, list):
        error("$.outcomes", "metrics, failures, and artifacts must be arrays")

    for index, metric in enumerate(metrics):
        metric = obj(metric, f"$.outcomes.metrics[{index}]")
        nonempty(metric.get("name"), f"$.outcomes.metrics[{index}].name")
        if metric.get("status") not in {"observed", "missing", "not-applicable"}:
            error(f"$.outcomes.metrics[{index}].status", "unsupported metric status")
        if metric.get("value") is not None and not isinstance(metric.get("value"), (int, float)):
            error(f"$.outcomes.metrics[{index}].value", "must be numeric or null")

    for index, failure in enumerate(failures):
        failure = obj(failure, f"$.outcomes.failures[{index}]")
        for key in ("code", "message"):
            nonempty(failure.get(key), f"$.outcomes.failures[{index}].{key}")
        if failure.get("class") not in {
            "task", "protocol", "adapter", "evaluator", "environment",
            "policy", "integrity", "unknown",
        }:
            error(f"$.outcomes.failures[{index}].class", "unsupported failure class")

    for index, artifact in enumerate(artifacts):
        artifact = obj(artifact, f"$.outcomes.artifacts[{index}]")
        for key in ("name", "digest", "media_type"):
            nonempty(artifact.get(key), f"$.outcomes.artifacts[{index}].{key}")
        if artifact.get("visibility") not in {"public", "sanitized", "private", "excluded"}:
            error(f"$.outcomes.artifacts[{index}].visibility", "unsupported artifact visibility")
        if "uri" in artifact and not URI.match(artifact["uri"]):
            error(f"$.outcomes.artifacts[{index}].uri", "must use an http(s) URL")

    if status in TERMINAL_FAILURES and not failures:
        error("$.outcomes.failures", "terminal failure statuses require a typed failure")
    if status in {"success", "partial"} and not (metrics or artifacts):
        error("$.outcomes", "success and partial statuses require a metric or artifact")

    provenance = obj(root.get("provenance"), "$.provenance")
    for key in ("generated_by", "created_at"):
        nonempty(provenance.get(key), f"$.provenance.{key}")
    if provenance.get("replay_status") not in {
        "replayable", "partially-replayable", "not-replayable", "unknown",
    }:
        error("$.provenance.replay_status", "unsupported replay status")

    receipts = provenance.get("observation_receipts", [])
    if not isinstance(receipts, list):
        error("$.provenance.observation_receipts", "must be an array")
    for index, receipt in enumerate(receipts):
        try:
            _RECEIPT_MODULE.validate_receipt(
                receipt, f"$.provenance.observation_receipts[{index}]"
            )
        except _RECEIPT_MODULE.ReceiptError as exc:
            error(f"$.provenance.observation_receipts[{index}]", str(exc))

    for text_path, text in strings(root):
        if "\x00" in text or "REPLACE_WITH_" in text:
            error(text_path, "contains NUL or unresolved placeholder")
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            error(text_path, "contains a high-confidence secret marker")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    args = parser.parse_args(argv)
    try:
        validate_result(args.result.resolve())
    except ResultError as exc:
        print(f"RUN RESULT INVALID: {exc}", file=sys.stderr)
        return 1
    print("RUN RESULT VALID: typed outcome, cohort, evaluator, artifacts, and provenance passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
