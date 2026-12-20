import unittest

from harness.adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunResult,
    RunStatus,
    validate_descriptor,
    validate_request,
    validate_result,
)


class AdapterContractTests(unittest.TestCase):
    def test_future_transport_is_valid(self):
        descriptor = AdapterDescriptor(
            adapter_id="future.adapter",
            adapter_revision="r001",
            transport_family="future-transport",
            capabilities=("unknown-future-modality",),
        )
        self.assertEqual(validate_descriptor(descriptor), [])

    def test_empty_identity_is_rejected(self):
        descriptor = AdapterDescriptor("", "r001", "transport")
        self.assertTrue(validate_descriptor(descriptor))

    def test_request_timeout_must_be_positive(self):
        request = RunRequest("run-1", {}, {}, timeout_seconds=0)
        self.assertIn("timeout_seconds must be positive or null", validate_request(request))

    def test_status_is_not_a_score(self):
        self.assertEqual(RunStatus.REFUSED.value, "refused")

    def test_subject_identity_is_validated_and_open_ended(self):
        result = RunResult(
            "run-1",
            "adapter",
            "r1",
            RunStatus.COMPLETED,
            subject={"model_id": "m", "model_revision": "r1", "future_field": "x"},
        )
        self.assertEqual(validate_result(result), [])

    def test_credential_like_subject_identity_is_rejected(self):
        result = RunResult(
            "run-1",
            "adapter",
            "r1",
            RunStatus.COMPLETED,
            subject={"apiKey": "not-allowed"},
        )
        self.assertTrue(validate_result(result))


if __name__ == "__main__":
    unittest.main()
