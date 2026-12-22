"""Offline A2A qualification-envelope validation.

This module validates the Lab's declared A2A evidence boundary without
contacting an endpoint, loading the TCK, using credentials, or claiming
protocol conformance. It is a deterministic fixture for transport,
requirement-level, and expected-failure bookkeeping.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

A2A_FIXTURE_SCHEMA_VERSION = "agent-conformance-lab.a2a-qualification-fixture.v1"
ALLOWED_TRANSPORTS = frozenset({"grpc", "json-rpc", "http+json"})
ALLOWED_REQUIREMENT_LEVELS = frozenset({"MUST", "SHOULD", "MAY"})
ALLOWED_OUTCOMES = frozenset(
    {"pass", "expected_failure", "unexpected_failure", "not_run"}
)


def _require_nonempty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string")
    return value


def validate_fixture(value: Mapping[str, Any]) -> None:
    """Fail closed on malformed or live-execution-capable fixtures."""
    if not isinstance(value, Mapping):
        raise ValueError("A2A fixture must be an object")

    required = {
        "schema_version",
        "protocol_revision",
        "tck_revision",
        "transport",
        "network_accessed",
        "evidence_classification",
        "scenarios",
    }
    missing = required - set(value)
    unknown = set(value) - required
    if missing:
        raise ValueError(f"A2A fixture is missing fields: {sorted(missing)}")
    if unknown:
        raise ValueError(f"A2A fixture has unknown fields: {sorted(unknown)}")

    if value["schema_version"] != A2A_FIXTURE_SCHEMA_VERSION:
        raise ValueError("unsupported A2A fixture schema")
    _require_nonempty_string(value["protocol_revision"], "protocol_revision")
    _require_nonempty_string(value["tck_revision"], "tck_revision")

    transport = _require_nonempty_string(value["transport"], "transport")
    if transport not in ALLOWED_TRANSPORTS:
        raise ValueError(f"unsupported A2A transport: {transport}")
    if value["network_accessed"] is not False:
        raise ValueError("offline A2A fixture must declare network_accessed=false")
    if value["evidence_classification"] != "synthetic-contract-fixture":
        raise ValueError("A2A fixture must be classified as synthetic-contract-fixture")

    scenarios = value["scenarios"]
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("A2A fixture scenarios must be a nonempty list")

    seen_ids: set[str] = set()
    for scenario in scenarios:
        if not isinstance(scenario, Mapping):
            raise ValueError("each A2A scenario must be an object")
        required_scenario = {"scenario_id", "requirement_level", "outcome"}
        optional_scenario = {"failure_code", "reason"}
        missing_scenario = required_scenario - set(scenario)
        unknown_scenario = set(scenario) - required_scenario - optional_scenario
        if missing_scenario:
            raise ValueError(
                f"A2A scenario is missing fields: {sorted(missing_scenario)}"
            )
        if unknown_scenario:
            raise ValueError(
                f"A2A scenario has unknown fields: {sorted(unknown_scenario)}"
            )

        scenario_id = _require_nonempty_string(
            scenario["scenario_id"], "scenario_id"
        )
        if scenario_id in seen_ids:
            raise ValueError(f"duplicate A2A scenario_id: {scenario_id}")
        seen_ids.add(scenario_id)

        requirement_level = _require_nonempty_string(
            scenario["requirement_level"], "requirement_level"
        )
        if requirement_level not in ALLOWED_REQUIREMENT_LEVELS:
            raise ValueError(
                f"unsupported A2A requirement level: {requirement_level}"
            )

        outcome = _require_nonempty_string(scenario["outcome"], "outcome")
        if outcome not in ALLOWED_OUTCOMES:
            raise ValueError(f"unsupported A2A scenario outcome: {outcome}")

        has_failure_code = "failure_code" in scenario
        has_reason = "reason" in scenario
        if outcome in {"expected_failure", "unexpected_failure"}:
            if not has_failure_code:
                raise ValueError(
                    f"{outcome} scenarios require failure_code"
                )
            _require_nonempty_string(scenario["failure_code"], "failure_code")
        elif has_failure_code:
            raise ValueError(
                f"failure_code is only valid for failure outcomes: {scenario_id}"
            )

        if outcome == "not_run":
            if not has_reason:
                raise ValueError("not_run scenarios require reason")
            _require_nonempty_string(scenario["reason"], "reason")
        elif has_reason:
            raise ValueError(
                f"reason is only valid for not_run scenarios: {scenario_id}"
            )


def load_fixture(path: str | Path) -> dict[str, Any]:
    """Load and validate one offline A2A qualification fixture."""
    fixture_path = Path(path)
    value = json.loads(fixture_path.read_text(encoding="utf-8"))
    validate_fixture(value)
    return dict(value)


def summarize_fixture(value: Mapping[str, Any]) -> dict[str, Any]:
    """Return typed bookkeeping without asserting protocol conformance."""
    validate_fixture(value)

    counts: dict[str, dict[str, int]] = {
        level: {outcome: 0 for outcome in sorted(ALLOWED_OUTCOMES)}
        for level in sorted(ALLOWED_REQUIREMENT_LEVELS)
    }
    for scenario in value["scenarios"]:
        counts[scenario["requirement_level"]][scenario["outcome"]] += 1

    unexpected_failures = sum(
        bucket["unexpected_failure"] for bucket in counts.values()
    )
    not_run = sum(bucket["not_run"] for bucket in counts.values())

    return {
        "schema_version": A2A_FIXTURE_SCHEMA_VERSION,
        "protocol_revision": value["protocol_revision"],
        "tck_revision": value["tck_revision"],
        "transport": value["transport"],
        "network_accessed": False,
        "status": (
            "offline_fixture_review_required"
            if unexpected_failures
            else "offline_fixture_pass"
        ),
        "run_completeness": "incomplete" if not_run else "complete",
        "unexpected_failure_count": unexpected_failures,
        "counts": counts,
        "protocol_conformance": "not_established",
        "comparable": False,
    }
