#!/usr/bin/env python3
"""Validate federated inference routing, schedule bounds, and protected publication."""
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
    for key, expected in {
        "automatic_schedule": True,
        "require_explicit_dispatch": False,
        "require_explicit_authorization": True,
        "repository_mutation_authority": False,
        "protected_main_direct_write": False,
        "side_effects": "scoped_candidate_branch_and_pull_request",
    }.items():
        if activation.get(key) != expected:
            errors.append(f"activation.{key} must equal {expected!r}")

    lane = policy.get("production_lane") or {}
    for key, expected in {
        "status": "enabled_scoped_candidate_lane",
        "workflow": ".github/workflows/openai-production-candidate-r001.yml",
        "schedule_utc": "0 7 * * *",
        "mode": "model_candidate_to_deterministic_validation_to_scoped_branch_to_pull_request",
        "model_authority": "generate_candidate_and_sanitized_evidence_only",
        "protected_ref": "main",
        "protected_ref_direct_write": False,
        "automatic_merge": False,
        "scheduled_run_idempotence_key": "utc_calendar_date",
        "scheduled_run_limit": "one_candidate_request_per_utc_calendar_date",
        "scheduled_grant_route": "openai-platform-grant",
        "scheduled_request_budget": "one_structured_request_max_output_tokens_2000",
        "allowed_output_root": "evidence/openai-production/",
    }.items():
        if lane.get(key) != expected:
            errors.append(f"production_lane.{key} must equal {expected!r}")
    if set(lane.get("triggers") or []) != {"workflow_dispatch", "schedule_daily_overnight"}:
        errors.append("production lane must expose only dispatch and daily overnight triggers")
    for gate in (
        "explicit_or_owner_authorized_schedule", "OPENAI_API_KEY_presence_check",
        "structured_output", "independent_deterministic_evaluator",
        "negative_control_rejection", "typed_result_validation",
        "normalized_trace_validation", "allowlisted_evidence_path",
        "non_fast_forward_branch_push", "pull_request_readback",
        "daily_idempotence_guard",
    ):
        if gate not in set(lane.get("required_gates") or []):
            errors.append(f"missing production gate: {gate}")

    routes = {item.get("id"): item for item in policy.get("route_order") or []}
    luna = routes.get("workspace-codex") or {}
    if luna.get("model") != "gpt-5.6-luna" or luna.get("reasoning_effort") != "high":
        errors.append("workspace Codex route is not Luna high")
    if luna.get("github_actions_access") is not False:
        errors.append("workspace route must not claim GitHub Actions access")
    grant = routes.get("openai-platform-grant") or {}
    if grant.get("model") != "gpt-5.6-luna" or grant.get("reasoning_effort") != "high":
        errors.append("OpenAI grant route is not Luna high")
    if grant.get("execution_surface") != "github_hosted_actions":
        errors.append("OpenAI grant route must be the GitHub Actions execution surface")
    if (grant.get("last_probe") or {}).get("outcome") != "SUCCESS":
        errors.append("OpenAI grant route does not have a successful last probe")
    deepseek = routes.get("openrouter-paid-deepseek") or {}
    if deepseek.get("coequal_paid_route") is not False:
        errors.append("DeepSeek must not be marked coequal with the Luna-primary route")
    if deepseek.get("fallback_role") != "only_when_primary_routes_are_unavailable_or_explicitly_selected":
        errors.append("DeepSeek fallback role is not explicit")

    controls = policy.get("controls") or {}
    if controls.get("scheduled_grant_route") != "openai-platform-grant":
        errors.append("scheduled route must be the OpenAI grant")
    if controls.get("scheduled_daily_api_request_cap") != 1:
        errors.append("scheduled daily API request cap must equal one")
    if controls.get("model_direct_repository_mutation") != "forbidden":
        errors.append("model direct repository mutation must remain forbidden")
    if controls.get("deterministic_scoped_pr_creation") != "allowed":
        errors.append("deterministic scoped PR creation must be allowed")
    if controls.get("automatic_merge") is not False:
        errors.append("automatic merge must remain disabled")
    if (policy.get("boundaries") or {}).get("workspace_subscription_is_not_available_to_github_actions") is not True:
        errors.append("workspace/GitHub billing boundary is missing")

    if not WORKFLOW_PATH.is_file():
        errors.append(f"missing production workflow: {WORKFLOW_PATH}")
    else:
        workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
        for marker in (
            "workflow_dispatch:", "schedule:", "0 7 * * *", "gpt-5.6-luna",
            "contents: write", "pull-requests: write", "OPENAI_API_KEY",
            "Enforce one scheduled request per UTC date", "gh pr list",
            "git push --set-upstream origin", "git merge-base --is-ancestor",
            "gh pr create", "python tools/validate_run_result.py",
            "python tools/validate_trace_event.py", "evidence/openai-production/",
        ):
            if marker not in workflow:
                errors.append(f"production workflow missing marker: {marker}")
        if "refs/heads/main" in workflow and "git push" in workflow:
            errors.append("production workflow appears to push main directly")
        if "git push --force" in workflow or "git push -f" in workflow:
            errors.append("production workflow must not force-push")
        if "gh pr merge" in workflow or "enable-auto-merge" in workflow:
            errors.append("production workflow must not merge automatically")
        line_safe_marker = "python tools/run_openai_cloud_structural_r001.py " + chr(92) + chr(10)
        if line_safe_marker not in workflow:
            errors.append("production model invocation is not line-safe")

    return {
        "valid": not errors, "errors": errors, "luna_primary": "gpt-5.6-luna",
        "reasoning_effort": "high", "scheduled_route": "openai-platform-grant",
        "scheduled_daily_api_request_cap": 1, "protected_ref": "main",
    }

if __name__ == "__main__":
    result = validate()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["valid"] else 1)
