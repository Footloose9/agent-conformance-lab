import tempfile
import unittest
from pathlib import Path

from tools.controller_promotion_policy import validate


class ControllerPromotionPolicyTests(unittest.TestCase):
    def test_accepts_bounded_controller_workflow(self):
        workflow = """cancel-in-progress: false
types: [opened, synchronize, reopened, ready_for_review]
pull-requests: write
repos/$REPOSITORY/pulls/$pr_number/update-branch
expected_head_sha="$head_sha"
decision=update_base
updated_head_sha
public-integrity.auto-merge-decision.v3
high-risk path requires human review
required workflow is not completed successfully
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "workflow.yml"
            path.write_text(workflow, encoding="utf-8")
            validate(str(path), [".github/workflows/auto-merge-qualified-pr.yml"])

    def test_rejects_extra_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "workflow.yml"
            path.write_text("irrelevant", encoding="utf-8")
            with self.assertRaises(SystemExit):
                validate(str(path), [".github/workflows/auto-merge-qualified-pr.yml", "README.md"])


if __name__ == "__main__":
    unittest.main()
