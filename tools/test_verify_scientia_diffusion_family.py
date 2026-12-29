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
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def coordinate_family_fixture():
    return {
        "family_id": "scientia.coordinate-hamiltonian.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/coordinate_hamiltonian_falsifiers.json",
        "accepted_family": {"fixture_count": 1728},
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def transport_family_fixture():
    return {
        "family_id": "scientia.transport-optimization-certificates.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/transport_optimization_certificates_falsifiers.json",
        "accepted_family": {"fixture_count": 243},
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def bilinear_family_fixture():
    return {
        "family_id": "scientia.bilinear-coordinate-invariance.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/bilinear_coordinate_invariance_falsifiers.json",
        "accepted_family": {"fixture_count": 11664},
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def graph_family_fixture():
    return {
        "family_id": "scientia.graph-relabeling.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/graph_relabeling_falsifiers.json",
        "accepted_family": {"fixture_count": 8424},
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def hamiltonian_family_fixture():
    return {
        "family_id": "scientia.hamiltonian-midpoint.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/hamiltonian_midpoint_falsifiers.json",
        "accepted_family": {"fixture_count": 100},
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def dirichlet_family_fixture():
    return {
        "family_id": "scientia.dirichlet-minimum.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/dirichlet_minimum_falsifiers.json",
        "accepted_family": {"fixture_count": 400},
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def entropy_family_fixture():
    return {
        "family_id": "scientia.entropy-mixing.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/entropy_mixing_falsifiers.json",
        "parameterization": {
            "accepted_families": [{"fixture_count": 209}, {"fixture_count": 552}]
        },
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }


def fourier_family_fixture():
    return {
        "family_id": "scientia.fourier-periodic.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/fourier_periodic_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"fixture_count": 625},
                {"fixture_count": 256},
            ]
        },
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }

def graph_inference_family_fixture():
    return {
        "family_id": "scientia.graph-profile-inference.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/graph_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"fixture_count": 64},
                {"fixture_count": 27},
            ]
        },
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }

def graph_parent_fixture():
    return {
        "ledger_id": "scientia-graph-falsifiers-r001",
        "cases": [
            {
                "evidence_class": "finite_computation",
                "review_status": "reproduced_by_exact_test",
            }
            for _ in range(4)
        ],
    }


def joint_information_family_fixture():
    return {
        "family_id": "scientia.joint-information.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/joint_information_falsifiers.json",
        "accepted_family": {"fixture_count": 12},
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }

def linear_resistive_family_fixture():
    return {
        "family_id": "scientia.linear-resistive-network.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/linear_resistive_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"fixture_count": 1225},
                {"fixture_count": 4900},
            ]
        },
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }

def lp_duality_family_fixture():
    return {
        "family_id": "scientia.lp-duality.r002",
        "ledger_type": "parameterized_family_falsification",
        "parent_ledger": "docs/data/lp_duality_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"fixture_count": 81},
                {"fixture_count": 18},
            ]
        },
        "boundary_controls": [
            {
                "expected_classification": "outside_premises",
                "expected_promotion": "refused",
            }
            for _ in range(4)
        ],
    }

def parent_fixture(connection_id):
    return {
        "connection_id": connection_id,
        "cases": [
            {"classification": "in_scope", "expected": {"promotion": "accepted"}},
            *[
                {
                    "classification": "outside_premises",
                    "expected": {"promotion": "refused"},
                }
                for _ in range(4)
            ],
        ],
    }


class ScientiaR002FamilyConsumerTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "repositories": [
                {
                    "repository": "Footloose9/scientia-universalis",
                    "branch": "main",
                    "verification_mode": "pinned_snapshot",
                    "expected_head_sha": "a" * 40,
                }
            ]
        }
        self.files = {
            "docs/data/diffusion_family_r002.json": family_fixture(),
            "docs/data/coordinate_hamiltonian_family_r002.json": (
                coordinate_family_fixture()
            ),
            "docs/data/transport_optimization_certificates_family_r002.json": (
                transport_family_fixture()
            ),
            "docs/data/bilinear_coordinate_invariance_family_r002.json": (
                bilinear_family_fixture()
            ),
            "docs/data/graph_relabeling_family_r002.json": graph_family_fixture(),
            "docs/data/hamiltonian_midpoint_family_r002.json": hamiltonian_family_fixture(),
            "docs/data/dirichlet_minimum_family_r002.json": dirichlet_family_fixture(),
            "docs/data/entropy_mixing_family_r002.json": entropy_family_fixture(),
            "docs/data/fourier_periodic_family_r002.json": fourier_family_fixture(),
            "docs/data/graph_profile_inference_family_r002.json": graph_inference_family_fixture(),
            "docs/data/joint_information_family_r002.json": joint_information_family_fixture(),
            "docs/data/linear_resistive_family_r002.json": linear_resistive_family_fixture(),
            "docs/data/lp_duality_family_r002.json": lp_duality_family_fixture(),
            "docs/data/graph_diffusion_falsifiers.json": parent_fixture(
                "graph-diffusion-consensus"
            ),
            "docs/data/spectral_diffusion_energy_falsifiers.json": parent_fixture(
                "spectral-diffusion-energy"
            ),
            "docs/data/conserved_mass_entropy_falsifiers.json": parent_fixture(
                "conserved-mass-entropy"
            ),
            "docs/data/coordinate_hamiltonian_falsifiers.json": parent_fixture(
                "coordinate-hamiltonian"
            ),
            "docs/data/transport_optimization_certificates_falsifiers.json": (
                parent_fixture("transport-optimization-certificates")
            ),
            "docs/data/bilinear_coordinate_invariance_falsifiers.json": parent_fixture(
                "bilinear-coordinate-invariance"
            ),
            "docs/data/graph_relabeling_falsifiers.json": parent_fixture(
                "graph-relabeling"
            ),
            "docs/data/hamiltonian_midpoint_falsifiers.json": parent_fixture(
                "hamiltonian-midpoint"
            ),
            "docs/data/dirichlet_minimum_falsifiers.json": parent_fixture(
                "dirichlet-minimum"
            ),
            "docs/data/entropy_mixing_falsifiers.json": parent_fixture(
                "entropy-mixing"
            ),
            "docs/data/fourier_periodic_falsifiers.json": parent_fixture(
                "fourier-periodic-systems"
            ),
            "docs/data/graph_falsifiers.json": graph_parent_fixture(),
            "docs/data/joint_information_falsifiers.json": parent_fixture(
                "joint-information"
            ),
            "docs/data/linear_resistive_falsifiers.json": parent_fixture(
                "linear-resistive-network"
            ),
            "docs/data/lp_duality_falsifiers.json": parent_fixture(
                "lp-duality"
            ),
        }

    def resolve(self, repository, branch):
        return "a" * 40

    def fetch(self, repository, ref, path):
        return self.files[path]

    def test_verified_families_and_parents_pass(self):
        errors, result = validate(self.manifest, self.resolve, self.fetch)
        self.assertEqual(errors, [])
        self.assertEqual(result["family_count"], 13)
        self.assertEqual(result["parent_ledger_count"], 15)
        self.assertEqual(
            result["family_ids"],
            [
                "scientia.diffusion-foundation.r002",
                "scientia.coordinate-hamiltonian.r002",
                "scientia.transport-optimization-certificates.r002",
                "scientia.bilinear-coordinate-invariance.r002",
                "scientia.graph-relabeling.r002",
                "scientia.hamiltonian-midpoint.r002",
                "scientia.dirichlet-minimum.r002",
                "scientia.entropy-mixing.r002",
                "scientia.fourier-periodic.r002",
                "scientia.graph-profile-inference.r002",
                "scientia.joint-information.r002",
                "scientia.linear-resistive-network.r002",
                "scientia.lp-duality.r002",
            ],
        )

    def test_head_mismatch_fails_closed(self):
        errors, _ = validate(self.manifest, lambda *_: "b" * 40, self.fetch)
        self.assertTrue(any("expected" in error for error in errors))

    def test_parent_disposition_mismatch_fails_closed(self):
        broken = dict(self.files["docs/data/graph_diffusion_falsifiers.json"])
        broken["cases"] = broken["cases"][:-1]
        self.files["docs/data/graph_diffusion_falsifiers.json"] = broken
        errors, _ = validate(self.manifest, self.resolve, self.fetch)
        self.assertTrue(any("exactly five" in error for error in errors))

    def test_coordinate_count_mismatch_fails_closed(self):
        broken = dict(self.files["docs/data/coordinate_hamiltonian_family_r002.json"])
        broken["accepted_family"] = {"fixture_count": 1727}
        self.files["docs/data/coordinate_hamiltonian_family_r002.json"] = broken
        errors, _ = validate(self.manifest, self.resolve, self.fetch)
        self.assertTrue(any("coordinate_hamiltonian_family_r002.json" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
