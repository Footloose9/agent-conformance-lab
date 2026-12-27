import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.publish_upstream_draft import PublicationError, load_plan, publish


PLAN = {
    "schema": "public-integrity.upstream-contribution-plan.v1",
    "candidate_id": "a" * 64,
    "state": "qualified_for_draft_pr",
    "policy": {"auto_merge": False, "requires_maintainer_review": True},
    "title": "fix: qualified upstream change",
    "summary": "Revision-bound draft contribution.",
    "publish": {
        "draft": True,
        "auto_merge": False,
        "head_repository": "Footloose9/acpx",
        "head_branch": "federation/upstream/acpx",
        "base_repository": "openclaw/acpx",
        "base_branch": "main",
    },
}


class PublishUpstreamDraftTests(unittest.TestCase):
    def test_publication_requires_explicit_switch(self):
        old = os.environ.pop("UPSTREAM_CONTRIBUTION_PUBLISH", None)
        try:
            with self.assertRaisesRegex(PublicationError, "explicit outbound"):
                publish(PLAN, lambda *args, **kwargs: None)
        finally:
            if old is not None:
                os.environ["UPSTREAM_CONTRIBUTION_PUBLISH"] = old

    def test_publish_creates_and_reads_back_draft_identity(self):
        old = os.environ.get("UPSTREAM_CONTRIBUTION_PUBLISH")
        os.environ["UPSTREAM_CONTRIBUTION_PUBLISH"] = "1"
        calls = []

        def run(command, **kwargs):
            calls.append(command)
            if command[2] == "create":
                return type("Result", (), {"returncode": 0, "stdout": "https://github.com/openclaw/acpx/pull/99\n", "stderr": ""})()
            return type("Result", (), {"returncode": 0, "stdout": json.dumps({
                "isDraft": True,
                "baseRefName": "main",
                "headRefName": "federation/upstream/acpx",
                "headRepositoryOwner": "Footloose9",
                "url": "https://github.com/openclaw/acpx/pull/99",
            }), "stderr": ""})()

        try:
            result = publish(PLAN, run)
        finally:
            if old is None:
                os.environ.pop("UPSTREAM_CONTRIBUTION_PUBLISH", None)
            else:
                os.environ["UPSTREAM_CONTRIBUTION_PUBLISH"] = old
        self.assertEqual(result["status"], "draft_pr_opened")
        self.assertEqual(calls[0][0:3], ["gh", "pr", "create"])
        self.assertIn("Footloose9:federation/upstream/acpx", calls[0])
        self.assertIn("--draft", calls[0])

    def test_report_loader_rejects_multiple_plans(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(json.dumps({"schema": "public-integrity.upstream-contribution-report.v1", "plans": [PLAN, PLAN]}), encoding="utf-8")
            with self.assertRaisesRegex(PublicationError, "exactly one"):
                load_plan(path)


if __name__ == "__main__":
    unittest.main()
