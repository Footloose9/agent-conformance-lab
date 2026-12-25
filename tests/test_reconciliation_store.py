import tempfile
import unittest
from pathlib import Path
from tools.reconciliation_store import retain, reconcile

class RetentionTests(unittest.TestCase):
    def test_identity_and_corruption(self):
        with tempfile.TemporaryDirectory() as root:
            a=retain(root,{"a":1,"b":2})
            self.assertEqual(a,retain(root,{"b":2,"a":1}))
            self.assertEqual(len(list(Path(root).iterdir())),1)
            (Path(root)/(a+".json")).write_text("corrupt")
            with self.assertRaises(ValueError):
                retain(root,{"a":1,"b":2})
    def test_reconciliation_replay(self):
        with tempfile.TemporaryDirectory() as root:
            census={"complete":True}
            work={"census_complete":True,"work":[{"repository":"fixture","action":"recover"}]}
            self.assertEqual(reconcile(root,census,work),reconcile(root,census,work))
            self.assertEqual(len(list(Path(root).iterdir())),2)
