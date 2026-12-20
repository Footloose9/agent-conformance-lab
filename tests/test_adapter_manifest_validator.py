import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "validate_adapter_manifest", ROOT / "tools" / "validate_adapter_manifest.py"
)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


def manifest(**overrides):
    value = {
        "schema_version": "agent-conformance-lab.adapter-manifest.v1",
        "adapter": {
            "id": "example.synthetic-adapter",
            "version": "0.1.0",
            "kind": "benchmark",
            "status": "qualified",
        },
        "subject": {
            "source_id": "example.source",
            "source_revision": "abc1234",
            "source_refs": ["https://example.com/source"],
            "title": "Example source",
            "subject_kind": "benchmark",
        },
        "interface": {
            "contract_version": "agent-conformance-lab.adapter-manifest.v1",
            "input_modalities": ["structured-task"],
            "output_artifacts": ["normalized-result"],
        },
        "execution": {
            "mode": "offline",
            "network": "disabled",
            "credentials": "none",
            "side_effects": ["isolated temporary output only"],
        },
        "evidence": {
            "status": "reproduced",
            "test_commands": ["python3 -m unittest"],
            "limitations": ["Example evidence is scoped to this fixture."],
        },
        "governance": {
            "license_status": "observed",
            "license_expression": "MIT",
            "public_artifacts": ["manifest"],
            "excluded_material": ["credentials", "private traces"],
        },
    }
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(value.get("__merge__"), dict):
            value = value["__merge__"]
            value = {**manifest_value[key], **value}
        else:
            value = value
    return value


class AdapterManifestValidatorTests(unittest.TestCase):
    def write_manifest(self, value):
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name) / "manifest.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        self.addCleanup(directory.cleanup)
        return path

    def test_valid_qualified_manifest_passes(self):
        validator.validate_manifest(self.write_manifest(manifest()))

    def test_experimental_requires_revision(self):
        value = manifest()
        value["adapter"]["status"] = "experimental"
        value["subject"]["source_revision"] = None
        with self.assertRaises(validator.ManifestError):
            validator.validate_manifest(self.write_manifest(value))

    def test_offline_cannot_use_network_or_credentials(self):
        value = manifest()
        value["execution"]["network"] = "restricted"
        with self.assertRaises(validator.ManifestError):
            validator.validate_manifest(self.write_manifest(value))

    def test_qualified_requires_reproduced_or_observed_evidence(self):
        value = manifest()
        value["evidence"]["status"] = "proposed"
        with self.assertRaises(validator.ManifestError):
            validator.validate_manifest(self.write_manifest(value))

    def test_secret_marker_fails(self):
        value = manifest()
        value["evidence"]["limitations"] = ["ghp_" + "A" * 40]
        with self.assertRaises(validator.ManifestError):
            validator.validate_manifest(self.write_manifest(value))

    def test_proposed_manifest_may_be_unpinned(self):
        value = manifest()
        value["adapter"]["status"] = "proposed"
        value["subject"]["source_revision"] = None
        value["evidence"]["status"] = "proposed"
        validator.validate_manifest(self.write_manifest(value))


if __name__ == "__main__":
    unittest.main()
