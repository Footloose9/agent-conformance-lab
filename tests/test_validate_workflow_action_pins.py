import unittest

from tools.validate_workflow_action_pins import validate_workflow_text


class WorkflowActionPinTests(unittest.TestCase):
    def test_accepts_commit_sha_and_local_workflow(self):
        text = """
jobs:
  build:
    steps:
      - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567
      - uses: ./.github/workflows/reusable.yml
"""
        self.assertEqual(validate_workflow_text(".github/workflows/test.yml", text), [])

    def test_accepts_yaml_anchor_alias_and_escaped_shell_text(self):
        text = """
steps:
  - uses: &checkout actions/checkout@0123456789abcdef0123456789abcdef01234567
  - uses: *checkout
  - run: echo "      - uses: actions/upload-artifact@0123456789abcdef0123456789abcdef01234567\\n"
"""
        self.assertEqual(validate_workflow_text(".github/workflows/test.yml", text), [])

    def test_rejects_mutable_tag(self):
        errors = validate_workflow_text(".github/workflows/test.yml", "      - uses: actions/checkout@v4\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("40-character commit SHA", errors[0]["reason"])

    def test_rejects_unpinned_docker_image(self):
        errors = validate_workflow_text(".github/workflows/test.yml", "      - uses: docker://alpine:3.20\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("digest-pinned", errors[0]["reason"])

    def test_rejects_unknown_alias(self):
        errors = validate_workflow_text(".github/workflows/test.yml", "      - uses: *missing\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("alias is undefined", errors[0]["reason"])


if __name__ == "__main__":
    unittest.main()
