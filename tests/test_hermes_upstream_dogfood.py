import copy
import unittest

from tools.hermes_upstream_dogfood import (
    ALLOWED_REPOSITORIES,
    DogfoodError,
    SCHEMA,
    validate_manifest,
)


def manifest():
    return {
        "schema": SCHEMA,
        "contribution_id": "hermes-agent-pr-165059",
        "upstream_repository": "NousResearch/hermes-agent",
        "upstream_revision": "a" * 40,
        "upstream_pull_request": 165059,
        "suite": "local-runtime",
        "claim": "Validate the exact Hermes local-runtime contribution revision against its focused tests and our contribution contract.",
        "required_checks": ["source_compile", "source_native_tests", "destination_contract"],
    }


class HermesUpstreamDogfoodTests(unittest.TestCase):
    def test_manifest_is_revision_bound_and_allowlisted(self):
        value = validate_manifest(manifest())
        self.assertEqual(value["upstream_revision"], "a" * 40)
        self.assertIn(value["suite"], ALLOWED_REPOSITORIES[value["upstream_repository"]])

    def test_wrong_revision_is_rejected(self):
        value = manifest()
        value["upstream_revision"] = "not-a-revision"
        with self.assertRaisesRegex(DogfoodError, "full lowercase commit SHA"):
            validate_manifest(value)

    def test_unallowlisted_repository_is_rejected(self):
        value = manifest()
        value["upstream_repository"] = "someone-else/hermes-agent"
        with self.assertRaisesRegex(DogfoodError, "not allowlisted"):
            validate_manifest(value)

    def test_unknown_suite_is_rejected(self):
        value = manifest()
        value["suite"] = "arbitrary-shell"
        with self.assertRaisesRegex(DogfoodError, "suite is not allowlisted"):
            validate_manifest(value)

    def test_required_checks_are_canonicalized(self):
        value = manifest()
        value["required_checks"] = ["destination_contract", "source_compile", "source_compile"]
        normalized = validate_manifest(value)
        self.assertEqual(
            normalized["required_checks"],
            ["destination_contract", "source_compile"],
        )

    def test_validation_does_not_mutate_input(self):
        value = manifest()
        original = copy.deepcopy(value)
        validate_manifest(value)
        self.assertEqual(value, original)


if __name__ == "__main__":
    unittest.main()
