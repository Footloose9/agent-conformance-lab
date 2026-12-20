from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.benchmark_source_registry import (
    SOURCE_CATALOG_SCHEMA,
    BenchmarkSource,
    BenchmarkSourceRegistry,
    load_source_catalog,
    validate_benchmark_source,
    validate_source_catalog,
)


CATALOG = Path(__file__).parents[1] / "benchmarks" / "source-registry-v1.json"


def source(**changes: object) -> dict[str, object]:
    value: dict[str, object] = {
        "source_id": "source.example",
        "source_revision": "revision-1",
        "title": "Example benchmark source",
        "source_kind": "unregistered-source-kind",
        "source_refs": ["https://example.invalid/source"],
        "license": "review-required",
        "scope": {"task_family": "declared-by-source"},
        "evidence_status": "UNREVIEWED",
        "limitations": ["not independently reproduced"],
        "extension": {"future_field": "preserved"},
    }
    value.update(changes)
    return value


class BenchmarkSourceRegistryTests(unittest.TestCase):
    def test_committed_catalog_is_valid_and_loadable(self) -> None:
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

        self.assertEqual(catalog["schema_version"], SOURCE_CATALOG_SCHEMA)
        self.assertEqual(validate_source_catalog(catalog), [])

        registry = load_source_catalog(CATALOG)

        self.assertGreaterEqual(len(registry), 1)
        self.assertEqual(
            registry.as_catalog(),
            catalog,
        )

    def test_preserves_declared_catalog_and_source_metadata(self) -> None:
        declared = source(license_status="REVIEW_REQUIRED", qualification_status="DISCOVERY_ONLY")
        declared.pop("extension")
        catalog = {"schema_version": SOURCE_CATALOG_SCHEMA, "sources": [declared], "notes": ["unqualified"]}
        registry = BenchmarkSourceRegistry.from_catalog(catalog)
        self.assertEqual(registry.as_catalog(), catalog)
        exported = registry.as_catalog()
        exported["notes"].append("changed")
        exported["sources"][0]["license_status"] = "CHANGED"
        self.assertEqual(registry.as_catalog(), catalog)
        declared["license_status"] = "CHANGED"
        self.assertEqual(registry.as_mappings()[0]["license_status"], "REVIEW_REQUIRED")

    def test_unknown_credential_like_field_is_rejected_before_normalization(self) -> None:
        with self.assertRaisesRegex(ValueError, "credential-like fields"):
            BenchmarkSourceRegistry([source(access_token="synthetic-invalid")])

    def test_unknown_source_kind_and_status_are_valid(self) -> None:
        declared = BenchmarkSource(**source())
        self.assertEqual(validate_benchmark_source(declared), [])

        registry = BenchmarkSourceRegistry([declared])

        self.assertEqual(len(registry), 1)
        self.assertEqual(
            registry.get("source.example", "revision-1"),
            declared,
        )
        self.assertEqual(registry.as_mappings()[0]["source_kind"], "unregistered-source-kind")

    def test_registry_keys_exact_source_identity(self) -> None:
        registry = BenchmarkSourceRegistry([source()])

        self.assertIsNotNone(registry.get("source.example", "revision-1"))
        self.assertIsNone(registry.get("source.example", "revision-2"))

        with self.assertRaises(ValueError):
            registry.register(source())

    def test_catalog_duplicate_identity_is_rejected(self) -> None:
        catalog = {
            "schema_version": SOURCE_CATALOG_SCHEMA,
            "sources": [source(), source()],
        }

        errors = validate_source_catalog(catalog)

        self.assertTrue(any("duplicates source identity" in error for error in errors))
        with self.assertRaises(ValueError):
            BenchmarkSourceRegistry.from_catalog(catalog)

    def test_missing_identity_and_revision_are_rejected(self) -> None:
        invalid = source(source_id="", source_revision="")
        errors = validate_benchmark_source(invalid)

        self.assertIn("source_id must be a nonempty string", errors)
        self.assertIn("source_revision must be a nonempty string", errors)

    def test_credential_like_fields_are_rejected(self) -> None:
        invalid = source(extension={"access_token": "not-allowed"})

        self.assertTrue(
            any("credential-like fields are not permitted" in error for error in validate_benchmark_source(invalid))
        )
        with self.assertRaises(ValueError):
            BenchmarkSourceRegistry([invalid])

    def test_nonserializable_extensions_are_rejected(self) -> None:
        invalid = source(extension={"object": object()})

        self.assertTrue(
            any("JSON-serializable" in error for error in validate_benchmark_source(invalid))
        )


if __name__ == "__main__":
    unittest.main()
