import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.portfolio_source_materialization import materialize


class SourceMaterializationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.checkout = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "diff.renames", "true")
        (self.checkout / "docs").mkdir()
        (self.checkout / "policy.txt").write_text("keep this file\n", encoding="utf-8")
        (self.checkout / "docs/note.txt").write_text("before\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.checkout), *args]
        )

    def proposal_from_index(self):
        patch = self.git("diff", "--cached", "--binary", "-M").decode()
        self.git("reset", "--hard", self.base)
        return {"base": self.base, "patch": patch}

    def test_rename_into_source_scope_checks_the_original_path(self):
        self.git("mv", "policy.txt", "docs/policy.txt")
        proposal = self.proposal_from_index()
        self.assertIn("rename from policy.txt", proposal["patch"])
        with self.assertRaisesRegex(ValueError, "outside source scope"):
            materialize(proposal, self.checkout)
        self.assertEqual(self.git("status", "--porcelain"), b"")
        self.assertTrue((self.checkout / "policy.txt").is_file())
        self.assertFalse((self.checkout / "docs/policy.txt").exists())

    def test_in_scope_edit_materializes_the_reported_tree(self):
        note = self.checkout / "docs/note.txt"
        note.write_text("after\n", encoding="utf-8")
        self.git("add", "docs/note.txt")
        receipt = materialize(self.proposal_from_index(), self.checkout)
        self.assertEqual(receipt["base"], self.base)
        self.assertEqual(receipt["paths"], ["docs/note.txt"])
        self.assertEqual(receipt["tree"], self.git("write-tree").decode().strip())
        self.assertFalse(receipt["regression_verified"])
