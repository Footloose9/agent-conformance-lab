"""Select the next eligible public federation work without executing inference."""
import argparse
import hashlib
import json
from pathlib import Path

from federated_obligation import digest, obligation, reduce_state


ELIGIBLE_WORK_STATES = frozenset(("review_proposed", "reuse_advisory"))
ACTIVATABLE_ROUTES = frozenset(("portfolio-app-dispatch",))


def _hash(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def _registry_index(registry):
    if registry.get("schema") != "portfolio-goal-registry.v1":
        raise ValueError("unknown goal registry schema")
    goals = {}
    for goal in registry.get("goals", []):
        required = ("goal_id", "repository", "priority", "objective", "activation_route")
        if any(field not in goal for field in required):
            raise ValueError("incomplete goal")
        key = goal["goal_id"]
        repo = goal["repository"].casefold()
        if not key or key in goals or not isinstance(goal["priority"], int):
            raise ValueError("invalid goal identity")
        if repo != goal["repository"].casefold():
            raise ValueError("invalid repository identity")
        goals[repo] = dict(goal, repository=repo)
    if not goals:
        raise ValueError("empty goal registry")
    return goals


def _state_index(state):
    if state is None:
        state = {
            "schema": "portfolio-goal-state.v1",
            "fulfilled_goals": [],
            "fulfilled_obligations": [],
            "obligations": [],
        }
    if state.get("schema") != "portfolio-goal-state.v1":
        raise ValueError("unknown goal state schema")
    fulfilled_goals = set(state.get("fulfilled_goals", []))
    fulfilled_obligations = set(state.get("fulfilled_obligations", []))
    lifecycle = {}
    for item in state.get("obligations", []):
        record = item.get("record", item)
        observations = item.get("observations", [])
        if not isinstance(record, dict) or not isinstance(observations, list):
            raise ValueError("invalid durable obligation entry")
        summary = reduce_state(record, observations)
        lifecycle[record["identity"]] = summary
        if summary["state"] == "fulfilled":
            fulfilled_obligations.add(record["identity"])
    return fulfilled_goals, fulfilled_obligations, lifecycle


def _dependency_values(row):
    values = row.get("dependencies", row.get("depends_on", []))
    if values is None:
        return []
    if not isinstance(values, list) or any(not isinstance(value, str) or not value for value in values):
        raise ValueError("invalid dependency declaration")
    return sorted(set(values))


def select(plan, registry, state=None):
    if plan.get("schema") != "portfolio-dispatch-plan.v1":
        raise ValueError("unknown dispatch plan schema")
    goals = _registry_index(registry)
    fulfilled_goals, fulfilled_obligations, lifecycle = _state_index(state)

    source_rows = {row["work_key"]: row for row in plan.get("work", [])}
    if len(source_rows) != len(plan.get("work", [])):
        raise ValueError("duplicate source work identity")

    candidates = []
    for engineering in plan.get("engineering_work", []):
        key = engineering.get("work_key")
        source = source_rows.get(key)
        if source is None:
            raise ValueError("engineering work has no discovery source")
        if engineering.get("schema") != "portfolio-engineering-work.v1":
            raise ValueError("unknown engineering work schema")
        repository = engineering["repository"].casefold()
        if repository != source["repository"].casefold():
            raise ValueError("engineering repository mismatch")
        goal = goals.get(repository)
        if goal is None:
            raise ValueError("no declared goal for repository")
        dependencies = _dependency_values(engineering)
        record = obligation(
            repository,
            "native-engineering",
            {
                "dependencies": dependencies,
                "engineering_key": engineering["engineering_key"],
                "goal_id": goal["goal_id"],
                "issue_body_sha256": engineering["issue_body_sha256"],
                "source_head": engineering["source_head"],
                "work_key": key,
            },
            ["integrate", "publish", "verify"],
        )
        lifecycle_state = lifecycle.get(record["identity"], {}).get("state")
        missing_dependencies = sorted(
            dependency
            for dependency in dependencies
            if dependency not in fulfilled_goals
            and dependency not in fulfilled_obligations
            and lifecycle.get(dependency, {}).get("state") != "fulfilled"
        )
        if source.get("state") not in ELIGIBLE_WORK_STATES:
            selection_state = "blocked"
            reason = "source_not_admissible:" + str(source.get("state"))
        elif missing_dependencies:
            selection_state = "blocked"
            reason = "dependencies_unsatisfied"
        elif lifecycle_state == "fulfilled" or record["identity"] in fulfilled_obligations:
            selection_state = "fulfilled"
            reason = "obligation_fulfilled"
        elif lifecycle_state == "executing":
            selection_state = "executing"
            reason = "active_attempt_exists"
        elif lifecycle_state == "interrupted":
            selection_state = "recovery_required"
            reason = "interrupted_attempt_recoverable"
        else:
            selection_state = "eligible"
            reason = "goal_and_dependencies_admitted"
        candidates.append(
            {
                "schema": "portfolio-goal-candidate.v1",
                "goal_id": goal["goal_id"],
                "objective": goal["objective"],
                "priority": goal["priority"],
                "repository": repository,
                "issue": engineering["issue"],
                "work_key": key,
                "source_head": engineering["source_head"],
                "issue_body_sha256": engineering["issue_body_sha256"],
                "engineering_key": engineering["engineering_key"],
                "obligation": record,
                "dependencies": dependencies,
                "activation_route": goal["activation_route"],
                "selection_state": selection_state,
                "selection_reason": reason,
            }
        )

    candidates.sort(key=lambda row: (-row["priority"], row["repository"], row["issue"], row["work_key"]))
    selected = [
        row for row in candidates
        if row["selection_state"] in ("eligible", "recovery_required")
    ]
    payload = {
        "schema": "portfolio-goal-selection.v1",
        "registry_sha256": _hash(registry),
        "selection_policy": registry["selection_policy"],
        "dependency_policy": registry["dependency_policy"],
        "authority": "proposal",
        "execution_mode": "event-driven-native",
        "candidates": candidates,
        "selected": selected,
        "next": selected[0] if selected else None,
    }
    payload["selection_sha256"] = _hash(payload)
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dispatch_plan", type=Path)
    parser.add_argument("registry", type=Path)
    parser.add_argument("state", type=Path, nargs="?")
    args = parser.parse_args()
    plan = json.loads(args.dispatch_plan.read_text(encoding="utf-8"))
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    state = json.loads(args.state.read_text(encoding="utf-8")) if args.state else None
    print(json.dumps(select(plan, registry, state), indent=2, sort_keys=True))
