import unittest

from tools.reconcile_federation_state import reconcile


CONFIG = {
    "version": "test-v1",
    "repositories": [
        {
            "full_name": "Footloose9/example",
            "default_branch": "main",
            "tracked_refs": [
                {"name": "engineering/federation-capabilities-v1", "role": "engineering"},
                {"name": "docs/reconcile-governance-paths-r001", "role": "governance"},
            ],
        }
    ],
}


class FakeApi:
    def __init__(self, branches=None, comparisons=None, prs=None, runs=None):
        self.branches = branches or {}
        self.comparisons = comparisons or {}
        self.prs = prs or []
        self.runs = runs or []

    def branch_sha(self, repository, branch):
        key = (repository, branch)
        if key not in self.branches:
            from tools.reconcile_federation_state import GitHubApiError

            raise GitHubApiError(404, "not found")
        return self.branches[key]

    def compare(self, repository, base_sha, head_sha):
        return self.comparisons[(repository, base_sha, head_sha)]

    def open_pull_requests(self, repository, base):
        return self.prs

    def workflow_runs(self, repository, branch):
        return self.runs


class FederationReconciliationTests(unittest.TestCase):
    def test_divergence_is_classified_and_receipted(self):
        repo = "Footloose9/example"
        branches = {
            (repo, "main"): "main-sha",
            (repo, "engineering/federation-capabilities-v1"): "eng-sha",
            (repo, "docs/reconcile-governance-paths-r001"): "docs-sha",
        }
        comparisons = {
            (repo, "main-sha", "eng-sha"): {
                "status": "diverged", "ahead_by": 2, "behind_by": 4,
                "total_commits": 2, "merge_base_commit": {"sha": "base-sha"},
            },
            (repo, "main-sha", "docs-sha"): {
                "status": "identical", "ahead_by": 0, "behind_by": 0,
                "total_commits": 0, "merge_base_commit": {"sha": "main-sha"},
            },
        }
        result = reconcile(CONFIG, FakeApi(branches, comparisons), "2026-12-29T00:00:00+00:00")
        refs = result["repositories"][0]["refs"]
        self.assertEqual(refs[0]["state"], "in_sync")
        self.assertEqual(refs[1]["state"], "diverged")
        self.assertTrue(refs[1]["idempotence_key"].startswith("sha256:"))
        self.assertEqual(result["summary"]["states"], {"diverged": 1, "in_sync": 1})

    def test_replay_is_stable(self):
        repo = "Footloose9/example"
        branches = {
            (repo, "main"): "main-sha",
            (repo, "engineering/federation-capabilities-v1"): "eng-sha",
            (repo, "docs/reconcile-governance-paths-r001"): "docs-sha",
        }
        comparisons = {
            (repo, "main-sha", "eng-sha"): {"status": "ahead", "ahead_by": 1, "behind_by": 0},
            (repo, "main-sha", "docs-sha"): {"status": "behind", "ahead_by": 0, "behind_by": 1},
        }
        api = FakeApi(branches, comparisons)
        first = reconcile(CONFIG, api, "2026-12-29T00:00:00+00:00")
        second = reconcile(CONFIG, api, "2026-12-29T00:00:00+00:00")
        self.assertEqual(first, second)

    def test_missing_ref_is_not_treated_as_success(self):
        repo = "Footloose9/example"
        branches = {
            (repo, "main"): "main-sha",
            (repo, "engineering/federation-capabilities-v1"): "eng-sha",
        }
        comparisons = {
            (repo, "main-sha", "eng-sha"): {"status": "ahead", "ahead_by": 1, "behind_by": 0},
        }
        result = reconcile(CONFIG, FakeApi(branches, comparisons), "2026-12-29T00:00:00+00:00")
        refs = {ref["name"]: ref for ref in result["repositories"][0]["refs"]}
        self.assertEqual(refs["docs/reconcile-governance-paths-r001"]["state"], "missing")
        self.assertEqual(result["summary"]["states"]["missing"], 1)

    def test_pr_and_workflow_receipts_are_read_only_observations(self):
        repo = "Footloose9/example"
        branches = {
            (repo, "main"): "main-sha",
            (repo, "engineering/federation-capabilities-v1"): "eng-sha",
            (repo, "docs/reconcile-governance-paths-r001"): "docs-sha",
        }
        comparisons = {
            (repo, "main-sha", "eng-sha"): {"status": "ahead", "ahead_by": 1, "behind_by": 0},
            (repo, "main-sha", "docs-sha"): {"status": "behind", "ahead_by": 0, "behind_by": 1},
        }
        api = FakeApi(
            branches,
            comparisons,
            prs=[{
                "number": 7, "state": "open", "title": "candidate",
                "html_url": "https://example.invalid/pr/7",
                "head": {"ref": "engineering/federation-capabilities-v1", "sha": "eng-sha"},
                "base": {"ref": "main"}, "updated_at": "2026-12-29T00:00:00Z",
            }],
            runs=[{
                "id": 9, "name": "CI", "event": "push", "status": "completed",
                "conclusion": "success", "head_sha": "main-sha",
                "updated_at": "2026-12-29T00:00:00Z",
                "html_url": "https://example.invalid/run/9",
            }],
        )
        result = reconcile(CONFIG, api, "2026-12-29T00:00:00+00:00")
        repository = result["repositories"][0]
        self.assertEqual(repository["workflow_receipt"]["conclusion"], "success")
        self.assertEqual(repository["refs"][1]["open_pull_requests"][0]["number"], 7)
        self.assertFalse(result["mutation_authority"])


if __name__ == "__main__":
    unittest.main()
