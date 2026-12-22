"""Offline Harbor single-trial result/lock probe for authored fixtures."""
from __future__ import annotations

from datetime import datetime
import hashlib
import re
from uuid import UUID
from typing import Any

from .aggregate_format import _identifier, _integer, _number, _object, parse_aggregate
from .benchmark_source_registry import BenchmarkSourceRegistry
from .import_results import ResultImportError, import_public_payload
from .result_store import AppendOnlyResultStore

SOURCE_ID = "upstream.harbor.harbor"
SOURCE_REVISION = "b5c037049787823c6cd68e804bc84197916e56a7"
SOURCE_REF = "https://github.com/harbor-framework/harbor"
FORMAT_REVISION = "synthetic-trial-v1-lock-v2-r1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_CHECKSUM = re.compile(r"[0-9a-f]{64}")


def _fixture(value: Any, label: str) -> str:
    value = _identifier(value, label)
    if not value.startswith("fixture-") or "/" in value:
        raise ResultImportError("only bounded synthetic fixture identifiers admitted")
    return value


def _timestamp(value: Any) -> datetime:
    try:
        if not isinstance(value, str):
            raise ValueError
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.utcoffset() is None:
            raise ValueError
        return parsed
    except (TypeError, ValueError) as error:
        raise ResultImportError("trial timestamps must be explicit timezone-aware ISO dates") from error


def _hash(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def import_synthetic_trial(
    raw_result: bytes, raw_lock: bytes, store: AppendOnlyResultStore,
    registry: BenchmarkSourceRegistry, *, run_id: str, observed_at: str,
    recorded_at: str, model_revision: str, backend: str,
) -> str:
    """Admit one authored package-task result with a consistent declared lock.

    The result/lock are deliberately not loaded through Harbor and neither
    authenticates actual execution. No tasks or environments are retrieved.
    """
    result, lock = parse_aggregate(raw_result), parse_aggregate(raw_lock)
    if (_integer(result.get("schema_version", 1), "result version") != 1
            or _integer(lock.get("schema_version"), "lock version") != 2):
        raise ResultImportError("unsupported result/lock schema versions")
    if (result.get("step_results") not in (None, [])
            or result.get("exception_info") is not None or result.get("reward_valid") is not True):
        raise ResultImportError("only exception-free single-step declared-valid rewards admitted")
    if _timestamp(result.get("finished_at")) < _timestamp(result.get("started_at")):
        raise ResultImportError("trial completion precedes start")
    try:
        trial_id = str(UUID(result["id"]))
        if result["id"] != trial_id:
            raise ValueError
    except (KeyError, ValueError, TypeError, AttributeError) as error:
        raise ResultImportError("trial must declare a canonical UUID") from error

    cfg = _object(result.get("config"), "trial config")
    if _integer(cfg.get("schema_version", 1), "config version") != 1:
        raise ResultImportError("unsupported config version")
    for item in (cfg, lock):
        if (item.get("install_only", False) is not False or item.get("source_trial") is not None
                or item.get("user_agent") is not None):
            raise ResultImportError("install-only, regrade and user-agent fixtures are excluded")
    trial_name = _fixture(result.get("trial_name"), "trial name")
    if cfg.get("trial_name") != trial_name:
        raise ResultImportError("trial name mismatch")
    task = _object(result.get("task_id"), "package task id")
    org, name = _fixture(task.get("org"), "org"), _fixture(task.get("name"), "task name")
    task_id = org + "/" + name
    if _fixture(result.get("task_name"), "result task name") != name:
        raise ResultImportError("task name mismatch")
    digest = task.get("ref")
    legacy_checksum = result.get("task_checksum")
    if (not isinstance(digest, str) or not _DIGEST.fullmatch(digest)
            or not isinstance(legacy_checksum, str) or not _CHECKSUM.fullmatch(legacy_checksum)):
        raise ResultImportError("task digest and legacy checksum required")
    config_task = _object(cfg.get("task"), "config task")
    lock_task = _object(lock.get("task"), "lock task")
    if (config_task.get("name") != task_id or config_task.get("ref") != digest
            or config_task.get("path") is not None or config_task.get("git_url") is not None
            or lock_task.get("type") != "package" or lock_task.get("name") != task_id
            or lock_task.get("digest") != digest):
        raise ResultImportError("package task identity and lock digest mismatch")
    task_version = lock_task.get("version")
    if task_version is not None:
        task_version = _identifier(task_version, "declared task version")

    agent = _object(result.get("agent_info"), "agent info")
    agent_name = _fixture(agent.get("name"), "agent name")
    agent_version = _fixture(agent.get("version"), "agent version")
    model = _object(agent.get("model_info"), "model info")
    model_name = _fixture(model.get("name"), "model name")
    provider = model.get("provider")
    model_id = model_name if provider is None else _fixture(provider, "provider") + "/" + model_name
    for item in (cfg, lock):
        settings = _object(item.get("agent"), "agent config")
        if settings.get("name") != agent_name or settings.get("model_name") != model_id:
            raise ResultImportError("agent or model identity mismatch")
    mode = result.get("verifier_environment_mode")
    if mode not in ("shared", "separate"):
        raise ResultImportError("explicit single-step verifier environment mode required")
    if _object(lock.get("verifier"), "lock verifier").get("environment_mode") != mode:
        raise ResultImportError("verifier environment mode mismatch")
    for item in (cfg, lock):
        if _object(item.get("verifier"), "verifier config").get("disable", False) is not False:
            raise ResultImportError("disabled verifier")

    rewards = _object(_object(result.get("verifier_result"), "verifier result").get("rewards"), "rewards")
    if not rewards:
        raise ResultImportError("at least one declared reward required")
    metrics = {"reward." + _identifier(key, "reward name"): _number(value, "reward")
               for key, value in rewards.items()}
    context = {} if result.get("agent_result") is None else _object(result["agent_result"], "agent result")
    usage = {}
    for key in ("n_input_tokens", "n_cache_tokens", "n_output_tokens"):
        if context.get(key) is not None:
            usage[key] = _integer(context[key], key)
    if usage.get("n_cache_tokens", 0) > usage.get("n_input_tokens", float("inf")):
        raise ResultImportError("cached tokens exceed total input tokens")
    if context.get("cost_usd") is not None:
        cost = _number(context["cost_usd"], "cost_usd")
        if cost < 0:
            raise ResultImportError("negative declared cost")
        usage["cost_usd"] = cost
    metrics.update({"usage." + key: value for key, value in usage.items()})

    return import_public_payload({
        "recorded_at": recorded_at,
        "result": {
            "run_id": _fixture(run_id, "run_id"),
            "adapter_id": "import.harbor.synthetic-trial", "adapter_revision": FORMAT_REVISION,
            "status": "completed",
            "subject": {
                "task_id": task_id, "task_revision": digest, "task_version": task_version,
                "trial_id": trial_id, "agent_id": agent_name, "agent_revision": agent_version,
                "model_id": model_id, "model_revision": _fixture(model_revision, "model revision"),
                "backend": _fixture(backend, "backend"), "verifier_environment_mode": mode,
            },
            "metrics": metrics,
            "receipts": {
                "legacy_task_checksum": legacy_checksum, "declared_task_lock_digest": digest,
                "lock_document_sha256": _hash(raw_lock), "format_fixture_only": True,
                "historical_execution_verified": False, "comparable": False,
                "declared_reward_valid": True,
                "missing_usage_fields": sorted(set(("n_input_tokens", "n_cache_tokens", "n_output_tokens", "cost_usd")) - usage.keys()),
                "input_tokens_include_cache": True,
            },
            "output_reference": _hash(raw_result),
        },
        "provenance": {
            "source": "locally fabricated format fixture", "source_id": SOURCE_ID,
            "source_revision": SOURCE_REVISION, "source_ref": SOURCE_REF,
            "observed_at": observed_at, "classification": "synthetic-format-fixture",
            "method": "offline single trial and lock conversion",
            "limitations": [
                "The source pin identifies the reviewed format, not execution.",
                "Declared result and lock agreement is not package-content or runtime proof.",
                "Rewards and usage are separately namespaced; no aggregation or comparison.",
                "Unknown usage remains absent; completed means import completed.",
                "No task, agent, model, environment, verifier or raw configuration was executed or retained.",
            ],
        },
    }, store, registry)
