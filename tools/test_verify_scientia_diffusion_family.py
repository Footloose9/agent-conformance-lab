import unittest

from tools.verify_scientia_diffusion_family import validate


def family_fixture():
    return {
        "family_id": "scientia.diffusion-foundation.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledgers": [
            "docs/data/graph_diffusion_falsifiers.json",
            "docs/data/spectral_diffusion_energy_falsifiers.json",
            "docs/data/conserved_mass_entropy_falsifiers.json",
        ],
        "accepted_families": [{"fixture_count": 156}, {"fixture_count": 324}],
        "boundary_controls": [
            {"expected_classification": "outside_premises", "expected_promotion": "refused"}
            for _ in range(4)
        ],
    }


def parent_fixture(connection_id):
    return {
        "connection_id": connection_id,
        "cases": [
            {"classification": "in_scope", "expected": {"promotion": "accepted"}},
            *[
                {"classification": "outside_premises", "expected": {"promotion": "refused"}}
                for _ in range(4)
            ],
        ],
    }


class ScientiaDiffusionFamilyConsumerTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "repositories": [{
                "repository": "Footloose9/scientia-universalis",
                "branch": "main",
                "verification_mode": "pinned_snapshot",
                "expected_head_sha": "a" * 40,
            }]
        }
        self.files = {
            "docs/data/diffusion_family_r002.json": family_fixture(),
            "docs/data/graph_diffusion_falsifiers.json": parent_fixture("graph-diffusion-consensus"),
            "docs/data/spectral_diffusion_energy_falsifiers.json": parent_fixture("spectral-diffusion-energy"),
            "docs/data/conserved_mass_entropy_falsifiers.json": parent_fixture("conserved-mass-entropy"),
        }

    def resolve(self, repository, branch):
        return "a" * 40

    def fetch(self, repository, ref, path):
        return self.files[path]

    def test_verified_family_and_parents_pass(self):
        errors, result = validate(self.manifest, self.resolve, self.fetch)
        self.assertEqual(errors, [])
        self.assertEqual(result["family_id"], "scientia.diffusion-foundation.r002")
        self.assertEqual(result["parent_ledger_count"], 3)

    def test_head_mismatch_fails_closed(self):
        errors, _ = validate(self.manifest, lambda *_: "b" * 40, self.fetch)
        self.assertTrue(any("expected" in error for error in errors))

    def test_parent_disposition_mismatch_fails_closed(self):
        broken = dict(self.files["docs/data/graph_diffusion_falsifiers.json"])
        broken["cases"] = broken["cases"][:-1]
        self.files["docs/data/graph_diffusion_falsifiers.json"] = broken
        errors, _ = validate(self.manifest, self.resolve, self.fetch)
        self.assertTrue(any("exactly five" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
