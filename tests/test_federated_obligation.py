import unittest
from tools.federated_obligation import obligation, reduce_state

class ObligationTests(unittest.TestCase):
    def setUp(self):
        self.row = obligation("Footloose9/acpx", "native-engineering", {"closure":"abc"}, ["publish", "verify"])
    def event(self, kind, **fields):
        return dict(kind=kind, obligation=self.row["identity"], **fields)
    def test_identity(self):
        self.assertEqual(self.row, obligation("footloose9/acpx", "native-engineering", {"closure":"abc"}, ["verify","publish","verify"]))
        self.assertNotEqual(self.row["identity"], obligation("footloose9/acpx", "native-engineering", {"closure":"def"}, ["publish","verify"])["identity"])
    def test_green_attempt_not_fulfillment(self):
        events = [self.event("admitted"), self.event("attempt-active", attempt="1/1"), self.event("attempt-ended", attempt="1/1")]
        self.assertEqual(reduce_state(self.row, events)["state"], "interrupted")
        events.append(self.event("effect-verified", effect="publish", evidence="receipt"))
        self.assertEqual(reduce_state(self.row, events)["missing"], ["verify"])
        events.append(self.event("effect-verified", effect="verify", evidence="proof"))
        self.assertEqual(reduce_state(self.row, events)["state"], "fulfilled")
        self.assertEqual(reduce_state(self.row, events), reduce_state(self.row, list(reversed(events))+events))
    def test_distinct_attempt(self):
        events = [self.event("admitted"), self.event("attempt-active", attempt="1/1"), self.event("attempt-ended", attempt="1/1"), self.event("attempt-active", attempt="1/2")]
        self.assertEqual(reduce_state(self.row, events)["active"], ["1/2"])
    def test_supersession_requires_reconciliation(self):
        with self.assertRaises(ValueError):
            reduce_state(self.row, [self.event("superseded", successor="new")])
    def test_foreign_observation(self):
        with self.assertRaises(ValueError):
            reduce_state(self.row, [{"kind":"admitted","obligation":"other"}])

if __name__ == "__main__":
    unittest.main()
