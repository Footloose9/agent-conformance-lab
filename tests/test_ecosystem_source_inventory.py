"""Regression coverage for external source identity and unresolved ancestry."""
import unittest
from unittest.mock import patch
from tools.portfolio_source_inference import external_source

class ExternalSourceTests(unittest.TestCase):
    def test_rejects_non_repository_identity_before_fetch(self):
        with patch("subprocess.check_output") as execute:
            with self.assertRaises(ValueError):
                external_source({"external_repository":"https://example.org/x","source_revision":"a"*40},{"merge_base":"b"*40})
            execute.assert_not_called()

    def test_unresolved_ancestry_does_not_fetch(self):
        with patch("subprocess.check_output") as execute:
            result = external_source({"external_repository":"owner/repo","source_revision":"a"*40},{"merge_base":None})
            self.assertEqual(result["state"],"unresolved_common_ancestor")
            execute.assert_not_called()

if __name__ == "__main__":
    unittest.main()
