import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tools.resource_reservations import connect,reserve,settle,uncertain,claim,release

class Reservations(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"ledger.db"
        self.db=connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO budgets VALUES ('shared',100)")
    def test_contention(self):
        def worker(i):
            db=connect(self.path)
            try: return reserve(db,str(i),"shared",60)
            finally: db.close()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(worker,range(4)))
        self.assertEqual(results.count("reserved"),1)
    def test_uncertain(self):
        reserve(self.db,"a","shared",80)
        uncertain(self.db,"a")
        self.assertEqual(reserve(self.db,"b","shared",30),"denied")
    def test_settle(self):
        reserve(self.db,"a","shared",80)
        settle(self.db,"a",20)
        self.assertEqual(reserve(self.db,"b","shared",80),"reserved")
    def test_overrun(self):
        reserve(self.db,"a","shared",80)
        settle(self.db,"a",110)
        self.assertEqual(reserve(self.db,"b","shared",1),"denied")
    def test_duplicate(self):
        reserve(self.db,"a","shared",80)
        self.assertEqual(reserve(self.db,"a","shared",80),"existing:reserved")
        with self.assertRaises(ValueError): reserve(self.db,"a","shared",81)
    def test_conflicting_settlement(self):
        reserve(self.db,"a","shared",80)
        settle(self.db,"a",20)
        with self.assertRaises(ValueError): settle(self.db,"a",21)

    def test_claim_contention(self):
        reserve(self.db,"a","shared",80)
        def worker(i):
            db=connect(self.path)
            try: return claim(db,"a")
            finally: db.close()
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(worker,range(4))).count(True),1)
        self.assertFalse(release(self.db,"a"))
        uncertain(self.db,"a")
        self.assertFalse(claim(self.db,"a"))
        self.assertEqual(reserve(self.db,"b","shared",30),"denied")
    def test_release_before_claim(self):
        reserve(self.db,"a","shared",80)
        self.assertTrue(release(self.db,"a"))
        self.assertFalse(claim(self.db,"a"))
        self.assertEqual(reserve(self.db,"b","shared",100),"reserved")
