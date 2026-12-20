import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tools" / "run_synthetic_adapter.py"


class SyntheticAdapterTests(unittest.TestCase):
    def test_emits_valid_run_result_trace_and_hashed_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            completed = subprocess.run(
                [sys.executable, str(RUNNER), "--output-dir", str(output)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            run_result = json.loads((output / "run-result.json").read_text())
            trace = json.loads((output / "trace-event.json").read_text())
            artifact = (output / "normalized-result.json").read_bytes()

            self.assertEqual(run_result["run"]["status"], "success")
            self.assertEqual(trace["events"][-1]["kind"], "run-end")
            self.assertTrue(run_result["outcomes"]["artifacts"][0]["digest"].startswith("sha256:"))
            self.assertEqual(
                run_result["outcomes"]["artifacts"][0]["digest"],
                trace["events"][-1]["data"]["artifact_digest"],
            )
            self.assertIn(b"cases_passed", artifact)


if __name__ == "__main__":
    unittest.main()
