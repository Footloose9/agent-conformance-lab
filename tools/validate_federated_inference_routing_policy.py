#!/usr/bin/env python3
"""Validate the federated inference policy and its protected production lane."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "registry" / "federated-inference-routing-policy-v1.json"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "openai-production-candidate-r001.yml"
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

    if policy.get("schema") != "public-integrity.federated-inference-routing-policy.v1":
        errors.append("unexpected policy schema")
    activation = policy.get("activation") or {}
    expected_activation = {
        "automatic_schedule": False,
        "require_explicit_dispatch": True,
        "repository_mutation_authority": False,
        "protected_main_direct_write": False,
        "side_effects": "scoped_candidate_branch_and_pull_request",
    }
    for key, expected in expected_activation.items():
        if activation.get(key) != expected:
            errors.append(f"activation.{key} must equal {expected!r}")

    lane = policy.get("production_lane") or {}
    expected_lane = {
        "status": "enabled_scoped_candidate_lane",
        "workflow": ".github/workflows/openai-production-candidate-r001.yml",
        "mode": "model_candidate_to_deterministic_validation_to_scoped_branch_to_pull_request",
        "model_authority": "generate_candidate_and_sanitized_evidence_only",
        "protected_ref": "main",
        "protected_ref_direct_write": False,
        "automatic_merge": False,
        "allowed_output_root": "evidence/openai-production/",
    }
    for key, expected in expected_lane.items():
        if lane.get(key) != expected:
            errors.append(f"production_lane.{key} must equal {expected!r}")
    required_gates = set(lane.get("required_gates") or [])
    for gate in (
        "explicit_workflow_dispatch",
        "OPENAI_API_KEY_presence_check",
        "structured_output",
        "independent_deterministic_evaluator",
        "negative_control_rejection",
        "typed_result_validation",
        "normalized_trace_validation",
        "allowlisted_evidence_path",
        "non_fast_forward_branch_push",
        "pull_request_readback",
    ):
        if gate not in required_gates:
            errors.append(f"missing production gate: {gate}")

    routes = {item.get("id"): item for item in policy.get("route_order") or []}
    luna = routes.get("workspace-codex") or {}
    if luna.get("model") != "gpt-5.6-luna" or luna.get("reasoning_effort") != "high":
        errors.append("workspace Codex route is not Luna high")
    grant = routes.get("openai-platform-grant") or {}
    if grant.get("model") != "gpt-5.6-luna" or grant.get("reasoning_effort") != "high":
        errors.append("OpenAI grant route is not Luna high")
    if (grant.get("last_probe") or {}).get("outcome") != "SUCCESS":
        errors.append("OpenAI grant route does not have a successful last probe")
    deepseek = routes.get("openrouter-paid-deepseek") or {}
    if deepseek.get("coequal_paid_route") is not False:
        errors.append("DeepSeek must not be marked coequal with the Luna-primary route")
    if deepseek.get("fallback_role") != "only_when_primary_routes_are_unavailable_or_explicitly_selected":
        errors.append("DeepSeek fallback role is not explicit")

    controls = policy.get("controls") or {}
    if controls.get("model_direct_repository_mutation") != "forbidden":
        errors.append("model direct repository mutation must remain forbidden")
    if controls.get("deterministic_scoped_pr_creation") != "allowed":
        errors.append("deterministic scoped PR creation must be allowed")
    if controls.get("automatic_merge") is not False:
        errors.append("automatic merge must remain disabled")

    if not WORKFLOW_PATH.is_file():
        errors.append(f"missing production workflow: {WORKFLOW_PATH}")
    else:
        workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
        for marker in (
            "workflow_dispatch:",
            "gpt-5.6-luna",
            "contents: write",
            "pull-requests: write",
            "OPENAI_API_KEY",
            "git push --set-upstream origin",
            "git merge-base --is-ancestor",
            "gh pr create",
            "python tools/validate_run_result.py",
            "python tools/validate_trace_event.py",
            "evidence/openai-production/",
        ):
            if marker not in workflow:
                errors.append(f"production workflow missing marker: {marker}")
        if "refs/heads/main" in workflow and "git push" in workflow:
            errors.append("production workflow appears to push main directly")

    return {
        "valid": not errors,
        "errors": errors,
        "luna_primary": "gpt-5.6-luna",
        "reasoning_effort": "high",
        "production_workflow": str(WORKFLOW_PATH.relative_to(ROOT)),
        "protected_ref": "main",
    }


if __name__ == "__main__":
    result = validate()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["valid"] else 1)
