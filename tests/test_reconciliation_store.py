import tempfile
import unittest
from pathlib import Path
from tools.reconciliation_store import retain, reconcile, load_retained, historical_census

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

    def test_verified_historical_readback(self):
        with tempfile.TemporaryDirectory() as root:
            record = {"repository": "fixture", "attempt": 1}
            key = retain(root, record)
            self.assertEqual(load_retained(root, key), record)
            with self.assertRaises(ValueError):
                load_retained(root, "../foreign")
            with self.assertRaises(FileNotFoundError):
                load_retained(root, "0"*64)
            (Path(root)/(key+".json")).write_text('{"attempt":2}')
            with self.assertRaises(ValueError):
                load_retained(root, key)

    def test_historical_census_link(self):
        with tempfile.TemporaryDirectory() as root:
            census = {"schema": "integration-census-v1", "complete": True,
                      "repositories": []}
            work = {"census_complete": True, "work": []}
            key = reconcile(root, census, work)
            self.assertEqual(historical_census(root, key), census)
            record = load_retained(root, key)
            bad = retain(root, dict(record, complete=False))
            with self.assertRaises(ValueError):
                historical_census(root, bad)
            (Path(root)/(record["census_digest"]+".json")).write_text("{}")
            with self.assertRaises(ValueError):
                historical_census(root, key)
