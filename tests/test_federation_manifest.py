import json
import unittest
from pathlib import Path

from tools.validate_federation_manifest import build_plan, validate_manifest


class FederationManifestTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.manifest = json.loads(
            (root / "registry" / "federation-manifest-v1.json").read_text(encoding="utf-8")
        )

    def test_manifest_declares_exactly_six_active_repositories(self):
        rows = validate_manifest(self.manifest)
        self.assertEqual(len(rows), 6)
        self.assertEqual(len({row["repository"] for row in rows}), 6)

    def test_contract_policy_is_non_promoting(self):
        validate_manifest(self.manifest)
        self.assertEqual(self.manifest["dogfood_policy"]["initial_mode"], "contract-only")
        self.assertIn("never implicit", self.manifest["dogfood_policy"]["promotion"])

    def test_plan_is_complete_for_six_by_six_matrix(self):
        validate_manifest(self.manifest)
        rows = {row["repository"]: [] for row in self.manifest["active_repositories"]}
        plan = build_plan(self.manifest, rows)
        self.assertEqual(plan["repository_count"], 6)
        self.assertEqual(plan["pair_count"], 36)
        self.assertTrue(plan["include_self_tests"])
        self.assertTrue(all(pair["status"] == "ready" for pair in plan["pairs"]))


if __name__ == "__main__":
    unittest.main()
