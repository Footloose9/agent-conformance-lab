import json
import unittest
from pathlib import Path


class AcpxConformanceMockContractTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.contract = json.loads(
            (root / "registry" / "acpx-conformance-mock-contract-v1.json").read_text(
                encoding="utf-8"
            )
        )
        self.manifest = json.loads(
            (root / "registry" / "federation-manifest-v1.json").read_text(
                encoding="utf-8"
            )
        )

    def test_contract_is_mock_only_and_manual_opt_in(self):
        self.assertEqual(
            self.contract["schema"],
            "public-integrity.acpx-conformance-contract.v1",
        )
        self.assertEqual(self.contract["capability"], "acpx-conformance-run")
        self.assertEqual(self.contract["mode"], "mock-only")
        self.assertEqual(self.contract["qualification"], "contract-only")
        self.assertTrue(self.contract["manual_opt_in_required"])
        self.assertFalse(self.contract["real_adapter_execution"])
        self.assertIsNone(self.contract["agent_command"])
        self.assertEqual(self.contract["network"], "disabled")
        self.assertEqual(self.contract["credentials"], "none")
        self.assertEqual(self.contract["side_effects"], "mock-harness-only")
        self.assertEqual(
            self.contract["filesystem_writes"],
            "temporary-test-fixtures-only",
        )
        self.assertIn("no external process is spawned", self.contract["assertions"])
        self.assertIn("no network is used", self.contract["assertions"])

    def test_real_conformance_is_not_enabled_in_federation(self):
        enabled = {
            (adapter["producer"], adapter["capability"])
            for adapter in self.manifest["execution_adapters"]
        }
        self.assertNotIn(("Footloose9/acpx", "acpx-conformance-run"), enabled)
        self.assertNotIn(
            ("Footloose9/acpx", "acpx-conformance-run"),
            {
                (row["repository"], row["capability"])
                for row in self.manifest["execution_policy"]["orchestrated_capabilities"]
            },
        )


if __name__ == "__main__":
    unittest.main()
