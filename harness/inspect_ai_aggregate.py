"""Offline Inspect AI JSON v2 aggregate format probe for authored fixtures."""
from __future__ import annotations

import hashlib
from typing import Any

from .aggregate_format import _identifier, _integer, _number, _object, parse_aggregate
from .benchmark_source_registry import BenchmarkSourceRegistry
from .import_results import ResultImportError, import_public_payload
from .result_store import AppendOnlyResultStore

SOURCE_ID = "upstream.ukgovernment.inspect-ai"
SOURCE_REVISION = "4c57ffad654a341886b8277ee85c81548bafb2cc"
SOURCE_REF = "https://github.com/UKGovernmentBEIS/inspect_ai"
FORMAT_REVISION = "synthetic-json-v2-r1"


def _fixture(value: Any, label: str) -> str:
    value = _identifier(value, label)
    if not value.startswith("fixture-"):
        raise ResultImportError("only synthetic fixture identities are admitted")
    return value


def _optional_count(value: Any, label: str) -> int | None:
    return None if value is None else _integer(value, label)


def _optional_id(value: Any, label: str) -> str | None:
    return None if value is None else _identifier(value, label)


def import_synthetic_aggregate(
    raw: bytes, store: AppendOnlyResultStore, registry: BenchmarkSourceRegistry,
    *, score_name: str, run_id: str, observed_at: str, recorded_at: str,
    model_revision: str, backend: str,
) -> str:
    """Select a unique scorer entry from an authored complete JSON v2 log.

    The source revision identifies reviewed format code, not a verified run.
    No task file, model, solver, scorer, reducer or metric is loaded or executed.
    """
    doc = parse_aggregate(raw)
    if _integer(doc.get("version"), "log version") != 2:
        raise ResultImportError("only JSON log version 2 is admitted")
    if (doc.get("status") != "success" or doc.get("invalidated", False) is not False
            or doc.get("error") is not None
            or doc.get("config_updates") not in (None, [])):
        raise ResultImportError("only successful unchanged fixture logs are admitted")
    spec = _object(doc.get("eval"), "eval")
    model = _fixture(spec.get("model"), "model")
    task = _fixture(spec.get("task"), "task")
    task_id = _fixture(spec.get("task_id"), "task_id")
    log_id = _fixture(spec.get("eval_id"), "eval_id")
    log_run_id = _fixture(spec.get("run_id"), "log run_id")
    version = spec.get("task_version")
    version = _integer(version, "task_version") if type(version) is int else _identifier(version, "task_version")
    cfg = _object(spec.get("config"), "eval config")
    if cfg.get("limit") is not None:
        raise ResultImportError("limited fixture runs are outside the probe")
    model_revision = _fixture(model_revision, "model revision")
    backend = _fixture(backend, "backend")

    results = _object(doc.get("results"), "results")
    total = _integer(results.get("total_samples"), "total_samples")
    completed = _integer(results.get("completed_samples"), "completed_samples")
    logged = _optional_count(results.get("logged_samples"), "logged_samples")
    accepted = _optional_count(doc.get("total_samples"), "log total_samples")
    if (total == 0 or completed != total or logged not in (None, total)
            or accepted not in (None, total) or results.get("early_stopping") is not None):
        raise ResultImportError("partial, empty or inconsistent fixture result")
    if "scorer" in results or "metrics" in results:
        raise ResultImportError("legacy aggregate fields are outside the probe")

    score_name = _identifier(score_name, "selected score name")
    scores = results.get("scores")
    if not isinstance(scores, list) or not scores:
        raise ResultImportError("scores must be a nonempty array")
    matches = []
    for entry in scores:
        entry = _object(entry, "score entry")
        if _identifier(entry.get("name"), "score name") == score_name:
            matches.append(entry)
    if len(matches) != 1:
        raise ResultImportError("selected score name must be unique and present")
    score = matches[0]
    scorer = _identifier(score.get("scorer"), "scorer")
    reducer = _optional_id(score.get("reducer"), "reducer")
    scored = _optional_count(score.get("scored_samples"), "scored_samples")
    unscored = _optional_count(score.get("unscored_samples"), "unscored_samples")
    if scored not in (None, total) or unscored not in (None, 0):
        raise ResultImportError("selected scorer declares partial scoring")

    definitions, metrics = {}, {}
    for key, metric in _object(score.get("metrics"), "metrics").items():
        key = _identifier(key, "metric key")
        metric = _object(metric, "metric")
        definitions[key] = {
            "name": _identifier(metric.get("name"), "metric name"),
            "group": _optional_id(metric.get("group"), "metric group"),
        }
        metrics[key] = _number(metric.get("value"), "metric value")
    if not metrics:
        raise ResultImportError("selected scorer has no scalar metrics")

    return import_public_payload({
        "recorded_at": recorded_at,
        "result": {
            "run_id": _fixture(run_id, "run_id"),
            "adapter_id": "import.inspect-ai.synthetic-aggregate",
            "adapter_revision": FORMAT_REVISION,
            "status": "completed",
            "subject": {
                "model_id": model, "model_revision": model_revision, "backend": backend,
                "task_id": task_id, "task_name": task, "task_version": version,
                "eval_id": log_id, "source_run_id": log_run_id,
                "score_name": score_name, "scorer_id": scorer, "reducer": reducer,
                "total_sample_count": total, "completed_sample_count": completed,
                "logged_sample_count": logged, "accepted_sample_count": accepted,
                "scored_sample_count": scored, "unscored_sample_count": unscored,
            },
            "metrics": metrics,
            "receipts": {
                "metric_declarations": definitions,
                "format_fixture_only": True, "historical_execution_verified": False,
                "comparable": False, "source_log_status": "success",
                "model_revision_backend_origin": "caller-declared-fixture",
                "scorer_parameter_values_retained": False,
            },
            "output_reference": "sha256:" + hashlib.sha256(raw).hexdigest(),
        },
        "provenance": {
            "source": "locally fabricated format fixture",
            "source_id": SOURCE_ID, "source_revision": SOURCE_REVISION,
            "source_ref": SOURCE_REF, "observed_at": observed_at,
            "classification": "synthetic-format-fixture",
            "method": "offline selected-score conversion",
            "limitations": [
                "Reviewed source pin identifies the format, not fixture execution.",
                "Completed means import completed, not model execution.",
                "Only one selected scorer entry is imported; headline is not a score.",
                "Null counts are unknown; no sample reconstruction.",
                "Scorer, reducer, metric names and model revision are declarations.",
                "No raw samples, task code, parameters or model configuration retained.",
                "Not independently scoreable, comparable or publication qualified.",
            ],
        },
    }, store, registry)
