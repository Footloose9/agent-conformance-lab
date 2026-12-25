import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from protocol_regression_matrix import qualify

class MatrixTests(unittest.TestCase):
    def test_outcomes(self):
        row = dict(baseline_revision="a"*40, candidate_revision="b"*40, tck_revision="c"*40,
                   transport="fixture", version="fixture", behavior="fixture",
                   baseline_requirement="ref1", candidate_requirement="ref2", tck_assertion="ref3",
                   baseline_execution_evidence="run1", candidate_execution_evidence="run2")
        for a,b,expected in [("pass","pass","PASS"),("pass","fail","REGRESSION"),("fail","pass","IMPROVEMENT"),("fail","fail","FAIL"),("pass",None,"UNKNOWN")]:
            self.assertEqual(qualify(dict(row,baseline_outcome=a,candidate_outcome=b)),expected)
        self.assertEqual(qualify(dict(row,baseline_outcome="pass",candidate_outcome="pass",tck_assertion=None)),"UNKNOWN")
        with self.assertRaises(ValueError):
            qualify(dict(row,tck_revision="main"))

if __name__ == "__main__":
    unittest.main()
