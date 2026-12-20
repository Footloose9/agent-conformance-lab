from __future__ import annotations

import unittest

from harness.benchmark_source_registry import (
    BenchmarkSource,
    BenchmarkSourceRegistry,
    validate_benchmark_source,
)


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
