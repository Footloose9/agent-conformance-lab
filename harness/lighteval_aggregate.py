"""Offline, single-task LightEval format probe for authored synthetic fixtures."""
from __future__ import annotations

import hashlib
import re

from .aggregate_format import (
    _identifier, _integer, _number, _object, parse_aggregate,
)
from .benchmark_source_registry import BenchmarkSourceRegistry
from .import_results import ResultImportError, import_public_payload
from .result_store import AppendOnlyResultStore
from .provenance import find_secret_paths

SOURCE_ID = "upstream.huggingface.lighteval"
SOURCE_REVISION = "b97a6533bec22c4184b88526366fdf5d73d502c9"
SOURCE_REF = "https://github.com/huggingface/lighteval"
FORMAT_REVISION = "synthetic-aggregate-r1"
_TASK = re.compile(r"(fixture-[A-Za-z0-9][A-Za-z0-9_.:-]{0,95})\|(0|[1-9][0-9]{0,5})")
_METRIC = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:@/-]{0,127}")


def _metric_name(value):
    if not isinstance(value, str) or not _METRIC.fullmatch(value):
        raise ResultImportError("metric name must be a bounded identifier")
    return value


def _declared_count(value, label):
    # The pinned task dataclass uses -1 to mean its count was not populated.
    if value is None or (type(value) is int and value == -1):
        return None
    return _integer(value, label)


def import_synthetic_aggregate(
    raw: bytes,
    store: AppendOnlyResultStore,
    registry: BenchmarkSourceRegistry,
    *,
    task: str,
    run_id: str,
    observed_at: str,
    recorded_at: str,
    model_revision: str,
    backend: str,
) -> str:
    """Record one locally fabricated LightEval task, not a real execution.

    Model revision and backend are explicit caller declarations; the pinned
    base model config does not establish either. Their values are not inferred.
    """
    document = parse_aggregate(raw)
    secret_paths = find_secret_paths(document)
    if secret_paths:
        raise ResultImportError(
            "credential-like fields are not permitted: " + ", ".join(secret_paths)
        )
    general = _object(document.get("config_general"), "config_general")
    if general.get("lighteval_sha") != SOURCE_REVISION:
        raise ResultImportError("unsupported declared upstream revision")
    model = _identifier(general.get("model_name"), "model_name")
    if not model.startswith("fixture-"):
        raise ResultImportError("only synthetic fixture identities are admitted")
    config_model = _object(general.get("model_config"), "model_config")
    if config_model.get("model_name") != model:
        raise ResultImportError("model identity mismatch")
    revision = _identifier(model_revision, "declared model_revision")
    backend = _identifier(backend, "declared backend")
    if not revision.startswith("fixture-") or not backend.startswith("fixture-"):
        raise ResultImportError("only synthetic revision/backend declarations are admitted")

    if not isinstance(task, str):
        raise ResultImportError("task must be a fixture task/fewshot key")
    match = _TASK.fullmatch(task)
    if not match or "_average" in match.group(1):
        raise ResultImportError("only individual fixture task/fewshot rows are admitted")
    task_name, shots_text = match.groups()
    shots = int(shots_text)
    results = _object(document.get("results"), "results")
    if task not in results:
        raise ResultImportError("task/fewshot identity is missing from results")
    configs = _object(document.get("config_tasks"), "config_tasks")
    if task not in configs:
        raise ResultImportError("task/fewshot identity is missing from config_tasks")
    row = _object(results.get(task), "task result")
    config = _object(configs.get(task), "task config")
    if config.get("name") != task_name or _integer(config.get("num_fewshots"), "num_fewshots") != shots:
        raise ResultImportError("task/fewshot identity mismatch")
    seeds = _integer(general.get("num_fewshot_seeds"), "num_fewshot_seeds")
    if seeds != 1:
        raise ResultImportError("only single-seed fixture runs are admitted")
    limit = general.get("max_samples")
    if limit is not None:
        raise ResultImportError("limited fixture runs are outside this format probe")

    version = _integer(config.get("version"), "task config version")
    versions = _object(document.get("versions", {}), "versions")
    if task in versions and _integer(versions[task], "reported task version") != version:
        raise ResultImportError("task version mismatch")
    original = _declared_count(config.get("original_num_docs"), "original_num_docs")
    effective = _declared_count(config.get("effective_num_docs"), "effective_num_docs")
    if original is not None and effective is not None and (effective == 0 or original != effective):
        raise ResultImportError("only complete nonempty declared counts are admitted")
    if original == 0 or effective == 0:
        raise ResultImportError("empty fixture count")

    specs = config.get("metrics")
    if not isinstance(specs, list) or not specs:
        raise ResultImportError("metrics must declare scalar metric specifications")
    definitions = {}
    for spec in specs:
        spec = _object(spec, "metric specification")
        name = _metric_name(spec.get("metric_name"))
        if name.endswith("_stderr") or name in definitions:
            raise ResultImportError("duplicate or reserved metric definition")
        direction = spec.get("higher_is_better")
        if type(direction) is not bool:
            raise ResultImportError("metric direction must be explicit")
        # Callable names are declarations, not executable or verified scorer identities.
        definitions[name] = {
            "higher_is_better": direction,
            "sample_level_fn": _identifier(spec.get("sample_level_fn"), "sample_level_fn"),
            "corpus_level_fn": _identifier(spec.get("corpus_level_fn"), "corpus_level_fn"),
        }

    metrics = {}
    missing_uncertainty = []
    for key, value in row.items():
        key = _metric_name(key)
        if key.endswith("_stderr"):
            base = key[:-len("_stderr")]
            if base not in definitions or base not in row:
                raise ResultImportError("orphan standard error")
            if _number(value, "standard error") < 0:
                raise ResultImportError("negative standard error")
        elif key not in definitions:
            raise ResultImportError("undeclared scalar metric")
        metrics[key] = _number(value, "metric")
    for name in definitions:
        if name not in metrics:
            raise ResultImportError("declared metric missing from selected result")
        if name + "_stderr" not in metrics:
            missing_uncertainty.append(name + "_stderr")

    return import_public_payload({
        "recorded_at": recorded_at,
        "result": {
            "run_id": _identifier(run_id, "run_id"),
            "adapter_id": "import.lighteval.synthetic-aggregate",
            "adapter_revision": FORMAT_REVISION,
            "status": "completed",
            "subject": {
                "model_id": model,
                "model_revision": revision,
                "backend": backend,
                "task_id": task_name,
                "task_result_key": task,
                "task_version": version,
                "fewshot_count": shots,
                "fewshot_seed_count": seeds,
                "original_sample_count": original,
                "effective_sample_count": effective,
            },
            "metrics": metrics,
            "receipts": {
                "metric_declarations": definitions,
                "uncertainty_unavailable": sorted(missing_uncertainty),
                "model_revision_backend_origin": "caller-declared-fixture",
                "task_version_origin": "config-and-versions" if task in versions else "config-only",
                "sample_count_status": "declared-complete" if original is not None and effective is not None else "incomplete-declaration",
                "format_fixture_only": True,
                "historical_execution_verified": False,
                "comparable": False,
            },
            "output_reference": "sha256:" + hashlib.sha256(raw).hexdigest(),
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
                "The revision identifies the reviewed format, not the origin of the fixture.",
                "Completed means import completed, not model execution.",
                "Only the selected task/fewshot row is imported; suite and group averages are excluded.",
                "Unknown counts are not inferred from hashes or padding summaries.",
                "Model revision and backend are caller declarations; scorer names are not verified identities.",
                "Not independently scoreable or comparable; raw configuration and details are not retained.",
            ],
        },
    }, store, registry)
