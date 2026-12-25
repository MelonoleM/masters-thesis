import unittest
from unittest.mock import patch
from src.dev_census import Examples, batches


class CensusTest(unittest.TestCase):
    def test_exclusion(self):
        train=[([("seeker","hello")],1) for _ in range(2)]+[([("seeker","other")],2)]*5
        bank=Examples(train)
        self.assertEqual(bank.groups(train[0][0])["E5"][0][1],1)
        self.assertEqual([z for _,z in bank.groups(train[0][0],excluded={0,1})["E5"]],[2]*5)

    def test_no_future(self):
        train=[(400,i,[("seeker","other")],2) for i in range(5)]
        with patch("src.dev_census.split",return_value=(train,[],[],set())), patch("src.dev_census.unused",return_value=list(range(352))):
            def jobs(y):
                return list(batches([(0,1,[("seeker","hello")],y)],"BR"))
            self.assertEqual(jobs(3),jobs(7))

    def test_checkpoint(self):
        import sqlite3
        from decimal import Decimal
        from src.expense_summary import CUTOFF, summary
        db=sqlite3.connect(":memory:")
        db.execute("create table charges(status text,micro integer)")
        with self.assertRaises(ValueError):
            summary(db)
        with db:
            db.executemany("insert into charges values('ok',?)",[(0,)]*(CUTOFF-1)+[(6015949,)])
            db.execute("insert into charges values('pending',2000000)")
            db.execute("insert into charges values('invalid',12000)")
        self.assertEqual(summary(db),(1,Decimal('0.012'),1))
        db.close()
