import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.destination_evidence_projection import project
from tools.reconciliation_store import retain, load_retained

class ProjectionTests(unittest.TestCase):
    def test_scope_closure_and_repeatability(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            dependency = retain(source, {"schema":"patch", "content":"fixture"})
            work = retain(source, {"schema":"portfolio-upstream-review-work.v1",
                "repository":"footloose9/acpx", "patch_digest":dependency})
            failure = retain(source, {"schema":"portfolio-upstream-publication.v1",
                "work":work, "status":"failed"})
            unrelated = retain(source, {"schema":"portfolio-upstream-review-work.v1",
                "repository":"footloose9/scientia-universalis"})
            before = {p.name:p.read_bytes() for p in source.glob("*.json")}
            first = project(source, root/"first", "Footloose9/ACPX")
            second = project(source, root/"second", "footloose9/acpx")
            self.assertEqual(first, second)
            self.assertEqual(set(first["roots"]), {work, failure})
            self.assertEqual(set(first["records"]), {work, failure, dependency})
            self.assertFalse((root/"first"/(unrelated+".json")).exists())
            for key in first["records"]:
                self.assertEqual(load_retained(source,key), load_retained(root/"first",key))
            self.assertEqual(before, {p.name:p.read_bytes() for p in source.glob("*.json")})

    def test_emitted_rara_review_and_patch_schemas_are_projectable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            patch = retain(source, {"schema": "portfolio-rara-patch.v1",
                "repository": "footloose9/acpx", "content": "fixture",
                "encoding": "utf-8", "sha256": "fixture",
                "source_revision": "a" * 40, "target_revision": "b" * 40})
            receipt = retain(source, {"schema": "portfolio-rara-review-receipt.v1",
                "repository": "footloose9/acpx", "status": "observed",
                "result": "fixture"})
            work = retain(source, {"schema": "portfolio-rara-review-work.v1",
                "repository": "footloose9/acpx", "patch_digest": patch,
                "receipt_digest": receipt, "artifact": "fixture",
                "authority": "advisory", "engineering_complete": False,
                "required_checks": []})
            result = project(source, root / "out", "Footloose9/ACPX")
            self.assertEqual(result["schema"], "public-integrity.evidence-projection.v1")
            self.assertEqual(set(result["roots"]), {work, patch, receipt})
            self.assertEqual(set(result["records"]), {work, patch, receipt})

    def test_missing_dependency_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            retain(root/"source", {"schema":"portfolio-upstream-review-work.v1",
                "repository":"footloose9/acpx", "patch_digest":"0"*64})
            with self.assertRaises(FileNotFoundError):
                project(root/"source",root/"out","footloose9/acpx")

    def test_missing_selected_chunk_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            with patch("tools.reconciliation_store.CHUNK_BYTES", 256):
                dependency = retain(source, {"schema": "patch", "content": "x" * 1024})
                retain(source, {"schema": "portfolio-upstream-review-work.v1",
                    "repository": "footloose9/acpx", "patch_digest": dependency})
                manifest = json.loads((source / (dependency + ".json")).read_text())
                (source / "chunks" / manifest["chunks"][0]).unlink()
                with self.assertRaises(FileNotFoundError):
                    project(source, root / "out", "footloose9/acpx")

    def test_unrelated_unreadable_record_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            with patch("tools.reconciliation_store.CHUNK_BYTES", 256):
                unrelated = retain(source, {"schema": "portfolio-upstream-review-work.v1",
                    "repository": "footloose9/scientia-universalis", "content": "x" * 1024})
                selected = retain(source, {"schema": "portfolio-upstream-review-work.v1",
                    "repository": "footloose9/acpx"})
                manifest = json.loads((source / (unrelated + ".json")).read_text())
                (source / "chunks" / manifest["chunks"][0]).unlink()
                result = project(source, root / "out", "footloose9/acpx")
                self.assertEqual(result["records"], [selected])
                self.assertEqual([row["key"] for row in result["quarantined"]], [unrelated])

    def test_corruption_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key = retain(root/"source", {"schema":"portfolio-upstream-review-work.v1",
                "repository":"footloose9/acpx"})
            (root/"source"/(key+".json")).write_text("{}")
            with self.assertRaises(ValueError):
                project(root/"source",root/"out","footloose9/acpx")

    def test_source_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            with self.assertRaises(ValueError):
                project(source,source,"footloose9/acpx")

if __name__ == "__main__":
    unittest.main()
