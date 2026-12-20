import json
import unittest
from pathlib import Path

from harness.validate_manifest import validate_manifest


EXAMPLE = Path(__file__).parents[1] / "harness" / "examples" / "ollama-nemotron-4b-smoke.json"


class ManifestValidationTests(unittest.TestCase):
    def test_public_example_is_structurally_valid(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(validate_manifest(manifest), [])

    def test_missing_revision_is_rejected(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        del manifest["model"]["revision"]
        self.assertTrue(any("model.revision" in error for error in validate_manifest(manifest)))

    def test_credential_like_field_is_rejected(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        manifest["api_key"] = "sk-public-example-must-not-pass"
        errors = validate_manifest(manifest)
        self.assertTrue(any("secret-like" in error or "credential-like" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
