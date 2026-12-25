import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import portfolio_dispatch_plan as d

class DispatchTests(unittest.TestCase):
    def test_reuse_and_changed_evidence(self):
        repo = "footloose9/acpx"
        body = "Regression investigation"
        work = {"repository": repo, "issue": 1, "issue_body_sha256": hashlib.sha256(body.encode()).hexdigest()}
        work["source_head"] = "a" * 40
        work["work_key"] = hashlib.sha256(json.dumps(work, sort_keys=True).encode()).hexdigest()
        def responses(body, head="a" * 40):
            return [{"default_branch": "main"}, {"sha": head}, {"state": "open", "body": body}]
        with tempfile.TemporaryDirectory() as tmp:
            q = Path(tmp)/"queue"; q.mkdir()
            r = Path(tmp)/"results"; r.mkdir()
            with patch.object(d, "get", side_effect=responses(body)*2):
                first = d.plan({"work":[work]}, q, r)["work"][0]
                self.assertEqual(first["state"], "review_proposed")
                (q/"packet.json").write_text(json.dumps(first["packet"]))
                (r/"result.json").write_text(json.dumps({"status":"completed","packet_sha256":first["packet_sha256"]}))
                second = d.plan({"work":[work]}, q, r)["work"][0]
                self.assertEqual(second["state"], "reuse_advisory")
                self.assertFalse(second["source_revision_verified_by_advisory"])
                self.assertFalse(second["engineering_complete"])
                self.assertEqual(first["execution_binding"], second["execution_binding"])
                self.assertEqual(len(second["advisory_receipts"]), 1)
            with patch.object(d, "get", side_effect=responses("changed")):
                self.assertEqual(d.plan({"work":[work]}, q, r)["work"][0]["state"], "rediscover")

            with patch.object(d, "get", side_effect=responses(body, "b"*40)):
                self.assertEqual(d.plan({"work":[work]}, q, r)["work"][0]["state"], "rediscover")
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                d.plan({"work":[dict(work, work_key="0"*64)]}, q, r)

if __name__ == "__main__":
    unittest.main()
