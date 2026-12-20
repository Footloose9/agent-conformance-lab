from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

from harness.local_process_adapter import LocalProcessAdapter, LocalProcessConfig
from harness.qualification_manifest import (
    validate_descriptor_match,
    validate_qualification_manifest,
)


MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "adapters"
    / "local-process-v1"
    / "qualification.json"
)


class QualificationManifestTests(unittest.TestCase):
    def load(self) -> dict[str, object]:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_public_manifest_is_valid(self) -> None:
        self.assertEqual(validate_qualification_manifest(self.load()), [])

    def test_manifest_matches_local_process_descriptor_without_execution(self) -> None:
        value = self.load()
        adapter = LocalProcessAdapter(
            LocalProcessConfig(
                command=(sys.executable, "-c", "print('{}')"),
                allow_execution=False,
            )
        )

        self.assertEqual(validate_descriptor_match(value, adapter.discover()), [])

    def test_duplicate_capabilities_are_rejected(self) -> None:
        value = self.load()
        value["adapter"]["capabilities"].append("structured-json-stdin")

        errors = validate_qualification_manifest(value)

        self.assertTrue(any("duplicated" in error for error in errors))

    def test_credential_like_fields_are_rejected(self) -> None:
        value = self.load()
        value["adapter"]["provenance"] = {"apiKey": "not-allowed"}

        errors = validate_qualification_manifest(value)

        self.assertTrue(any("credential-like" in error for error in errors))

    def test_network_access_must_be_explicit_boolean(self) -> None:
        value = self.load()
        value["qualification_suite"]["network_access"] = "false"

        errors = validate_qualification_manifest(value)

        self.assertIn(
            "qualification_suite.network_access must be boolean",
            errors,
        )


if __name__ == "__main__":
    unittest.main()
