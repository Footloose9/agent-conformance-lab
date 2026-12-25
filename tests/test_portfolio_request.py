import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from portfolio_request import build, PORTFOLIO


class PortfolioRequestTests(unittest.TestCase):
    def test_all_repositories(self):
        for repo in PORTFOLIO:
            key, packet = build(repo, 1, "Public evidence")
            self.assertEqual(len(key), 64)
            self.assertFalse(packet["approved_for_external_inference"])
            self.assertEqual(packet["evidence"][0]["repository"], repo)

    def test_stable_identity(self):
        self.assertEqual(build("Footloose9/acpx", 1, "Evidence"),
                         build("footloose9/acpx", 1, "Evidence"))

    def test_changed_evidence(self):
        self.assertNotEqual(build("footloose9/acpx", 1, "A")[0],
                            build("footloose9/acpx", 1, "B")[0])

    def test_reject_outside_scope(self):
        with self.assertRaises(ValueError):
            build("footloose9/soho-brain", 1, "Evidence")

    def test_reject_invalid_input(self):
        for issue, excerpt in [(0, "A"), (True, "A"), (1, ""), (1, "x"*6001)]:
            with self.assertRaises(ValueError):
                build("footloose9/acpx", issue, excerpt)


if __name__ == "__main__":
    unittest.main()
