import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "validate_source_registry", ROOT / "tools" / "validate_source_registry.py"
)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


def source(**overrides):
    value = {
        "source_id": "upstream.example.project",
        "source_revision": "a" * 40,
        "title": "Example project",
        "source_kind": "evaluation-framework",
        "source_refs": ["https://example.com/project"],
        "license": "MIT",
        "license_status": "OBSERVED_LICENSE_FILE",
        "evidence_status": "CATALOGED_DISCOVERY",
        "qualification_status": "QUALIFIED_FOR_ADAPTER_REVIEW",
        "limitations": ["Adapter and result import require separate review."],
    }
    value.update(overrides)
    return value


class SourceRegistryValidatorTests(unittest.TestCase):
    def write_catalog(self, records):
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name) / "catalog.json"
        path.write_text(
            json.dumps({
                "schema_version": "agent-conformance-lab.benchmark-source-catalog.v1",
                "reviewed_on": "2026-12-20",
                "sources": records,
            }),
            encoding="utf-8",
        )
        self.addCleanup(directory.cleanup)
        return path

    def test_valid_source_passes(self):
        validator.validate_catalog(self.write_catalog([source()]))

    def test_observed_repository_license_passes(self):
        validator.validate_catalog(
            self.write_catalog([source(license_status="OBSERVED_REPOSITORY_LICENSE")])
        )

    def test_duplicate_source_id_fails(self):
        path = self.write_catalog([source(), source()])
        with self.assertRaises(validator.CatalogError):
            validator.validate_catalog(path)

    def test_external_source_requires_revision(self):
        path = self.write_catalog([source(source_revision=None)])
        with self.assertRaises(validator.CatalogError):
            validator.validate_catalog(path)

    def test_observed_license_requires_value(self):
        path = self.write_catalog([source(license=None)])
        with self.assertRaises(validator.CatalogError):
            validator.validate_catalog(path)

    def test_observed_repository_license_requires_value(self):
        path = self.write_catalog([
            source(license=None, license_status="OBSERVED_REPOSITORY_LICENSE")
        ])
        with self.assertRaises(validator.CatalogError):
            validator.validate_catalog(path)

    def test_invalid_reference_fails(self):
        path = self.write_catalog([source(source_refs=["not-a-url"])])
        with self.assertRaises(validator.CatalogError):
            validator.validate_catalog(path)

    def test_synthetic_local_reference_is_allowed(self):
        value = source(
            source_refs=["benchmarks/synthetic-v1/manifest.json"],
            license=None,
            license_status="NOT_APPLICABLE",
            qualification_status="SYNTHETIC_ONLY",
        )
        validator.validate_catalog(self.write_catalog([value]))

    def test_secret_marker_fails(self):
        path = self.write_catalog([source(limitations=["ghp_" + "A" * 40])])
        with self.assertRaises(validator.CatalogError):
            validator.validate_catalog(path)

    def test_synthetic_source_may_have_null_revision(self):
        value = source(
            source_id="agent-conformance-lab.synthetic-v1",
            source_revision=None,
            license=None,
            license_status="NOT_APPLICABLE",
            qualification_status="SYNTHETIC_ONLY",
        )
        validator.validate_catalog(self.write_catalog([value]))

    def test_discovery_only_source_may_have_null_revision(self):
        value = source(
            source_revision=None,
            qualification_status="DISCOVERY_ONLY",
            license=None,
            license_status="REVIEW_REQUIRED",
        )
        validator.validate_catalog(self.write_catalog([value]))


if __name__ == "__main__":
    unittest.main()
