import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from portfolio_work_reconciliation import advisory_receipts, reconcile
import hashlib
import json

class ReconciliationTests(unittest.TestCase):
    def test_states(self):
        d = {"schema": "portfolio-discovery.v1", "work": [{"work_key": "a"*64}, {"work_key": "b"*64}, {"work_key": "c"*64}]}
        r = {"schema": "portfolio-work-receipts.v1", "receipts": [
            {"work_key": "b"*64, "status": "completed", "result_sha256": "d"*64},
            {"work_key": "c"*64, "status": "completed", "result_sha256": "d"*64},
            {"work_key": "c"*64, "status": "completed", "result_sha256": "e"*64}]}
        self.assertEqual([x["state"] for x in reconcile(d,r)["work"]], ["review_required","receipt_present","conflicting_receipts"])

    def test_dependency_aware_binding_and_legacy_compatibility(self):
        key = "a" * 64
        packet = "b" * 64
        dependencies = ["foundation", "acpx/upstream-compatibility", "foundation"]
        binding = hashlib.sha256(
            json.dumps([key, packet, sorted(set(dependencies))], separators=(",", ":")).encode()
        ).hexdigest()
        plan = {
            "schema": "portfolio-dispatch-plan.v1",
            "work": [{
                "work_key": key,
                "packet_sha256": packet,
                "dependencies": dependencies,
                "execution_binding": binding,
                "advisory_receipts": [],
            }],
        }
        self.assertEqual(advisory_receipts(plan)["receipts"], [])

        legacy_binding = hashlib.sha256(
            json.dumps([key, packet], separators=(",", ":")).encode()
        ).hexdigest()
        legacy = {
            "schema": "portfolio-dispatch-plan.v1",
            "work": [{
                "work_key": key,
                "packet_sha256": packet,
                "execution_binding": legacy_binding,
                "advisory_receipts": [],
            }],
        }
        self.assertEqual(advisory_receipts(legacy)["receipts"], [])

    def test_invalid_schema(self):
        with self.assertRaises(ValueError):
            reconcile({}, {})

if __name__ == "__main__":
    unittest.main()
