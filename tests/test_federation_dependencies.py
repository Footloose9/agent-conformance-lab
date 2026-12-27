import json
import tempfile
import unittest
from pathlib import Path

from tools.validate_federation_dependencies import (
    validate_checkouts,
    validate_manifest,
)


SHA = "a" * 40
REPOSITORIES = {
    "Footloose9/provider",
    "Footloose9/consumer",
}


def surface(kind="stdlib", **extra):
    value = {
        "id": f"{kind}-surface",
        "kind": kind,
        "runtime": "python>=3.10",
        "scope": "tests",
        "network": "disabled",
        "dependencies": "none",
    }
    value.update(extra)
    return value


class FederationDependencyTests(unittest.TestCase):
    def manifest(self):
        return {
            "schema_version": "public-integrity.federation-dependencies.v1",
            "owner": "Footloose9",
            "policy": {
                "network_default": "disabled",
                "package_install_scope": "package-registry-only",
            },
            "repositories": [
                {
                    "repository": "Footloose9/provider",
                    "last_reviewed_head": SHA,
                    "dependency_surfaces": [surface()],
                    "cross_repository_dependencies": [],
                },
                {
                    "repository": "Footloose9/consumer",
                    "last_reviewed_head": SHA,
                    "dependency_surfaces": [surface()],
                    "cross_repository_dependencies": [
                        {
                            "kind": "reusable-workflow",
                            "repository": "Footloose9/provider",
                            "path": ".github/workflows/shared.yml",
                            "consumer_path": ".github/workflows/call.yml",
                            "ref": SHA,
                            "ref_type": "commit",
                            "required": True,
                        }
                    ],
                },
            ],
        }

    def test_manifest_requires_exact_federation_coverage(self):
        rows = validate_manifest(self.manifest(), REPOSITORIES)
        self.assertEqual(len(rows), 2)

    def test_manifest_rejects_unpinned_workflow_dependency(self):
        manifest = self.manifest()
        manifest["repositories"][1]["cross_repository_dependencies"][0]["ref"] = "main"
        with self.assertRaises(ValueError):
            validate_manifest(manifest, REPOSITORIES)

    def test_checkout_validation_proves_provider_and_consumer_pin(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            provider = root / "provider"
            consumer = root / "consumer"
            (provider / ".github/workflows").mkdir(parents=True)
            (consumer / ".github/workflows").mkdir(parents=True)
            (provider / ".github/workflows/shared.yml").write_text("name: shared\n", encoding="utf-8")
            (consumer / ".github/workflows/call.yml").write_text(
                f"uses: Footloose9/provider/.github/workflows/shared.yml@{SHA}\n",
                encoding="utf-8",
            )
            audit = validate_checkouts(
                self.manifest()["repositories"],
                root,
            )
            self.assertEqual(audit[0]["status"], "verified")

    def test_npm_surface_requires_lockfile(self):
        manifest = self.manifest()
        manifest["repositories"][0]["dependency_surfaces"] = [
            surface(
                "npm",
                manifest="package.json",
                lockfile=None,
                package_manager="npm",
                dependencies="manifest-and-lockfile",
                network="package-registry-only",
            )
        ]
        with self.assertRaises(ValueError):
            validate_manifest(manifest, REPOSITORIES)


if __name__ == "__main__":
    unittest.main()
