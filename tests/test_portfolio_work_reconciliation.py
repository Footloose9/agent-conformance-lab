import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from portfolio_work_reconciliation import reconcile

class ReconciliationTests(unittest.TestCase):
    def test_states(self):
        d = {"schema": "portfolio-discovery.v1", "work": [{"work_key": "a"*64}, {"work_key": "b"*64}, {"work_key": "c"*64}]}
        r = {"schema": "portfolio-work-receipts.v1", "receipts": [
            {"work_key": "b"*64, "status": "completed", "result_sha256": "d"*64},
            {"work_key": "c"*64, "status": "completed", "result_sha256": "d"*64},
            {"work_key": "c"*64, "status": "completed", "result_sha256": "e"*64}]}
        self.assertEqual([x["state"] for x in reconcile(d,r)["work"]], ["review_required","receipt_present","conflicting_receipts"])
    def test_invalid_schema(self):
        with self.assertRaises(ValueError):
            reconcile({}, {})

if __name__ == "__main__":
    unittest.main()
