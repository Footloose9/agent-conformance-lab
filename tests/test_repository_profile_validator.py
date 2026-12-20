import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "tools" / "validate_repository_profile.py"
SPEC = importlib.util.spec_from_file_location("validate_repository_profile", MODULE_PATH)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


def profile(repository="Example/project"):
    return {
        "schema_version": "agent-conformance-lab.repository-conformance-profile.v1",
        "repository": {
            "full_name": repository,
            "default_branch": "main",
            "visibility": "public",
            "role": "test repository",
            "publication_status": "implemented",
            "canonicality": "public-research",
        },
        "lineage": {
            "kind": "original",
            "upstream_refs": [],
            "local_changes_summary": "Synthetic validator fixture.",
            "reviewed_commit": "a" * 40,
        },
        "license": {
            "spdx_expression": None,
            "license_file": None,
            "reuse_status": "unknown",
            "notes": "Not asserted by this fixture.",
        },
        "boundary": {
            "public_artifacts": ["synthetic fixture"],
            "excluded_material": ["credentials"],
            "private_dependency": False,
            "side_effect_policy": "offline",
        },
        "interfaces": [
            {
                "name": "synthetic interface",
                "kind": "other",
                "evidence_status": "reproduced",
                "notes": "Offline fixture.",
            }
        ],
        "evidence": {
            "classes": ["reproduced", "unknown"],
            "test_commands": ["python -m unittest"],
            "last_reviewed_commit": "a" * 40,
            "limitations": ["Synthetic fixture only."],
        },
        "governance": {
            "security_policy": None,
            "contributing": None,
            "citation": None,
            "codeowners": None,
            "integrity_review": "not-reviewed",
        },
    }


class RepositoryProfileValidatorTests(unittest.TestCase):
    def write_fixture(self, data, publication="# Publication Status\n\nStatus: test\n"):
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        schema = ROOT / "schemas" / "conformance-profile-v1.schema.json"
        (root / "schemas").mkdir()
        (root / "schemas" / schema.name).write_text(schema.read_text(), encoding="utf-8")
        (root / "conformance-profile.json").write_text(
            json.dumps(data), encoding="utf-8"
        )
        (root / "PUBLICATION_STATUS.md").write_text(publication, encoding="utf-8")
        self.addCleanup(directory.cleanup)
        return root

    def test_valid_profile_passes(self):
        root = self.write_fixture(profile())
        validator.validate_repository(root, "Example/project")

    def test_repository_mismatch_fails(self):
        root = self.write_fixture(profile())
        with self.assertRaises(validator.ValidationError):
            validator.validate_repository(root, "Other/project")

    def test_unresolved_placeholder_fails(self):
        data = profile()
        data["lineage"]["reviewed_commit"] = "REPLACE_WITH_REVIEWED_COMMIT"
        root = self.write_fixture(data)
        with self.assertRaises(validator.ValidationError):
            validator.validate_repository(root)

    def test_high_confidence_secret_marker_fails(self):
        data = profile()
        data["evidence"]["limitations"] = ["ghp_" + "A" * 40]
        root = self.write_fixture(data)
        with self.assertRaises(validator.ValidationError):
            validator.validate_repository(root)

    def test_missing_publication_status_fails(self):
        root = self.write_fixture(profile())
        (root / "PUBLICATION_STATUS.md").unlink()
        with self.assertRaises(validator.ValidationError):
            validator.validate_repository(root)

    def test_fork_without_upstream_fails(self):
        data = profile()
        data["lineage"]["kind"] = "fork"
        root = self.write_fixture(data)
        with self.assertRaises(validator.ValidationError):
            validator.validate_repository(root)

    def test_non_unknown_empty_interface_set_fails(self):
        data = profile()
        data["interfaces"] = []
        root = self.write_fixture(data)
        with self.assertRaises(validator.ValidationError):
            validator.validate_repository(root)


if __name__ == "__main__":
    unittest.main()
