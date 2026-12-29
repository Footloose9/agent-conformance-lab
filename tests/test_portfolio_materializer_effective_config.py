import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.portfolio_source_materialization import materialize


@unittest.skipUnless(shutil.which("git"), "Git is required for materialization")
class MaterializerEffectiveConfigTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "-q", "--template=", "--object-format=sha1")
        self.guide = self.root / "docs/guide.txt"
        self.guide.parent.mkdir()
        self.guide.write_bytes(b"original guide\n")
        self.git("add", "-f", "--", "docs/guide.txt")
        self.git(
            "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "baseline",
        )
        base = self.git("rev-parse", "HEAD").decode("ascii").strip()
        self.guide.write_bytes(b"revised guide\n")
        patch = self.git("diff", "--binary", "--", "docs/guide.txt").decode("utf-8")
        self.git("restore", "--worktree", "--", "docs/guide.txt")
        self.proposal = {"base": base, "patch": patch}

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args], env=self.env,
        )

    def assert_rejected_without_staging(self):
        index = self.root / ".git/index"
        before = index.read_bytes()
        with self.assertRaisesRegex(ValueError, "conversion filters require separate qualification"):
            materialize(self.proposal, self.root)
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(self.guide.read_bytes(), b"original guide\n")

    def test_included_filter_definition_is_rejected(self):
        included = self.root / ".git/conversions.cfg"
        included.write_bytes(b'[filter "fixture"]\n\trequired = true\n')
        self.git("config", "include.path", "conversions.cfg")
        self.assert_rejected_without_staging()

    def test_worktree_filter_definition_is_rejected(self):
        self.git("config", "extensions.worktreeConfig", "true")
        self.git("config", "--worktree", "filter.fixture.required", "true")
        self.assert_rejected_without_staging()

    def test_unrelated_config_value_does_not_block_materialization(self):
        self.git("config", "fixture.note", "filter.example is not configured")
        receipt = materialize(self.proposal, self.root)
        self.assertEqual(receipt["paths"], ["docs/guide.txt"])
        self.assertEqual(receipt["tree"].encode("ascii"), self.git("write-tree").strip())
        self.assertEqual(self.guide.read_bytes(), b"revised guide\n")
        self.assertFalse(receipt["regression_verified"])
