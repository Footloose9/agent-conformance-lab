#!/usr/bin/env python3
"""Validate the durable OpenRouter routing registration without network access."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "registry" / "openrouter-routing-policy-v1.json"
REQUIRED_WORKFLOWS = (
    ROOT / ".github" / "workflows" / "openrouter-paid-qualification-r001.yml",
    ROOT / ".github" / "workflows" / "openrouter-selected-repeatability-r002.yml",
)
SECRET_PATTERN = re.compile(r"(?:sk-or-v1-|sk-[A-Za-z0-9])")


def validate() -> dict:
    errors: list[str] = []
    if not POLICY_PATH.is_file():
        return {"valid": False, "errors": [f"missing policy: {POLICY_PATH}"]}

    raw = POLICY_PATH.read_text(encoding="utf-8")
    if SECRET_PATTERN.search(raw):
        errors.append("policy contains a secret-like token")
    try:
        policy = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {"valid": False, "errors": [f"invalid policy JSON: {exc}"]}

    if policy.get("schema") != "public-integrity.openrouter-routing-policy.v1":
        errors.append("unexpected policy schema")
    if policy.get("provider") != "openrouter":
        errors.append("provider must be openrouter")

    activation = policy.get("activation") or {}
    expected_activation = {
        "mode": "registration_only",
        "execution": "explicit_workflow_dispatch",
        "automatic_schedule": False,
        "repository_mutation_authority": False,
        "side_effects": "inference_receipts_only",
    }
    for key, expected in expected_activation.items():
        if activation.get(key) != expected:
            errors.append(f"activation.{key} must equal {expected!r}")

    controls = policy.get("route_controls") or {}
    expected_controls = {
        "allow_fallbacks": False,
        "require_parameters": True,
        "require_structured_outputs": True,
        "hard_budget_per_model_usd": "0.25",
        "benchmark_scope": "synthetic public evidence only",
    }
    for key, expected in expected_controls.items():
        if controls.get(key) != expected:
            errors.append(f"route_controls.{key} must equal {expected!r}")

    candidates = policy.get("candidates") or []
    preferred = [
        item for item in candidates
        if item.get("role") == "preferred_paid_candidate"
    ]
    if len(preferred) != 1:
        errors.append("exactly one preferred paid candidate is required")
    else:
        item = preferred[0]
        if item.get("model") != "deepseek/deepseek-v4.1-flash-1214":
            errors.append("DeepSeek V4.1 Flash must remain the preferred paid candidate")
        if item.get("selection_default_for") != "manual_paid_inference":
            errors.append("preferred candidate must be manual-paid-inference only")

    comparison = [
        item for item in candidates
        if item.get("role") == "qualified_comparison_candidate"
    ]
    if len(comparison) != 1:
        errors.append("exactly one qualified comparison candidate is required")
    elif comparison[0].get("model") != "thinkingmachines/inkling-2-small":
        errors.append("Inkling 2 Small must remain the qualified comparison candidate")

    for item in candidates:
        if item.get("qualification_status") != "qualified":
            errors.append(f"candidate is not qualified: {item.get('model')}")
        for field in ("qualification_receipt", "repeatability_receipt"):
            receipt = ROOT / str(item.get(field, ""))
            if not receipt.is_file():
                errors.append(f"missing {field} for {item.get('model')}: {receipt}")

    for workflow in REQUIRED_WORKFLOWS:
        if not workflow.is_file():
            errors.append(f"missing required workflow: {workflow}")

    ineligible = policy.get("ineligible_candidates") or []
    statuses = {item.get("model"): item.get("status") for item in ineligible}
    if statuses.get("openai/gpt-oss-20b") != "not_qualified":
        errors.append("GPT-OSS 20B must remain not_qualified")
    if statuses.get("openai/gpt-oss-120b") != "unqualified_pending_retest":
        errors.append("GPT-OSS 120B must remain pending retest")

    return {
        "valid": not errors,
        "errors": errors,
        "preferred_paid_candidate": preferred[0]["model"] if preferred else None,
        "qualified_comparison_candidate": comparison[0]["model"] if comparison else None,
        "candidate_count": len(candidates),
        "workflow_count": len(REQUIRED_WORKFLOWS),
    }


if __name__ == "__main__":
    result = validate()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["valid"] else 1)
