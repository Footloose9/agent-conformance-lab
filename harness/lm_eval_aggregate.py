"""Offline format probe for lm-evaluation-harness aggregate JSON.

Only explicitly declared synthetic fixtures are admitted by this revision.
No upstream package, dataset, model, or result is downloaded or executed.
"""
from __future__ import annotations

import hashlib

from .aggregate_format import _identifier, _integer, _number, _object, parse_aggregate
from .benchmark_source_registry import BenchmarkSourceRegistry
from .import_results import ResultImportError, import_public_payload
from .result_store import AppendOnlyResultStore
from .provenance import find_secret_paths

SOURCE_ID = "upstream.eleutherai.lm-evaluation-harness"
SOURCE_REVISION = "2b2c5eab4806f2f54d4131289a6eadb01eb50d69"
SOURCE_REF = "https://github.com/EleutherAI/lm-evaluation-harness"
FORMAT_REVISION = "synthetic-aggregate-r1"
BENCHMARK_ID = "lm-evaluation-harness.aggregate-fixture"
BENCHMARK_REVISION = FORMAT_REVISION
SCORER_ID = "declared-metric-row"
SCORER_REVISION = "r1"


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
    document = parse_aggregate(raw)
    secret_paths = find_secret_paths(document)
    if secret_paths:
        raise ResultImportError(
            "credential-like fields are not permitted: " + ", ".join(secret_paths)
        )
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
    results = _object(document.get("results"), "results")
    if task not in results:
        raise ResultImportError("task identity is missing")
    for alternate_key, alternate_row in results.items():
        if alternate_key != task and isinstance(alternate_row, dict):
            if alternate_row.get("name") == task:
                raise ResultImportError("task identity is ambiguous")
    row = _object(results.get(task), "task result")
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
                "benchmark_id": BENCHMARK_ID,
                "benchmark_revision": BENCHMARK_REVISION,
                "scorer_id": SCORER_ID,
                "scorer_revision": SCORER_REVISION,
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
