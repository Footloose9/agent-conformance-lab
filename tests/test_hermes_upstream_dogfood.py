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


def manifest(**overrides):
    value = {
        "schema": SCHEMA,
        "contribution_id": "hermes-agent-pr-165059",
        "upstream_repository": "NousResearch/hermes-agent",
        "upstream_revision": "a" * 40,
        "upstream_pull_request": 165059,
        "suite": "local-runtime",
        "claim": "Validate the exact Hermes local-runtime contribution revision against its focused tests and our contribution contract.",
        "required_checks": ["source_compile", "source_native_tests", "destination_contract"],
    }
    value.update(overrides)
    return value


class HermesUpstreamDogfoodTests(unittest.TestCase):
    def test_manifest_is_revision_bound_and_allowlisted(self):
        value = validate_manifest(manifest())
        self.assertEqual(value["upstream_revision"], "a" * 40)
        self.assertIn(value["suite"], ALLOWED_REPOSITORIES[value["upstream_repository"]])

    def test_source_repository_defaults_to_canonical_repository(self):
        value = validate_manifest(manifest())
        self.assertEqual(value["source_repository"], "NousResearch/hermes-agent")

    def test_allowlisted_fork_is_accepted_for_self_evolution(self):
        value = validate_manifest(
            manifest(
                contribution_id="hermes-agent-self-evolution-pr-581",
                upstream_repository="NousResearch/hermes-agent-self-evolution",
                source_repository="Codebank-Pranav-Tej-Ch-Network/hermes-agent-self-evolution",
                upstream_revision="b" * 40,
                upstream_pull_request=581,
                suite="verification-evidence",
            )
        )
        self.assertEqual(
            value["source_repository"],
            "Codebank-Pranav-Tej-Ch-Network/hermes-agent-self-evolution",
        )

    def test_unallowlisted_source_repository_is_rejected(self):
        value = manifest(
            upstream_repository="NousResearch/hermes-agent-self-evolution",
            source_repository="someone-else/hermes-agent-self-evolution",
            suite="verification-evidence",
        )
        with self.assertRaisesRegex(DogfoodError, "source repository is not allowlisted"):
            validate_manifest(value)

    def test_checked_in_manifests_are_valid_and_revision_pinned(self):
        expected = {
            "hermes-agent-165059.json": {
                "contribution_id": "hermes-agent-pr-165059",
                "upstream_repository": "NousResearch/hermes-agent",
                "source_repository": "NousResearch/hermes-agent",
                "upstream_revision": "48110599699359f46797ad58011aa6f8a97fcafd",
                "upstream_pull_request": 165059,
                "suite": "local-runtime",
            },
            "hermes-agent-self-evolution-581.json": {
                "contribution_id": "hermes-agent-self-evolution-pr-581",
                "upstream_repository": "NousResearch/hermes-agent-self-evolution",
                "source_repository": "Codebank-Pranav-Tej-Ch-Network/hermes-agent-self-evolution",
                "upstream_revision": "fa3a1daab4d6441902e185526c55aa2f0d91eb96",
                "upstream_pull_request": 581,
                "suite": "verification-evidence",
                "required_checks": [
                    "destination_contract",
                    "source_compile",
                    "source_dependencies",
                    "source_native_tests",
                ],
            },
            "hermes-agent-self-evolution-590.json": {
                "contribution_id": "hermes-agent-self-evolution-pr-590",
                "upstream_repository": "NousResearch/hermes-agent-self-evolution",
                "source_repository": "Wrestle7/hermes-agent-self-evolution",
                "upstream_revision": "1447f345e4ccf9f4fc5278e94d34451b5f70a4b5",
                "upstream_pull_request": 590,
                "suite": "targets-search",
                "required_checks": [
                    "destination_contract",
                    "source_compile",
                    "source_dependencies",
                    "source_native_tests",
                ],
            },
        }
        manifest_root = Path(__file__).resolve().parents[1] / "portfolio-ledger" / "upstream-dogfood"
        for filename, assertions in expected.items():
            with self.subTest(filename=filename):
                with (manifest_root / filename).open(encoding="utf-8") as stream:
                    normalized = validate_manifest(json.load(stream))
                for key, value in assertions.items():
                    self.assertEqual(normalized[key], value)

    def test_wrong_revision_is_rejected(self):
        value = manifest(upstream_revision="not-a-revision")
        with self.assertRaisesRegex(DogfoodError, "full lowercase commit SHA"):
            validate_manifest(value)

    def test_unallowlisted_repository_is_rejected(self):
        value = manifest(upstream_repository="someone-else/hermes-agent")
        with self.assertRaisesRegex(DogfoodError, "not allowlisted"):
            validate_manifest(value)

    def test_unknown_suite_is_rejected(self):
        value = manifest(suite="arbitrary-shell")
        with self.assertRaisesRegex(DogfoodError, "suite is not allowlisted"):
            validate_manifest(value)

    def test_required_checks_are_canonicalized(self):
        value = manifest(required_checks=["destination_contract", "source_compile", "source_compile"])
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
