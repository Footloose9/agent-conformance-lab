import unittest

from harness.adapter_contract import (
    AdapterDescriptor,
    RunRequest,
    RunStatus,
    validate_descriptor,
    validate_request,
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


if __name__ == "__main__":
    unittest.main()
