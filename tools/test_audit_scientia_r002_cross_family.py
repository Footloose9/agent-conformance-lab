import copy
import unittest

from tools.audit_scientia_r002_cross_family import audit


FAMILIES = {
    "docs/data/diffusion_family_r002.json": {
        "family_id": "scientia.diffusion-foundation.r002",
        "parent_ledgers": [
            "docs/data/graph_diffusion_falsifiers.json",
            "docs/data/spectral_diffusion_energy_falsifiers.json",
            "docs/data/conserved_mass_entropy_falsifiers.json",
        ],
        "accepted_families": [
            {"id": "D-A", "fixture_count": 156},
            {"id": "D-B", "fixture_count": 324},
        ],
        "boundary_controls": [],
    },
    "docs/data/coordinate_hamiltonian_family_r002.json": {
        "family_id": "scientia.coordinate-hamiltonian.r002",
        "source_connection": "coordinate-hamiltonian",
        "parent_ledger": "docs/data/coordinate_hamiltonian_falsifiers.json",
        "accepted_family": {"id": "CH-A", "fixture_count": 1728},
        "boundary_controls": [],
    },
    "docs/data/transport_optimization_certificates_family_r002.json": {
        "family_id": "scientia.transport-optimization-certificates.r002",
        "source_connection": "transport-optimization-certificates",
        "parent_ledger": "docs/data/transport_optimization_certificates_falsifiers.json",
        "accepted_family": {"id": "TOC-A", "fixture_count": 243},
        "boundary_controls": [],
    },
    "docs/data/bilinear_coordinate_invariance_family_r002.json": {
        "family_id": "scientia.bilinear-coordinate-invariance.r002",
        "source_connection": "bilinear-coordinate-invariance",
        "parent_ledger": "docs/data/bilinear_coordinate_invariance_falsifiers.json",
        "accepted_family": {"id": "BCI-A", "fixture_count": 11664},
        "boundary_controls": [],
    },
    "docs/data/graph_relabeling_family_r002.json": {
        "family_id": "scientia.graph-relabeling.r002",
        "source_connection": "graph-relabeling",
        "parent_ledger": "docs/data/graph_relabeling_falsifiers.json",
        "accepted_family": {"id": "GR-A", "fixture_count": 8424},
        "boundary_controls": [],
    },
    "docs/data/hamiltonian_midpoint_family_r002.json": {
        "family_id": "scientia.hamiltonian-midpoint.r002",
        "source_connection": "hamiltonian-midpoint",
        "parent_ledger": "docs/data/hamiltonian_midpoint_falsifiers.json",
        "accepted_family": {"id": "HM-A", "fixture_count": 100},
        "boundary_controls": [],
    },
    "docs/data/dirichlet_minimum_family_r002.json": {
        "family_id": "scientia.dirichlet-minimum.r002",
        "source_connection": "dirichlet-minimum",
        "parent_ledger": "docs/data/dirichlet_minimum_falsifiers.json",
        "accepted_family": {"id": "DM-A", "fixture_count": 400},
        "boundary_controls": [],
    },
    "docs/data/entropy_mixing_family_r002.json": {
        "family_id": "scientia.entropy-mixing.r002",
        "source_connection": "entropy-mixing",
        "parent_ledger": "docs/data/entropy_mixing_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"id": "EM-A", "fixture_count": 209},
                {"id": "EM-B", "fixture_count": 552},
            ]
        },
        "boundary_controls": [],
    },
    "docs/data/fourier_periodic_family_r002.json": {
        "family_id": "scientia.fourier-periodic.r002",
        "source_connection": "fourier-periodic-systems",
        "parent_ledger": "docs/data/fourier_periodic_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"id": "FPS-A", "fixture_count": 625},
                {"id": "FPS-B", "fixture_count": 256},
            ]
        },
        "boundary_controls": [],
    },
    "docs/data/graph_profile_inference_family_r002.json": {
        "family_id": "scientia.graph-profile-inference.r002",
        "source_connection": "graph-profile-inference",
        "parent_ledger": "docs/data/graph_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"id": "GF-A", "fixture_count": 64},
                {"id": "GF-B", "fixture_count": 27},
            ]
        },
        "boundary_controls": [],
    },
    "docs/data/joint_information_family_r002.json": {
        "family_id": "scientia.joint-information.r002",
        "source_connection": "joint-information",
        "parent_ledger": "docs/data/joint_information_falsifiers.json",
        "accepted_family": {"id": "JI-A", "fixture_count": 12},
        "boundary_controls": [],
    },
    "docs/data/linear_resistive_family_r002.json": {
        "family_id": "scientia.linear-resistive-network.r002",
        "source_connection": "linear-resistive-network",
        "parent_ledger": "docs/data/linear_resistive_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"id": "LRN-A", "fixture_count": 1225},
                {"id": "LRN-B", "fixture_count": 4900},
            ]
        },
        "boundary_controls": [],
    },
    "docs/data/lp_duality_family_r002.json": {
        "family_id": "scientia.lp-duality.r002",
        "source_connection": "lp-duality",
        "parent_ledger": "docs/data/lp_duality_falsifiers.json",
        "parameterization": {
            "accepted_families": [
                {"id": "LPD-A", "fixture_count": 81},
                {"id": "LPD-B", "fixture_count": 18},
            ]
        },
        "boundary_controls": [],
    },
}

PARENTS = {
    "docs/data/graph_diffusion_falsifiers.json": "graph-diffusion-consensus",
    "docs/data/spectral_diffusion_energy_falsifiers.json": "spectral-diffusion-energy",
    "docs/data/conserved_mass_entropy_falsifiers.json": "conserved-mass-entropy",
    "docs/data/coordinate_hamiltonian_falsifiers.json": "coordinate-hamiltonian",
    "docs/data/transport_optimization_certificates_falsifiers.json": (
        "transport-optimization-certificates"
    ),
    "docs/data/bilinear_coordinate_invariance_falsifiers.json": (
        "bilinear-coordinate-invariance"
    ),
    "docs/data/graph_relabeling_falsifiers.json": "graph-relabeling",
    "docs/data/hamiltonian_midpoint_falsifiers.json": "hamiltonian-midpoint",
    "docs/data/dirichlet_minimum_falsifiers.json": "dirichlet-minimum",
    "docs/data/entropy_mixing_falsifiers.json": "entropy-mixing",
    "docs/data/fourier_periodic_falsifiers.json": "fourier-periodic-systems",
    "docs/data/graph_falsifiers.json": "scientia-graph-falsifiers-r001",
    "docs/data/joint_information_falsifiers.json": "joint-information",
    "docs/data/linear_resistive_falsifiers.json": "linear-resistive-network",
    "docs/data/lp_duality_falsifiers.json": "lp-duality",
}


def control_rows(prefix):
    return [
        {
            "id": f"{prefix}-N{i}",
            "control_kind": f"control-{i}",
            "expected_classification": "outside_premises",
            "expected_promotion": "refused",
        }
        for i in range(1, 5)
    ]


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


class ScientiaCrossFamilyAuditTests(unittest.TestCase):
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
        self.files = copy.deepcopy(FAMILIES)
        for path, family in self.files.items():
            family["boundary_controls"] = control_rows(family["family_id"].split(".")[1])
        for path, connection_id in PARENTS.items():
            if path == "docs/data/graph_falsifiers.json":
                self.files[path] = graph_parent_fixture()
            else:
                self.files[path] = parent_fixture(connection_id)

    def resolve(self, repository, branch):
        return "a" * 40

    def fetch(self, repository, ref, path):
        return self.files[path]

    def test_complete_cross_family_audit_passes(self):
        errors, result = audit(self.manifest, self.resolve, self.fetch)
        self.assertEqual(errors, [])
        self.assertEqual(result["parent_ledger_count"], 15)
        self.assertTrue(result["unique_family_ids"])
        self.assertTrue(result["unique_source_connections"])
        self.assertTrue(result["unique_control_ids"])
        self.assertTrue(result["replay_digests_stable"])

    def test_duplicate_control_id_fails_closed(self):
        self.files[
            "docs/data/coordinate_hamiltonian_family_r002.json"
        ]["boundary_controls"][0]["id"] = "diffusion-foundation-N1"
        errors, _ = audit(self.manifest, self.resolve, self.fetch)
        self.assertTrue(any("boundary control ID" in error for error in errors))

    def test_parent_source_binding_fails_closed(self):
        self.files["docs/data/coordinate_hamiltonian_falsifiers.json"][
            "connection_id"
        ] = "wrong-source"
        errors, _ = audit(self.manifest, self.resolve, self.fetch)
        self.assertTrue(any("source connection" in error for error in errors))

    def test_replay_drift_fails_closed(self):
        calls = {}
        def drifting_fetch(repository, ref, path):
            calls[path] = calls.get(path, 0) + 1
            value = copy.deepcopy(self.files[path])
            if path.endswith("coordinate_hamiltonian_family_r002.json") and calls[path] == 2:
                value["accepted_family"]["fixture_count"] = 1727
            return value
        errors, _ = audit(self.manifest, self.resolve, drifting_fetch)
        self.assertTrue(any("replay digest changed" in error for error in errors))

    def test_refusal_symmetry_fails_closed(self):
        self.files["docs/data/transport_optimization_certificates_family_r002.json"][
            "boundary_controls"
        ][0]["expected_promotion"] = "accepted"
        errors, _ = audit(self.manifest, self.resolve, self.fetch)
        self.assertTrue(any("was not refused" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
