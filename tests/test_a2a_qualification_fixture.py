import copy
import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_SPEC = importlib.util.spec_from_file_location(
    "a2a_qualification_fixture",
    ROOT / "harness" / "a2a_qualification_fixture.py",
)
fixture = importlib.util.module_from_spec(MODULE_SPEC)
assert MODULE_SPEC.loader is not None
MODULE_SPEC.loader.exec_module(fixture)


class A2AQualificationFixtureTests(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "benchmarks" / "a2a-qualification-v1" / "fixture.json"
        self.value = json.loads(self.path.read_text(encoding="utf-8"))

    def test_fixture_is_offline_and_preserves_requirement_outcomes(self):
        loaded = fixture.load_fixture(self.path)
        summary = fixture.summarize_fixture(loaded)

        self.assertFalse(summary["network_accessed"])
        self.assertEqual(summary["status"], "offline_fixture_pass")
        self.assertEqual(summary["run_completeness"], "incomplete")
        self.assertEqual(summary["protocol_conformance"], "not_established")
        self.assertFalse(summary["comparable"])
        self.assertEqual(
            summary["counts"]["MUST"]["expected_failure"],
            1,
        )
        self.assertEqual(summary["counts"]["MAY"]["not_run"], 1)

    def test_unexpected_failure_is_preserved_and_requires_review(self):
        altered = copy.deepcopy(self.value)
        altered["scenarios"][0] = {
            "scenario_id": "http-json.must.request-shape",
            "requirement_level": "MUST",
            "outcome": "unexpected_failure",
            "failure_code": "CONTRACT_MISMATCH",
        }

        summary = fixture.summarize_fixture(altered)

        self.assertEqual(summary["status"], "offline_fixture_review_required")
        self.assertEqual(summary["unexpected_failure_count"], 1)
        self.assertEqual(
            summary["counts"]["MUST"]["unexpected_failure"],
            1,
        )

    def test_network_enabled_fixture_is_rejected(self):
        altered = copy.deepcopy(self.value)
        altered["network_accessed"] = True

        with self.assertRaises(ValueError):
            fixture.validate_fixture(altered)

    def test_duplicate_scenario_ids_are_rejected(self):
        altered = copy.deepcopy(self.value)
        altered["scenarios"][1]["scenario_id"] = altered["scenarios"][0][
            "scenario_id"
        ]

        with self.assertRaises(ValueError):
            fixture.validate_fixture(altered)

    def test_failure_without_code_is_rejected(self):
        altered = copy.deepcopy(self.value)
        altered["scenarios"][1].pop("failure_code")

        with self.assertRaises(ValueError):
            fixture.validate_fixture(altered)


if __name__ == "__main__":
    unittest.main()
