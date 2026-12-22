"""Read-only evidence scorecard; no comparison or publication qualification."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Mapping

from .adapter_contract import RunStatus
from .result_store import AppendOnlyResultStore, ResultStoreError

SCHEMA = "agent-conformance-lab.scorecard.v1"
_SUBJECT_FIELDS = (
    "subject_id", "source_revision", "model_id", "model_revision", "backend",
    "task_id", "task_name", "task_result_key", "task_revision", "score_name",
    "scorer_id", "scorer_revision", "reducer",
    "agent_id", "agent_revision", "trial_id", "verifier_environment_mode",
)
_SUBJECT_COUNT_FIELDS = (
    "fewshot_count", "fewshot_seed_count", "original_sample_count",
    "effective_sample_count", "total_sample_count", "completed_sample_count",
    "logged_sample_count", "accepted_sample_count", "scored_sample_count",
    "unscored_sample_count",
)
_EVALUATION_FIELDS = ("task_id", "task_revision", "scorer_id", "scorer_revision")


def _declared_fields(value: Mapping[str, Any], fields: tuple[str, ...]) -> dict:
    return {name: value[name] if isinstance(value.get(name), str)
            and value[name].strip() else None for name in fields}


def _subject(value: Mapping[str, Any]) -> dict:
    fields = _declared_fields(value, _SUBJECT_FIELDS)
    version = value.get("task_version")
    fields["task_version"] = version if (
        (type(version) is int and version >= 0)
        or (isinstance(version, str) and version.strip())
    ) else None
    for field in _SUBJECT_COUNT_FIELDS:
        count = value.get(field)
        fields[field] = count if type(count) is int and count >= 0 else None
    return fields


def _metrics(value: Any) -> dict:
    if not isinstance(value, Mapping):
        raise ResultStoreError("scorecard metrics must be an object")
    for name, metric in value.items():
        if (not isinstance(name, str) or not name.strip()
                or isinstance(metric, bool) or not isinstance(metric, (int, float))
                or (isinstance(metric, float) and not math.isfinite(metric))):
            raise ResultStoreError("scorecard requires finite numeric metrics")
    return dict(sorted(value.items()))


def _evaluation(provenance: Mapping[str, Any]) -> dict | None:
    if "execution_binding" not in provenance:
        return None
    binding = provenance["execution_binding"]
    if not isinstance(binding, Mapping) or binding.get("revision") != "content-v1":
        raise ResultStoreError("unsupported execution binding")
    evaluation = binding.get("evaluation")
    if not isinstance(evaluation, Mapping):
        raise ResultStoreError("invalid declared evaluation")
    fields = _declared_fields(evaluation, _EVALUATION_FIELDS)
    scoreable = evaluation.get("scoreable")
    if any(value is None for value in fields.values()) or not isinstance(scoreable, bool):
        raise ResultStoreError("invalid declared evaluation identity or scoreability")
    metrics = _metrics(evaluation.get("metrics"))
    if not scoreable and metrics:
        raise ResultStoreError("unscoreable evaluation declares metrics")
    return {**fields, "declared_scoreable": scoreable, "declared_metrics": metrics,
            "independently_verified": False}


def build_scorecard(path: str | Path, *, expected_tip: str | None = None) -> dict:
    """Project the complete store in chain order; no ranking or metric aggregation.

    A matching optional tip detects truncation relative to an independently held
    pin. Neither a matching tip nor a valid chain establishes authentic execution.
    """
    path = Path(path)
    if not path.is_file():
        raise ResultStoreError("scorecard requires an existing result store file")
    records = list(AppendOnlyResultStore(path).read())
    tip = records[-1]["record_id"] if records else None
    if expected_tip is not None and expected_tip != tip:
        raise ResultStoreError("result store tip differs from expected pin")
    rows, counts = [], {status.value: 0 for status in RunStatus}
    for record in records:
        result, provenance = record["result"], record["provenance"]
        status = result["status"]
        counts[status] += 1
        rows.append({
            "record_id": record["record_id"],
            "run_id": result["run_id"],
            "adapter_id": result["adapter_id"],
            "adapter_revision": result["adapter_revision"],
            "source": provenance["source"],
            "source_id": _declared_fields(provenance, ("source_id",))["source_id"],
            "source_revision": provenance["source_revision"],
            "classification": provenance["classification"],
            "recorded_at": record["recorded_at"],
            "observed_at": provenance["observed_at"],
            "subject": _subject(result.get("subject", {})),
            "status": status,
            "failure_count": len(result.get("failures", [])),
            "reported_metrics": _metrics(result.get("metrics", {})),
            "evaluation": _evaluation(provenance),
        })
    return {
        "schema": SCHEMA,
        "chain_tip": tip,
        "expected_tip_matched": True if expected_tip is not None else None,
        "record_count": len(rows),
        "status_counts": counts,
        "comparison_qualified": False,
        "publication_qualified": False,
        "records": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path)
    parser.add_argument("--expected-tip")
    args = parser.parse_args()
    try:
        report = build_scorecard(args.store, expected_tip=args.expected_tip)
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    except (ResultStoreError, OSError, ValueError) as error:
        parser.exit(1, f"scorecard: {error}\n")


if __name__ == "__main__":
    main()
