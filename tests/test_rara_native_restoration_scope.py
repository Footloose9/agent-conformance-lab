import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rara_native_restoration import execute, REPOS, REVISION


class RestorationScopeTests(unittest.TestCase):
    def test_missing_head_retains_failed_receipt_without_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet = root / "packet.json"
            packet.write_text(json.dumps({"current_heads": {}, "candidates": []}))
            repository = REPOS[0]
            with patch("tools.rara_native_restoration.subprocess.check_output",
                       return_value=REVISION + "\n"), patch(
                           "tools.rara_native_restoration.subprocess.run") as run:
                status = execute(root, packet, root / "ledger",
                                 root / "artifacts", repository)
            run.assert_not_called()
            self.assertEqual(status, 1)
            receipt = json.loads((root / "artifacts" / repository / "receipt.json").read_text())
            self.assertEqual(receipt["status"], "failed")
            self.assertEqual(receipt["error"], "missing_current_head")
            self.assertFalse(receipt["engineering_complete"])
            self.assertEqual(len(list((root / "ledger").glob("*.json"))), 1)


if __name__ == "__main__":
    unittest.main()
