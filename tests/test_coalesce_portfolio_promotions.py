import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from coalesce_portfolio_promotions import parse_evidence_ref, select_superseded


class PortfolioPromotionCoalescingTests(unittest.TestCase):
    def test_selects_only_older_same_repository_bot_promotions(self):
        current = "evidence/portfolio-inference-r001/52405861010/1"
        rows = [
            {
                "number": 299,
                "headRefName": "evidence/portfolio-inference-r001/52405727735/1",
                "baseRefName": "main",
                "isCrossRepository": False,
                "author": {"login": "github-actions[bot]"},
            },
            {
                "number": 300,
                "headRefName": current,
                "baseRefName": "main",
                "isCrossRepository": False,
                "author": {"login": "github-actions[bot]"},
            },
            {
                "number": 301,
                "headRefName": "evidence/portfolio-inference-r001/52406000000/1",
                "baseRefName": "main",
                "isCrossRepository": False,
                "author": {"login": "github-actions[bot]"},
            },
            {
                "number": 302,
                "headRefName": "evidence/portfolio-inference-r001/52405700000/1",
                "baseRefName": "main",
                "isCrossRepository": False,
                "author": {"login": "Footloose9"},
            },
            {
                "number": 303,
                "headRefName": "evidence/portfolio-inference-r001/52405600000/1",
                "baseRefName": "main",
                "isCrossRepository": True,
                "author": {"login": "github-actions[bot]"},
            },
            {
                "number": 304,
                "headRefName": "engineering/old-candidate",
                "baseRefName": "main",
                "isCrossRepository": False,
                "author": {"login": "github-actions[bot]"},
            },
            {
                "number": 305,
                "headRefName": "evidence/portfolio-inference-r001/52405500000/1",
                "baseRefName": "develop",
                "isCrossRepository": False,
                "author": {"login": "github-actions[bot]"},
            },
        ]
        selected = select_superseded(rows, current)
        self.assertEqual([row["number"] for row in selected], [299])
        self.assertEqual(selected[0]["reason"], "superseded_by_newer_portfolio_evidence_ref")

    def test_attempt_order_is_part_of_revision_order(self):
        current = "evidence/portfolio-inference-r001/52405861010/2"
        rows = [
            {
                "number": 1,
                "headRefName": "evidence/portfolio-inference-r001/52405861010/1",
                "author": {"login": "github-actions[bot]"},
            },
            {
                "number": 2,
                "headRefName": "evidence/portfolio-inference-r001/52405861010/3",
                "author": {"login": "github-actions[bot]"},
            },
        ]
        selected = select_superseded(rows, current)
        self.assertEqual([row["number"] for row in selected], [1])

    def test_accepts_rest_shaped_github_pull_request_payload(self):
        current = "evidence/portfolio-inference-r001/52405861010/2"
        rows = [
            {
                "number": 1,
                "head": {
                    "ref": "evidence/portfolio-inference-r001/52405861010/1",
                    "repo": {"full_name": "Footloose9/agent-conformance-lab"},
                },
                "base": {
                    "ref": "main",
                    "repo": {"full_name": "Footloose9/agent-conformance-lab"},
                },
                "user": {"login": "github-actions[bot]"},
            },
            {
                "number": 2,
                "head": {
                    "ref": "evidence/portfolio-inference-r001/52405861010/1",
                    "repo": {"full_name": "other-owner/other-repo"},
                },
                "base": {
                    "ref": "main",
                    "repo": {"full_name": "Footloose9/agent-conformance-lab"},
                },
                "user": {"login": "github-actions[bot]"},
            },
        ]
        selected = select_superseded(rows, current)
        self.assertEqual([row["number"] for row in selected], [1])

    def test_invalid_or_non_evidence_refs_are_not_accepted(self):
        self.assertEqual(parse_evidence_ref("engineering/example"), None)
        with self.assertRaises(ValueError):
            select_superseded([], "engineering/example")


if __name__ == "__main__":
    unittest.main()
