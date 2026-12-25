import unittest
from tools.resource_reservations import connect
from tools.reserved_execution import execute

class Execution(unittest.TestCase):
    def setUp(self):
        self.db=connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO budgets VALUES ('shared',100)")
    def test_replay(self):
        calls=[]
        def invoke():
            calls.append(1)
            return {"usage":{"cost":"0.00002"}}
        self.assertEqual(execute(self.db,"a","shared",80,invoke)["actual_microdollars"],20)
        self.assertEqual(execute(self.db,"a","shared",80,invoke)["state"],"existing:settled")
        self.assertEqual(len(calls),1)
    def test_unknown_cost(self):
        self.assertEqual(execute(self.db,"a","shared",80,lambda: {})["state"],"uncertain")
        self.assertEqual(execute(self.db,"b","shared",30,lambda: self.fail("invoked"))["state"],"denied")
    def test_failure(self):
        def invoke(): raise RuntimeError("unknown outcome")
        with self.assertRaises(RuntimeError): execute(self.db,"a","shared",80,invoke)
        self.assertEqual(execute(self.db,"a","shared",80,lambda: self.fail("retried"))["state"],"existing:uncertain")
