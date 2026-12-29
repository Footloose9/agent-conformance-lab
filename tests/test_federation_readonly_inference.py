import unittest

from tools.run_federation_readonly_inference_r001 import load_snapshot


class FederatedReadonlyInferenceTests(unittest.TestCase):
    def test_snapshot_files_are_present_and_hashed(self):
        import json
        from pathlib import Path

        fixture = json.loads(
            Path("tests/fixtures/federated_readonly_inference_r001.json").read_text()
        )
        rendered, digest = load_snapshot(fixture)
        self.assertTrue(rendered)
        self.assertEqual(len(digest), 64)
        self.assertEqual(len(fixture["cases"]), 2)


if __name__ == "__main__":
    unittest.main()
