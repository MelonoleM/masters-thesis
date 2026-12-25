import json
import sqlite3
import unittest

from src.soft_flash_cv import assign, read_predictions, batches, original_job, context_job


class FlashCVTests(unittest.TestCase):
    def setUp(self):
        self.key = (17,5)
        self.history = [("supporter","prior")]
        self.bank = [([("seeker","example")],k) for k in range(1,6)]
        self.picks = {k:list(self.bank) for k in "TPHSFD"}

    def test_reuse_and_contrast(self):
        self.picks["P"].reverse()
        self.picks["H"] = list(self.picks["P"])
        self.picks["S"] = list(self.picks["H"])
        self.picks["F"][1] = (self.bank[1][0],7)
        self.picks["D"] = list(self.picks["F"])
        table,tasks = assign(self.key,self.history,self.picks)
        self.assertEqual(table["H"],original_job("A",self.key))
        self.assertEqual(table["S"],table["H"])
        self.assertEqual(table["F"],table["D"])
        self.assertEqual(len(tasks),1)
        self.assertEqual(list(batches(tasks,"X")),[tasks])
        query, = tasks.values()
        obj = json.loads(query["messages"][1]["content"])
        self.assertEqual(set(obj),{"query","examples"})
        self.assertEqual(obj["query"],[["supporter","prior"]])
        self.assertEqual(len(obj["examples"]),5)
        self.assertEqual(query["thinking"]["type"],"disabled")
        self.assertEqual(query["temperature"],0)

    def test_order_and_text(self):
        self.picks["H"].reverse()
        self.picks["D"].reverse()
        self.picks["S"][0] = ([("seeker","changed")],1)
        table,tasks = assign(self.key,self.history,self.picks)
        self.assertEqual(table["D"],context_job("A",self.key))
        self.assertEqual(table["F"],original_job("T",self.key))
        self.assertEqual(len(tasks),1)
        self.assertIn(table["S"],tasks)

    def test_incomplete_rejected(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("create table charges(job,status,prediction)")
        self.picks["S"].reverse()
        mapping,tasks = assign(self.key,self.history,self.picks)
        table = {self.key:mapping}
        for job in set(mapping.values()):
            db.execute("insert into charges values(?,?,?)",(job,"pending" if job in tasks else "ok",3))
        with self.assertRaises(ValueError):
            read_predictions(db,table,tasks,True)
