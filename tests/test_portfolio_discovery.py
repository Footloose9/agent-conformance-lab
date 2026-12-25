import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import portfolio_discovery as d

class DiscoveryTests(unittest.TestCase):
    def test_identity_and_exclusion(self):
        def run(head, body):
            def get(path):
                if "/commits/" in path:
                    return {"sha": head}
                if "/issues?" in path:
                    return [{"number": 1, "title": "Work", "body": body},
                            {"number": 2, "pull_request": {}}]
                return {"private": False, "visibility": "public", "default_branch": "main"}
            with patch.object(d, "PORTFOLIO", {"footloose9/acpx"}), patch.object(d, "get", get):
                return d.discover()["work"]
        a = run("a"*40, "first")
        self.assertEqual(len(a), 1)
        self.assertEqual(a, run("a"*40, "first"))
        self.assertNotEqual(a[0]["work_key"], run("b"*40, "first")[0]["work_key"])
        self.assertNotEqual(a[0]["work_key"], run("a"*40, "second")[0]["work_key"])

    def test_private_rejected(self):
        with patch.object(d, "PORTFOLIO", {"footloose9/acpx"}), patch.object(d, "get", return_value={"private": True}):
            with self.assertRaises(ValueError):
                d.discover()

if __name__ == "__main__":
    unittest.main()
