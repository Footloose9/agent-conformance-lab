"""Offline format probe for lm-evaluation-harness aggregate JSON.

Only explicitly declared synthetic fixtures are admitted by this revision.
No upstream package, dataset, model, or result is downloaded or executed.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from .benchmark_source_registry import BenchmarkSourceRegistry
from .import_results import ResultImportError, import_public_payload
from .result_store import AppendOnlyResultStore

SOURCE_ID = "upstream.eleutherai.lm-evaluation-harness"
SOURCE_REVISION = "2b2c5eab4806f2f54d4131289a6eadb01eb50d69"
SOURCE_REF = "https://github.com/EleutherAI/lm-evaluation-harness"
FORMAT_REVISION = "synthetic-aggregate-r1"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}")


def _object(value: Any, label: str) -> dict:
    if not isinstance(value, dict):
        raise ResultImportError(f"{label} must be an object")
    return value


def _identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ResultImportError(f"{label} must be a bounded identifier")
    return value


def _integer(value: Any, label: str) -> int:
    if type(value) is not int or value < 0:
        raise ResultImportError(f"{label} must be a nonnegative integer")
    return value


def _number(value: Any, label: str) -> float | int:
    if type(value) not in (float, int):
        raise ResultImportError(f"{label} must be a finite number")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ResultImportError(f"{label} must be a finite number")
    return value


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ResultImportError("duplicate JSON object member")
        result[key] = value
    return result


def _constant(_: str) -> None:
    raise ResultImportError("nonfinite JSON constant")


def import_synthetic_aggregate(
    raw: bytes,
    store: AppendOnlyResultStore,
    registry: BenchmarkSourceRegistry,
    *,
    task: str,
    run_id: str,
    observed_at: str,
    recorded_at: str,
) -> str:
    """Import one fabricated aggregate task into the existing local store.

    Fixture identity convention is deliberate, not evidence of authenticity.
    The import records selected fields and a digest of the original bytes.
    It does not retain raw prompts, model arguments, or task configurations.
    """
    if not isinstance(raw, bytes):
        raise ResultImportError("aggregate must be supplied as bytes")
    try:
        value = json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise ResultImportError("invalid aggregate JSON") from error
    document = _object(value, "aggregate")
    if document.get("git_hash") != SOURCE_REVISION:
        raise ResultImportError("unsupported declared upstream revision")
    task = _identifier(task, "task")
    model = _identifier(document.get("model_name"), "model_name")
    if not task.startswith("fixture-") or not model.startswith("fixture-"):
        raise ResultImportError("only synthetic fixture identities are admitted")
    if "samples" in document or document.get("groups"):
        raise ResultImportError("sample and group imports are outside this format probe")
    config = _object(document.get("config"), "config")
    backend = _identifier(config.get("model"), "config.model")
    revision = _identifier(config.get("model_revision"), "config.model_revision")
    if config.get("limit") is not None:
        raise ResultImportError("limited fixture runs are outside this format probe")
    row = _object(_object(document.get("results"), "results").get(task), "task result")
    if row.get("name", task) != task:
        raise ResultImportError("task identity mismatch")
    count = _object(_object(document.get("n-samples"), "n-samples").get(task), "sample count")
    original = _integer(count.get("original"), "original sample count")
    effective = _integer(count.get("effective"), "effective sample count")
    if not effective or effective != original:
        raise ResultImportError("only complete nonempty fixture counts are admitted")
    if "sample_len" in row and _integer(row["sample_len"], "sample_len") != effective:
        raise ResultImportError("sample count mismatch")
    shots = _integer(_object(document.get("n-shot"), "n-shot").get(task), "n-shot")
    version = _object(document.get("versions"), "versions").get(task)
    if isinstance(version, str):
        _identifier(version, "task version")
    else:
        _number(version, "task version")
    direction = _object(_object(document.get("higher_is_better"), "higher_is_better").get(task), "metric directions")
    metrics = {}
    uncertainty_unavailable = []
    directions = {}
    for key, score in row.items():
        if key in {"name", "alias", "sample_len"}:
            continue
        pair = key.split(",")
        if len(pair) != 2:
            raise ResultImportError("metric must identify both metric and filter")
        metric, filt = (_identifier(part, "metric/filter") for part in pair)
        if metric.endswith("_stderr"):
            base = metric[:-len("_stderr")]
            if f"{base},{filt}" not in row:
                raise ResultImportError("orphan standard error")
            if score == "N/A":
                uncertainty_unavailable.append(key)
                continue
            if _number(score, "standard error") < 0:
                raise ResultImportError("negative standard error")
        else:
            if metric not in direction or type(direction[metric]) not in (bool, type(None)):
                raise ResultImportError("metric direction must be explicitly declared")
            directions[metric] = direction[metric]
        metrics[key] = _number(score, "metric")
    if not directions:
        raise ResultImportError("no scalar task metrics")
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    payload = {
        "recorded_at": recorded_at,
        "result": {
            "run_id": _identifier(run_id, "run_id"),
            "adapter_id": "import.lm-eval.synthetic-aggregate",
            "adapter_revision": FORMAT_REVISION,
            "status": "completed",
            "subject": {
                "model_id": model,
                "model_revision": revision,
                "backend": backend,
                "task_id": task,
                "task_version": version,
                "fewshot_count": shots,
                "original_sample_count": original,
                "effective_sample_count": effective,
            },
            "metrics": metrics,
            "receipts": {
                "metric_directions": directions,
                "uncertainty_unavailable": sorted(uncertainty_unavailable),
                "format_fixture_only": True,
                "historical_execution_verified": False,
                "comparable": False,
            },
            "output_reference": digest,
        },
        "provenance": {
            "source": "locally fabricated format fixture",
            "source_id": SOURCE_ID,
            "source_revision": SOURCE_REVISION,
            "source_ref": SOURCE_REF,
            "observed_at": observed_at,
            "classification": "synthetic-format-fixture",
            "method": "offline aggregate conversion",
            "limitations": [
                "No upstream evaluator or model was executed.",
                "The upstream revision identifies the reviewed format, not the origin of the fixture.",
                "Completed means import completed, not model execution.",
                "Not independently scoreable or comparable.",
                "Raw configuration and per-sample data are not retained.",
            ],
        },
    }
    return import_public_payload(payload, store, registry)
