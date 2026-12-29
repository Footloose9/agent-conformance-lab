import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.reconcile_federated_structural_evidence import reconcile


ROOT = Path(__file__).resolve().parents[1]
REVISION = "a" * 40


def corpus_fixture():
    required_sets = [
        ([[0, 1], [0, 2], [0, 3], [1, 2], [1, 3]], 2),
        ([[0, 1], [0, 2], [0, 3], [1, 2]], 4),
        ([[0, 1], [0, 2], [0, 3]], 8),
    ]
    cases = []
    for index, (required, count) in enumerate(required_sets, start=1):
        cases.append(
            {
                "case_id": f"case-{index}",
                "challenge_revision": f"r3-corpus-0{index}",
                "semantics": {
                    "node_count": 4,
                    "required_edges": required,
                    "forbidden_edges": [],
                    "expected_status": "ambiguous",
                    "expected_candidate_count": count,
                },
                "limits": {"max_nodes": 6, "max_candidates": 1024},
            }
        )
    return {
        "schema_version": "scientia-universalis.structural-challenge-corpus.v1",
        "corpus_id": "synthetic.r003-artifact-reconciliation",
        "corpus_revision": "r1",
        "title": "Synthetic R003 artifact reconciliation",
        "cases": cases,
    }


def zip_tree(source, archive):
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as handle:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                handle.write(path, path.relative_to(source).as_posix())


class FederatedStructuralArtifactReconciliationTests(unittest.TestCase):
    def build_fixture(self, root):
        corpus_path = root / "corpus.json"
        corpus_path.write_text(json.dumps(corpus_fixture()), encoding="utf-8")
        corpus_output = root / "corpus-output"
        matrix_output = root / "matrix-output"
        subprocess.run(
            [
                sys.executable,
                "tools/run_federated_structural_r003_corpus.py",
                "--corpus",
                str(corpus_path),
                "--scientia-revision",
                REVISION,
                "--output",
                str(corpus_output),
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [
                sys.executable,
                "tools/run_federated_structural_r003_negative_matrix.py",
                "--corpus",
                str(corpus_path),
                "--scientia-revision",
                REVISION,
                "--output",
                str(matrix_output),
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        archives = {}
        for key, source in (("corpus", corpus_output), ("matrix", matrix_output)):
            archive = root / f"{key}.zip"
            zip_tree(source, archive)
            archives[key] = archive

        corpus_digest = "sha256:" + hashlib.sha256(corpus_path.read_bytes()).hexdigest()
        index = {
            "schema_version": "public-integrity.federated-structural-evidence-index.v1",
            "index_id": "synthetic-r003-artifact-index",
            "source": {
                "revision": REVISION,
                "corpus_digest": corpus_digest,
            },
            "destination": {"integrated_revision": "b" * 40},
            "entries": [
                {
                    "entry_id": "scientia.graph-completion.federated-r003-corpus",
                    "workflow": {"run_id": 1},
                    "metrics": {
                        "corpus_cases": 3,
                        "accepted_cases": 6,
                        "adversarial_rejections": 3,
                        "minimum_completion_count": 2,
                        "maximum_completion_count": 8,
                    },
                    "artifact": {
                        "artifact_id": 11,
                        "artifact_name": "corpus",
                        "artifact_run_id": 1,
                        "archive_digest": "sha256:"
                        + hashlib.sha256(archives["corpus"].read_bytes()).hexdigest(),
                    },
                },
                {
                    "entry_id": "scientia.graph-completion.federated-r003-negative-matrix",
                    "workflow": {"run_id": 2},
                    "metrics": {
                        "corpus_cases": 3,
                        "independent_fault_classes": 6,
                        "baseline_acceptances": 3,
                        "fault_variants": 18,
                        "fault_rejections": 18,
                    },
                    "artifact": {
                        "artifact_id": 22,
                        "artifact_name": "matrix",
                        "artifact_run_id": 2,
                        "archive_digest": "sha256:"
                        + hashlib.sha256(archives["matrix"].read_bytes()).hexdigest(),
                    },
                },
            ],
        }
        index_path = root / "index.json"
        index_path.write_text(json.dumps(index), encoding="utf-8")
        return index_path, archives

    def test_reconciles_exact_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            index, archives = self.build_fixture(Path(directory))
            report = reconcile(
                index,
                [
                    f"scientia.graph-completion.federated-r003-corpus={archives['corpus']}",
                    f"scientia.graph-completion.federated-r003-negative-matrix={archives['matrix']}",
                ],
                Path(directory) / "report.json",
            )
            self.assertEqual(report["status"], "reconciled")
            self.assertEqual(report["summary"]["reconciled_count"], 2)
            self.assertTrue(all(row["run_result_digest"].startswith("sha256:") for row in report["entries"]))

    def test_archive_digest_mutation_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            index, archives = self.build_fixture(Path(directory))
            mutated = Path(directory) / "mutated.zip"
            mutated.write_bytes(archives["corpus"].read_bytes() + b"tamper")
            with self.assertRaisesRegex(ValueError, "archive digest"):
                reconcile(
                    index,
                    [f"scientia.graph-completion.federated-r003-corpus={mutated}",
                     f"scientia.graph-completion.federated-r003-negative-matrix={archives['matrix']}"],
                    Path(directory) / "report.json",
                )

    def test_metric_mutation_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            index, archives = self.build_fixture(Path(directory))
            mutated = json.loads(index.read_text())
            mutated["entries"][1]["metrics"]["fault_rejections"] = 17
            mutated_path = Path(directory) / "mutated-index.json"
            mutated_path.write_text(json.dumps(mutated))
            with self.assertRaisesRegex(ValueError, "metrics"):
                reconcile(
                    mutated_path,
                    [f"scientia.graph-completion.federated-r003-corpus={archives['corpus']}",
                     f"scientia.graph-completion.federated-r003-negative-matrix={archives['matrix']}"],
                    Path(directory) / "report.json",
                )


if __name__ == "__main__":
    unittest.main()
