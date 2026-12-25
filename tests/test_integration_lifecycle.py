import unittest
from tools.integration_lifecycle import project, STAGES

A="a"*40
B="b"*40

def records():
    return [{"stage":s,"revision":A if i<2 else B,"status":"pass","reference":"fixture",**({"integrated_revision":B} if s=="integrated" else {})} for i,s in enumerate(STAGES)]

class LifecycleTests(unittest.TestCase):
    def test_complete(self):
        self.assertTrue(project(A,records())["complete"])
    def test_each_missing_stage(self):
        for i,s in enumerate(STAGES):
            self.assertEqual(project(A,records()[:i]+records()[i+1:])["next"],s)
    def test_wrong_revision(self):
        r=records()
        r[2]["revision"]=A
        self.assertEqual(project(A,r)["next"],"activated")
    def test_conflicting_evidence(self):
        r=records()
        r.append(dict(r[0],status="fail"))
        self.assertEqual(project(A,r)["next"],"qualified")
    def test_ambiguous_merge(self):
        r=records()
        r.append(dict(r[1],integrated_revision="c"*40))
        with self.assertRaises(ValueError):
            project(A,r)
