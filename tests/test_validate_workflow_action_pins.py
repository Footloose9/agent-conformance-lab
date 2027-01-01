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
        self.assertIn("neither", errors[0]["reason"])

    def test_accepts_verified_native_lockfile_reference(self):
        lockfile = """version: 'v0.0.3'
workflows:
    '.github/workflows/test.yml':
        - 'actions/checkout@v4.4.0'
dependencies:
    'actions/checkout@v4.4.0':
        ref: 'v4.4.0'
        commit: 'sha1-0123456789abcdef0123456789abcdef01234567'
"""
        self.assertEqual(
            validate_workflow_text(
                ".github/workflows/test.yml",
                "      - uses: actions/checkout@v4.4.0\n",
                lockfile,
            ),
            [],
        )

    def test_native_lockfile_normalizes_action_subpaths(self):
        lockfile = """version: 'v0.0.3'
workflows:
    '.github/workflows/test.yml':
        - 'actions/cache@v6.1.0'
        - 'openclaw/openclaw@0123456789abcdef0123456789abcdef01234567'
dependencies:
    'actions/cache@v6.1.0':
        ref: 'v6.1.0'
        commit: 'sha1-0123456789abcdef0123456789abcdef01234567'
    'openclaw/openclaw@0123456789abcdef0123456789abcdef01234567':
        ref: '0123456789abcdef0123456789abcdef01234567'
        commit: 'sha1-0123456789abcdef0123456789abcdef01234567'
"""
        text = """steps:
      - uses: actions/cache/restore@v6.1.0
      - uses: openclaw/openclaw/.github/actions/git-owner@0123456789abcdef0123456789abcdef01234567
"""
        self.assertEqual(
            validate_workflow_text(".github/workflows/test.yml", text, lockfile), []
        )

    def test_rejects_reference_absent_from_lockfile(self):
        lockfile = """workflows:
    '.github/workflows/test.yml':
        - 'actions/checkout@v4.4.0'
dependencies:
    'actions/checkout@v4.4.0':
        commit: 'sha1-0123456789abcdef0123456789abcdef01234567'
"""
        errors = validate_workflow_text(
            ".github/workflows/test.yml",
            "      - uses: actions/setup-node@v4.4.0\n",
            lockfile,
        )
        self.assertEqual(len(errors), 1)
        self.assertIn("covered", errors[0]["reason"])

    def test_scans_composite_actions_and_accepts_direct_sha(self):
        self.assertEqual(
            validate_workflow_text(
                ".github/actions/cache/action.yml",
                "      - uses: actions/cache/restore@0123456789abcdef0123456789abcdef01234567\n",
            ),
            [],
        )

    def test_scans_composite_actions_and_accepts_global_lockfile_tag(self):
        lockfile = """dependencies:
    'actions/cache@v6.1.0':
        ref: 'v6.1.0'
        commit: 'sha1-0123456789abcdef0123456789abcdef01234567'
"""
        self.assertEqual(
            validate_workflow_text(
                ".github/actions/cache/action.yml",
                "      - uses: actions/cache/restore@v6.1.0\n",
                lockfile,
            ),
            [],
        )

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
