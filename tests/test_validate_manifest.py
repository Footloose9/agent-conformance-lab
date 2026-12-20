import json
import unittest
from pathlib import Path

from harness.validate_manifest import validate_manifest


EXAMPLE = Path(__file__).parents[1] / "harness" / "examples" / "ollama-nemotron-4b-smoke.json"


class ManifestValidationTests(unittest.TestCase):
    def test_public_example_is_structurally_valid(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(validate_manifest(manifest), [])

    def test_missing_model_revision_is_rejected(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        del manifest["model"]["revision"]
        self.assertTrue(any("model.revision" in error for error in validate_manifest(manifest)))

    def test_missing_adapter_revision_is_rejected(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        del manifest["interface"]["adapter_revision"]
        self.assertTrue(any("interface.adapter_revision" in error for error in validate_manifest(manifest)))

    def test_credential_like_field_is_rejected(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        manifest["credential"] = "opaque-secret-must-not-pass"
        errors = validate_manifest(manifest)
        self.assertTrue(any("secret-like" in error for error in errors))

    def test_arbitrary_transport_family_is_accepted(self):
        manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        manifest["interface"]["transport_family"] = "future-transport-defined-by-adapter"
        self.assertEqual(validate_manifest(manifest), [])


if __name__ == "__main__":
    unittest.main()
