#!/usr/bin/env python3
"""Resolve a registered OpenRouter route without network access."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POLICY = ROOT / "registry" / "openrouter-routing-policy-v1.json"
PURPOSE_ROLES = {
    "manual_paid_inference": ("preferred_paid_candidate",),
    "manual_comparison_inference": ("qualified_comparison_candidate",),
}


def resolve(policy_path: Path, purpose: str) -> dict:
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    if policy.get("activation", {}).get("mode") != "registration_only":
        raise ValueError("policy is not registration-only")
    if policy.get("activation", {}).get("execution") != "explicit_workflow_dispatch":
        raise ValueError("policy does not require explicit workflow dispatch")
    roles = PURPOSE_ROLES.get(purpose)
    if roles is None:
        raise ValueError(f"unsupported route purpose: {purpose}")
    candidates = [
        item for item in policy.get("candidates", [])
        if item.get("selection_default_for") == purpose
        and item.get("role") in roles
        and item.get("qualification_status") == "qualified"
    ]
    if len(candidates) != 1:
        raise ValueError(f"expected exactly one qualified candidate for {purpose}")
    candidate = candidates[0]
    controls = policy.get("route_controls", {})
    if controls.get("allow_fallbacks") is not False:
        raise ValueError("registered route must disable provider fallbacks")
    if controls.get("require_structured_outputs") is not True:
        raise ValueError("registered route must require structured outputs")
    return {
        "model": candidate["model"],
        "provider": policy["provider"],
        "purpose": purpose,
        "role": candidate["role"],
        "activation_mode": policy["activation"]["mode"],
        "execution": policy["activation"]["execution"],
        "allow_fallbacks": controls["allow_fallbacks"],
        "require_structured_outputs": controls["require_structured_outputs"],
        "budget_per_model_usd": controls["hard_budget_per_model_usd"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--purpose", required=True)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--model-only", action="store_true")
    args = parser.parse_args()
    result = resolve(args.policy, args.purpose)
    if args.model_only:
        print(result["model"])
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
