from __future__ import annotations

import unittest

from harness.adapter_contract import RunRequest, RunStatus, validate_descriptor
from harness.examples.neutral_extension import NeutralExtensionAdapter
from harness.runner import run


class NeutralExtensionTests(unittest.TestCase):
    def test_unregistered_transport_runs_through_neutral_core(self) -> None:
        adapter = NeutralExtensionAdapter(
            transport_family="transport-never-seen-by-core",
            capability="modality-added-later",
        )
        request = RunRequest(
            run_id="neutral-extension-run",
            manifest={"benchmark_id": "fixture"},
            task={"input": {"value": 7}},
        )

        descriptor = adapter.discover()
        self.assertEqual(validate_descriptor(descriptor), [])
        self.assertEqual(descriptor.transport_family, "transport-never-seen-by-core")
        self.assertEqual(descriptor.capabilities, ("modality-added-later",))

        result = run(adapter, request)

        self.assertEqual(result.status, RunStatus.COMPLETED)
        self.assertEqual(result.observation, {"value": 7})
        self.assertEqual(
            adapter.calls,
            ["discover", "discover", "prepare", "execute", "collect", "close"],
        )

    def test_extension_identity_is_declared_not_inferred(self) -> None:
        adapter = NeutralExtensionAdapter(
            adapter_id="arbitrary-extension-id",
            transport_family="another-unregistered-transport",
        )
        descriptor = adapter.discover()

        self.assertEqual(descriptor.adapter_id, "arbitrary-extension-id")
        self.assertEqual(descriptor.transport_family, "another-unregistered-transport")


if __name__ == "__main__":
    unittest.main()
