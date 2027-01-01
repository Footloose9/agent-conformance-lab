import sys
from urllib.error import HTTPError
from email.message import Message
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

    def test_rate_limit_does_not_retry_anonymously(self):
        for header, value in [("X-RateLimit-Remaining", "0"), ("Retry-After", "60")]:
            headers = Message()
            headers[header] = value
            error = HTTPError("https://api.github.com/repos/example", 403, "limited", headers, None)
            with patch.dict(d.os.environ, {"GITHUB_TOKEN":"synthetic"}), patch.object(d, "urlopen", side_effect=error) as request:
                with self.assertRaises(HTTPError):
                    d.get("repos/example")
                self.assertEqual(request.call_count, 1)

    def test_public_403_defers_only_after_git_reachability(self):
        headers = Message()
        error = HTTPError("https://api.github.com/repos/example", 403, "forbidden", headers, None)
        with patch.object(d, "PORTFOLIO", {"footloose9/acpx"}), patch.object(d, "get", side_effect=error), patch.object(d, "public_git_reachable", return_value=True):
            result = d.discover()
        self.assertEqual(result["observation_status"], "degraded_rate_limited")
        self.assertEqual(result["deferred_repositories"], ["footloose9/acpx"])

        with patch.object(d, "PORTFOLIO", {"footloose9/acpx"}), patch.object(d, "get", side_effect=error), patch.object(d, "public_git_reachable", return_value=False):
            with self.assertRaises(HTTPError):
                d.discover()

    def test_private_rejected(self):
        with patch.object(d, "PORTFOLIO", {"footloose9/acpx"}), patch.object(d, "get", return_value={"private": True}):
            with self.assertRaises(ValueError):
                d.discover()


if __name__ == "__main__":
    unittest.main()
