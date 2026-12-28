import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.hermes_upstream_dogfood import (
    ALLOWED_REPOSITORIES,
    DogfoodError,
    SCHEMA,
    _run,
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

    def test_checked_in_manifest_is_valid_and_revision_pinned(self):
        manifest_path = (
            Path(__file__).resolve().parents[1]
            / "portfolio-ledger"
            / "upstream-dogfood"
            / "hermes-agent-165059.json"
        )
        with manifest_path.open(encoding="utf-8") as stream:
            value = json.load(stream)

        normalized = validate_manifest(value)
        self.assertEqual(normalized["contribution_id"], "hermes-agent-pr-165059")
        self.assertEqual(normalized["upstream_repository"], "NousResearch/hermes-agent")
        self.assertEqual(
            normalized["upstream_revision"],
            "48110599699359f46797ad58011aa6f8a97fcafd",
        )
        self.assertEqual(normalized["upstream_pull_request"], 165059)
        self.assertEqual(normalized["suite"], "local-runtime")
        self.assertEqual(
            normalized["required_checks"],
            ["destination_contract", "source_compile", "source_native_tests"],
        )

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

    def test_run_does_not_inherit_unallowlisted_environment(self):
        previous = os.environ.get("DOGFOOD_SECRET_SHOULD_NOT_LEAK")
        os.environ["DOGFOOD_SECRET_SHOULD_NOT_LEAK"] = "sentinel"
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                log = root / "environment.log"
                result = _run(
                    (
                        "python3",
                        "-c",
                        "import os; print(os.environ.get('DOGFOOD_SECRET_SHOULD_NOT_LEAK', 'absent'))",
                    ),
                    root,
                    log,
                    timeout=30,
                )
                self.assertEqual(result["status"], "success")
                self.assertEqual(log.read_text(encoding="utf-8").strip(), "absent")
        finally:
            if previous is None:
                os.environ.pop("DOGFOOD_SECRET_SHOULD_NOT_LEAK", None)
            else:
                os.environ["DOGFOOD_SECRET_SHOULD_NOT_LEAK"] = previous


if __name__ == "__main__":
    unittest.main()
