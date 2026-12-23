from __future__ import annotations

import unittest

from harness.response_contract import (
    ResponseContractOutcome,
    inspect_json_response,
)


class ResponseContractTests(unittest.TestCase):
    def test_missing_response_is_typed_without_digest(self) -> None:
        result = inspect_json_response(None)

        self.assertEqual(result.outcome, ResponseContractOutcome.MISSING)
        self.assertFalse(result.valid)
        self.assertIsNone(result.raw_digest)

    def test_non_text_response_is_rejected(self) -> None:
        result = inspect_json_response({"status": "unique"})

        self.assertEqual(result.outcome, ResponseContractOutcome.NON_TEXT)
        self.assertEqual(result.error, "response content must be text")
        self.assertIsNone(result.value)

    def test_fenced_json_is_not_extracted_or_repaired(self) -> None:
        fenced = "Here is the answer:\n" + (chr(96) * 3) + "json\n{}\n" + (chr(96) * 3)
        result = inspect_json_response(fenced)

        self.assertEqual(result.outcome, ResponseContractOutcome.INVALID_JSON)
        self.assertIsNone(result.value)
        self.assertIsNotNone(result.raw_digest)

    def test_valid_json_object_is_preserved(self) -> None:
        result = inspect_json_response('{"status":"ambiguous","candidate_count":2}')

        self.assertEqual(result.outcome, ResponseContractOutcome.VALID_JSON)
        self.assertTrue(result.valid)
        self.assertEqual(
            result.value,
            {"status": "ambiguous", "candidate_count": 2},
        )
        self.assertTrue(result.raw_digest.startswith("sha256:"))

    def test_json_array_is_malformed_for_object_contract(self) -> None:
        result = inspect_json_response("[]")

        self.assertEqual(result.outcome, ResponseContractOutcome.MALFORMED_OBSERVATION)
        self.assertEqual(result.error, "JSON response must be an object")
        self.assertIsNone(result.value)

    def test_domain_validator_failure_is_preserved(self) -> None:
        def validate(value):
            if value.get("candidate_count") != len(value.get("candidates", [])):
                return "candidate count does not match candidates"
            return None

        result = inspect_json_response(
            '{"status":"unique","candidate_count":1,"candidates":[]}',
            validate=validate,
        )

        self.assertEqual(result.outcome, ResponseContractOutcome.MALFORMED_OBSERVATION)
        self.assertEqual(result.error, "candidate count does not match candidates")
        self.assertIsNotNone(result.raw_digest)

    def test_domain_validator_is_not_called_for_invalid_json(self) -> None:
        called = []

        def validate(value):
            called.append(value)
            return "should not run"

        result = inspect_json_response("not-json", validate=validate)

        self.assertEqual(result.outcome, ResponseContractOutcome.INVALID_JSON)
        self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
