import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from portfolio_request import build
from portfolio_enqueue import enqueue

class EnqueueTests(unittest.TestCase):
    def test_repeat_and_reuse(self):
        _, packet = build("footloose9/acpx", 1, "Regression")
        row = {"repository":"footloose9/acpx","issue":1,"packet":packet,"state":"review_proposed"}
        plan = {"schema":"portfolio-dispatch-plan.v1","work":[row]}
        with tempfile.TemporaryDirectory() as tmp:
            q = Path(tmp)
            enqueue(plan,q)
            enqueue(plan,q)
            self.assertEqual(len(list(q.glob("*.json"))),1)
            row["state"]="reuse_advisory"
            enqueue(plan,q)
            self.assertEqual(len(list(q.glob("*.json"))),1)
            row["state"]="review_proposed"
            packet["question"]="unexpected"
            with self.assertRaises(ValueError):
                enqueue(plan,q)

if __name__ == "__main__":
    unittest.main()
