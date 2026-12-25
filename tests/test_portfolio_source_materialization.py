"""Synthetic regression cases for isolated source materialization."""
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
        self.assertEqual(result["tree"],self.git("write-tree").strip())
        self.assertEqual((self.root/"tools/a.txt").read_text(),"new\n")
        self.assertFalse(result["regression_verified"])

    def test_scope_rejection_is_nonmutating(self):
        before = self.git("write-tree")
        with self.assertRaises(ValueError):
            materialize(self.proposal("outside.txt"),self.root)
        self.assertEqual(self.git("write-tree"),before)
        self.assertEqual(self.git("status","--porcelain"),"")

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

if __name__ == "__main__":
    unittest.main()
