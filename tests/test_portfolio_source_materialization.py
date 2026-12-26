"""Synthetic regression cases for isolated source materialization."""
import os
from unittest.mock import patch
import subprocess
import tempfile
import unittest
from pathlib import Path
from tools.portfolio_source_materialization import materialize

class MaterializationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init")
        self.git("config","user.name","Fixture")
        self.git("config","user.email","fixture@example.invalid")
        (self.root/"tools").mkdir()
        (self.root/"tools/a.txt").write_text("old\n")
        (self.root/"outside.txt").write_text("old\n")
        self.git("add",".")
        self.git("commit","-m","fixture")
        self.base = self.git("rev-parse","HEAD").strip()

    def git(self,*args):
        return subprocess.check_output(["git","-C",str(self.root),*args],text=True)

    def proposal(self,path):
        return {"base":self.base,"patch":f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-old\n+new\n"}

    def test_valid_tree(self):
        result = materialize(self.proposal("tools/a.txt"),self.root)
        self.assertEqual(result["base"], self.base)
        self.assertEqual(result["paths"], ["tools/a.txt"])
        self.assertEqual(result["status"], "materialized")
        self.assertEqual(result["tree"],self.git("write-tree").strip())
        self.assertEqual((self.root/"tools/a.txt").read_text(),"new\n")
        self.assertFalse(result["regression_verified"])

    def test_scope_rejection_is_nonmutating(self):
        before = self.git("write-tree")
        objects_before = self.git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)")
        with self.assertRaises(ValueError):
            materialize(self.proposal("outside.txt"),self.root)
        self.assertEqual(self.git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)"), objects_before)
        self.assertEqual(self.git("write-tree"),before)
        self.assertEqual(self.git("status","--porcelain"),"")

    def test_rename_into_scope_rejects_original_path(self):
        self.git("config", "diff.renames", "true")
        self.git("mv", "outside.txt", "tools/outside.txt")
        proposal = {"base": self.base, "patch": self.git("diff", "--cached", "--binary", "-M")}
        self.git("reset", "--hard", self.base)
        self.assertIn("rename from outside.txt", proposal["patch"])
        with self.assertRaisesRegex(ValueError, "outside source scope"):
            materialize(proposal, self.root)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertTrue((self.root/"outside.txt").is_file())
        self.assertFalse((self.root/"tools/outside.txt").exists())

    def test_recount(self):
        proposal = self.proposal("tools/a.txt")
        proposal["patch"] = proposal["patch"].replace("@@ -1 +1 @@","@@ -1,2 +1,2 @@")
        materialize(proposal,self.root)
        self.assertEqual((self.root/"tools/a.txt").read_text(),"new\n")

    def test_stale_base(self):
        proposal = self.proposal("tools/a.txt")
        proposal["base"] = "0"*40
        with self.assertRaises(ValueError):
            materialize(proposal,self.root)
        self.assertEqual(self.git("status","--porcelain"),"")

    def test_symlink_rejection_is_nonmutating(self):
        proposal = {"base":self.base,"patch":"diff --git a/tools/link b/tools/link\nnew file mode 120000\n--- /dev/null\n+++ b/tools/link\n@@ -0,0 +1 @@\n+outside.txt\n"}
        with self.assertRaises(ValueError):
            materialize(proposal,self.root)
        self.assertEqual(self.git("status","--porcelain"),"")

    def test_ambient_git_index_is_ignored(self):
        with patch.dict(os.environ, {"GIT_INDEX_FILE":str(self.root/"absent-index")}):
            result = materialize(self.proposal("tools/a.txt"),self.root)
        self.assertEqual(result["tree"],self.git("write-tree").strip())
        self.assertFalse((self.root/"absent-index").exists())

    def test_sparse_checkout_rejected(self):
        self.git("sparse-checkout", "set", "--no-cone", "/outside.txt")
        before = self.git("write-tree")
        with self.assertRaisesRegex(ValueError, "sparse checkout"):
            materialize(self.proposal("tools/a.txt"), self.root)
        self.assertEqual(self.git("write-tree"), before)
        self.assertFalse((self.root/"tools/a.txt").exists())

    def test_dirty_checkout_rejected(self):
        (self.root/"tools/a.txt").write_text("uncommitted\n")
        with self.assertRaises(ValueError):
            materialize(self.proposal("tools/a.txt"),self.root)
        self.assertEqual((self.root/"tools/a.txt").read_text(),"uncommitted\n")

if __name__ == "__main__":
    unittest.main()
