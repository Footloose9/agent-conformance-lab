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
        with tempfile.TemporaryDirectory() as tmp:
            q = Path(tmp)/"queue"; q.mkdir()
            r = Path(tmp)/"results"; r.mkdir()
            with patch.object(d, "get", return_value={"state":"open","body":body}):
                first = d.plan({"work":[work]}, q, r)["work"][0]
                self.assertEqual(first["state"], "review_proposed")
                (q/"packet.json").write_text(json.dumps(first["packet"]))
                (r/"result.json").write_text(json.dumps({"status":"completed","packet_sha256":first["packet_sha256"]}))
                second = d.plan({"work":[work]}, q, r)["work"][0]
                self.assertEqual(second["state"], "reuse_advisory")
                self.assertFalse(second["source_revision_verified_by_advisory"])
            with patch.object(d, "get", return_value={"state":"open","body":"changed"}):
                self.assertEqual(d.plan({"work":[work]}, q, r)["work"][0]["state"], "rediscover")

if __name__ == "__main__":
    unittest.main()
