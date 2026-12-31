import json
import tempfile
import unittest
from pathlib import Path

from tools.integration_census import REPOS
from tools.rara_native_aggregate import aggregate


def _write_receipt(root, repository, status, *, nested=False, identity=None):
    output = root / f"rara-native-restoration-{repository}"
    if nested:
        output = output / "native-output"
    path = output / "rara-restoration-artifacts" / repository
    path.mkdir(parents=True, exist_ok=True)
    (path / "receipt.json").write_text(
        json.dumps({"repository": identity or f"footloose9/{repository}", "status": status})
    )


class NativeAggregateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.native = self.root / "native"
        self.summary = self.root / "summary.json"

    def run_aggregate(self):
        code = aggregate(self.root / "base", self.native, self.root / "evidence",
                         self.root / "artifacts", self.summary)
        return code, json.loads(self.summary.read_text())

    def write_all(self, nested=False):
        for repository in REPOS:
            _write_receipt(self.native, repository, "success", nested=nested)

    def test_aggregate_requires_every_repository(self):
        for repository in REPOS[:-1]:
            _write_receipt(self.native, repository, "success")
        code, payload = self.run_aggregate()
        self.assertEqual(code, 1)
        self.assertFalse(payload["complete"])
        self.assertEqual(payload["missing"], [REPOS[-1]])

    def test_aggregate_fails_on_repository_receipt_failure(self):
        self.write_all()
        _write_receipt(self.native, REPOS[0], "failed")
        code, payload = self.run_aggregate()
        self.assertEqual(code, 1)
        self.assertFalse(payload["complete"])
        self.assertEqual(payload["failed"][0]["repository"], REPOS[0])

    def test_aggregate_accepts_downloaded_artifact_root(self):
        self.write_all()
        code, payload = self.run_aggregate()
        self.assertEqual(code, 0)
        self.assertTrue(payload["complete"])
        for repository in REPOS:
            self.assertTrue((self.root / "artifacts" / repository / "receipt.json").is_file())

    def test_aggregate_accepts_legacy_nested_layout(self):
        self.write_all(nested=True)
        code, payload = self.run_aggregate()
        self.assertEqual(code, 0)
        self.assertTrue(payload["complete"])

    def test_aggregate_rejects_ambiguous_layout(self):
        self.write_all()
        _write_receipt(self.native, REPOS[0], "success", nested=True)
        code, payload = self.run_aggregate()
        self.assertEqual(code, 1)
        self.assertEqual(payload["failed"], [
            {"repository": REPOS[0], "error": "ambiguous_receipt_layout"}
        ])

    def test_aggregate_rejects_wrong_repository(self):
        self.write_all()
        _write_receipt(self.native, REPOS[0], "success", identity="footloose9/unrelated")
        code, payload = self.run_aggregate()
        self.assertEqual(code, 1)
        self.assertEqual(payload["failed"], [
            {"repository": REPOS[0], "error": "receipt_repository_mismatch"}
        ])


if __name__ == "__main__":
    unittest.main()
