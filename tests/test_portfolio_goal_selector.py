import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from federated_obligation import obligation
from portfolio_goal_selector import select


REGISTRY = {
    "schema": "portfolio-goal-registry.v1",
    "version": 1,
    "selection_policy": "deterministic-priority-with-explicit-dependency-closure",
    "dependency_policy": "only-declared-dependencies-block-selection",
    "goals": [
        {
            "goal_id": "acpx/upstream-compatibility",
            "repository": "Footloose9/acpx",
            "priority": 90,
            "objective": "compatibility",
            "activation_route": "portfolio-app-dispatch",
        },
        {
            "goal_id": "scientia-universalis/structural-discovery",
            "repository": "Footloose9/scientia-universalis",
            "priority": 60,
            "objective": "discovery",
            "activation_route": "portfolio-app-dispatch",
        },
    ],
}


def work(repository, issue, state="review_proposed", dependencies=None):
    body_sha = "b" * 64
    work_key = ("a" * 62) + str(issue).zfill(2)
    source = {
        "repository": repository,
        "issue": issue,
        "source_head": "c" * 40,
        "issue_body_sha256": body_sha,
        "work_key": work_key,
        "state": state,
    }
    engineering = {
        "schema": "portfolio-engineering-work.v1",
        "repository": repository,
        "issue": issue,
        "source_head": source["source_head"],
        "issue_body_sha256": body_sha,
        "work_key": work_key,
        "engineering_key": "d" * 64,
        "dependencies": dependencies or [],
    }
    return source, engineering


class GoalSelectorTests(unittest.TestCase):
    def plan(self, rows):
        sources, engineering = zip(*rows)
        return {
            "schema": "portfolio-dispatch-plan.v1",
            "work": list(sources),
            "engineering_work": list(engineering),
        }

    def test_priority_is_deterministic_and_input_order_independent(self):
        first = work("Footloose9/scientia-universalis", 2)
        second = work("Footloose9/acpx", 1)
        a = select(self.plan([first, second]), REGISTRY)
        b = select(self.plan([second, first]), REGISTRY)
        self.assertEqual([row["work_key"] for row in a["selected"]], [row["work_key"] for row in b["selected"]])
        self.assertEqual(a["selection_sha256"], b["selection_sha256"])
        self.assertEqual(a["next"]["repository"], "footloose9/acpx")

    def test_unsatisfied_dependency_blocks_until_fulfilled(self):
        source, engineering = work("Footloose9/acpx", 1, dependencies=["foundation"])
        plan = self.plan([(source, engineering)])
        blocked = select(plan, REGISTRY)
        self.assertEqual(blocked["candidates"][0]["selection_state"], "blocked")
        active = select(plan, REGISTRY, {
            "schema": "portfolio-goal-state.v1",
            "fulfilled_goals": ["foundation"],
            "fulfilled_obligations": [],
            "obligations": [],
        })
        self.assertEqual(active["selected"][0]["selection_state"], "eligible")

    def test_interrupted_obligation_is_recovery_work_and_fulfilled_is_excluded(self):
        source, engineering = work("Footloose9/acpx", 1)
        record = obligation(
            "Footloose9/acpx",
            "native-engineering",
            {
                "dependencies": [],
                "engineering_key": engineering["engineering_key"],
                "goal_id": "acpx/upstream-compatibility",
                "issue_body_sha256": engineering["issue_body_sha256"],
                "source_head": engineering["source_head"],
                "work_key": engineering["work_key"],
            },
            ["integrate", "publish", "verify"],
        )
        events = [
            {"kind": "admitted", "obligation": record["identity"]},
            {"kind": "attempt-active", "obligation": record["identity"], "attempt": "1/1"},
            {"kind": "attempt-ended", "obligation": record["identity"], "attempt": "1/1"},
        ]
        recovered = select(self.plan([(source, engineering)]), REGISTRY, {
            "schema": "portfolio-goal-state.v1",
            "fulfilled_goals": [],
            "fulfilled_obligations": [],
            "obligations": [{"record": record, "observations": events}],
        })
        self.assertEqual(recovered["selected"][0]["selection_state"], "recovery_required")
        fulfilled = events + [
            {"kind": "effect-verified", "obligation": record["identity"], "effect": effect, "evidence": "receipt"}
            for effect in ("integrate", "publish", "verify")
        ]
        final = select(self.plan([(source, engineering)]), REGISTRY, {
            "schema": "portfolio-goal-state.v1",
            "fulfilled_goals": [],
            "fulfilled_obligations": [],
            "obligations": [{"record": record, "observations": fulfilled}],
        })
        self.assertEqual(final["selected"], [])
        self.assertEqual(final["candidates"][0]["selection_state"], "fulfilled")

    def test_non_admissible_source_is_never_selected(self):
        source, engineering = work("Footloose9/acpx", 1, state="conflicting_receipts")
        result = select(self.plan([(source, engineering)]), REGISTRY)
        self.assertEqual(result["selected"], [])
        self.assertTrue(result["candidates"][0]["selection_reason"].startswith("source_not_admissible"))

if __name__ == "__main__":
    unittest.main()
