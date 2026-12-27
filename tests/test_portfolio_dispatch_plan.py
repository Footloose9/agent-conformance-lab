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
    def test_obligation_stable_across_revisions_but_execution_changes(self):
        body = "Regression investigation"
        digest = hashlib.sha256(body.encode()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            q = Path(tmp)/"queue"; q.mkdir()
            r = Path(tmp)/"results"; r.mkdir()
            rows = []
            for repo, head in [("Footloose9/acpx", "a"*40), ("footloose9/acpx", "b"*40)]:
                work = {"repository":repo, "issue":1, "source_head":head, "issue_body_sha256":digest}
                work["work_key"] = hashlib.sha256(json.dumps(work, sort_keys=True).encode()).hexdigest()
                with patch.object(d, "get", side_effect=[{"default_branch":"main"}, {"sha":head}, {"state":"open","body":body}]):
                    rows.append(d.plan({"work":[work]}, q, r)["engineering_work"][0])
            self.assertEqual(rows[0]["obligation_key"], rows[1]["obligation_key"])
            self.assertNotEqual(rows[0]["engineering_key"], rows[1]["engineering_key"])
            self.assertNotEqual(rows[0]["obligation_key"], d.obligation_key("footloose9/acpx", 2, digest))
            self.assertNotEqual(rows[0]["obligation_key"], d.obligation_key("footloose9/acpx", 1, "0"*64))
            self.assertFalse(rows[1]["engineering_complete"])


    def test_declared_dependencies_are_propagated(self):
        body = "Regression investigation\n\nfederation-depends-on: foundation, acpx/upstream-compatibility, foundation\n"
        digest = hashlib.sha256(body.encode()).hexdigest()
        work = {
            "repository": "Footloose9/acpx",
            "issue": 17,
            "source_head": "a" * 40,
            "issue_body_sha256": digest,
        }
        work["work_key"] = hashlib.sha256(json.dumps(work, sort_keys=True).encode()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            q = Path(tmp) / "queue"
            r = Path(tmp) / "results"
            q.mkdir()
            r.mkdir()
            responses = [
                {"default_branch": "main"},
                {"sha": work["source_head"]},
                {"state": "open", "body": body},
            ]
            with patch.object(d, "get", side_effect=responses):
                result = d.plan({"work": [work]}, q, r)
        self.assertEqual(
            result["work"][0]["dependencies"],
            ["acpx/upstream-compatibility", "foundation"],
        )
        self.assertEqual(
            result["engineering_work"][0]["dependencies"],
            ["acpx/upstream-compatibility", "foundation"],
        )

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
