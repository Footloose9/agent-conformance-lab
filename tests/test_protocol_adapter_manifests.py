import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "validate_adapter_manifest", ROOT / "tools" / "validate_adapter_manifest.py"
)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


class ProtocolAdapterManifestTests(unittest.TestCase):
    def test_mcp_manifest_is_valid_and_proposed(self):
        path = ROOT / "adapters" / "protocol-mcp-conformance.v1.json"
        validator.validate_manifest(path)
        self.assertEqual(
            __import__("json").loads(path.read_text())["adapter"]["status"],
            "proposed",
        )

    def test_a2a_manifest_is_valid_and_proposed(self):
        path = ROOT / "adapters" / "protocol-a2a-tck.v1.json"
        validator.validate_manifest(path)
        self.assertEqual(
            __import__("json").loads(path.read_text())["adapter"]["status"],
            "proposed",
        )


if __name__ == "__main__":
    unittest.main()
