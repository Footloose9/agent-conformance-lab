import copy
import unittest
from unittest.mock import patch

from tools import verify_scientia_diffusion_family as verifier


class ScientiaReviewedPinTests(unittest.TestCase):
    def setUp(self):
        self.pin = "a" * 40
        self.live = "b" * 40
        self.manifest = {
            "observation_mode": "manifest_scoped_live_observation",
            "retained_reviewed_heads": {verifier.SCIENTIA: self.pin},
        }
        self.expected = {"family.json": {
            "family_id": "fixture", "counts": [1],
            "parent_paths": ["parent.json"], "parent_ids": {"parent.json": "p"},
        }}
        self.values = {
            "family.json": {
                "family_id": "fixture", "ledger_type": "parameterized_family_falsification",
                "accepted_family": {"fixture_count": 1},
                "boundary_controls": [
                    {"expected_classification": "outside_premises",
                     "expected_promotion": "refused"} for _ in range(4)
                ],
                "parent_ledger": "parent.json",
            },
            "parent.json": {
                "connection_id": "p",
                "cases": [{"classification": "in_scope", "expected": {"promotion": "accepted"}}]
                + [{"classification": "outside_premises", "expected": {"promotion": "refused"}}
                   for _ in range(4)],
            },
        }
        self.current = copy.deepcopy(self.values)

    def verify(self):
        def fetch(repository, ref, path):
            self.assertEqual(repository, verifier.SCIENTIA)
            self.assertIn(ref, (self.pin, self.live))
            return (self.values if ref == self.pin else self.current)[path]
        with patch.object(verifier, "FAMILY_EXPECTATIONS", self.expected):
            return verifier.validate(self.manifest, lambda repo, branch: self.live, fetch)

    def test_unrelated_head_advancement_preserves_reviewed_pin(self):
        errors, result = self.verify()
        self.assertEqual(errors, [])
        self.assertEqual(result["expected_head_sha"], self.pin)
        self.assertEqual(result["live_head_sha"], self.live)

    def test_changed_family_refused_even_if_contract_counts_match(self):
        self.current["family.json"]["extra"] = "unreviewed"
        errors, _ = self.verify()
        self.assertTrue(any("differs from reviewed pin" in error for error in errors))

    def test_changed_parent_refused(self):
        self.current["parent.json"]["extra"] = "unreviewed"
        errors, _ = self.verify()
        self.assertTrue(any("differs from reviewed pin" in error for error in errors))

    def test_missing_pin_refused(self):
        self.manifest["retained_reviewed_heads"] = {}
        errors, _ = self.verify()
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
