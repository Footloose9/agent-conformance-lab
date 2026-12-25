import tempfile
import unittest
from pathlib import Path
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

    def test_missing_dependency_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            retain(root/"source", {"schema":"portfolio-upstream-review-work.v1",
                "repository":"footloose9/acpx", "patch_digest":"0"*64})
            with self.assertRaises(FileNotFoundError):
                project(root/"source",root/"out","footloose9/acpx")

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
