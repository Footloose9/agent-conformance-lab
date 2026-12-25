import unittest
from tools.economic_allocator import allocate

class AllocationTests(unittest.TestCase):
    def setUp(self):
        self.task = dict(capability="engineering", paid_eligible=True)
        self.free = dict(id="free", availability="available", qualified_capabilities=["engineering"], estimated_cost="0", free_verified=True, verified_score=1)
        self.paid = dict(id="paid", availability="available", qualified_capabilities=["engineering"], estimated_cost="0.02", authorized_remaining="1", observed_balance=None, verified_score=2)
    def test_high_value(self):
        self.assertEqual(allocate(self.task,[self.free,self.paid])["resource"],"paid")
    def test_exhaustion(self):
        self.assertEqual(allocate(self.task,[self.free,dict(self.paid,observed_balance="0")])["resource"],"free")
    def test_unknown_authority(self):
        self.assertEqual(allocate(self.task,[dict(self.paid,authorized_remaining=None)])["state"],"deferred")
    def test_routine(self):
        self.assertEqual(allocate(dict(self.task,paid_eligible=False),[self.free,self.paid])["resource"],"free")
    def test_unverified_free(self):
        self.assertEqual(allocate(self.task,[dict(self.free,free_verified=False)])["state"],"deferred")
    def test_deterministic(self):
        self.assertEqual(allocate(dict(self.task,deterministic_sufficient=True),[])["resource"],"deterministic")
    def test_unqualified(self):
        self.assertEqual(allocate(self.task,[dict(self.free,qualified_capabilities=[])])["state"],"deferred")
if __name__ == "__main__":
    unittest.main()
