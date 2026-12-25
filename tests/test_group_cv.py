import json
import sqlite3
import unittest
from src.group_cv import parts, votes, results, paired_batches, job, inputs


class CrossValidationTests(unittest.TestCase):
    def test_dialogue_isolation(self):
        data = list(range(20))
        rows = [(j,i,[],1) for j in range(19) for i in (4,7)]
        seen = set()
        for fold,train,valid in parts(data,rows):
            ids = {r[0] for r in valid}
            self.assertFalse(ids.intersection(train))
            self.assertFalse(ids & seen)
            self.assertEqual(ids,{i for i in range(19) if i%5==fold})
            seen.update(ids)
        self.assertEqual(seen,set(range(19)))
        with self.assertRaises(ValueError):
            list(parts(data,rows+rows[:1]))

    def test_query_and_tie(self):
        h = [("supporter","prior")]
        bank = {arm:[([("seeker","example")],y) for y in (6,2,2,1,1)] for arm in "TLA"}
        items = [((115,4),h,bank,7,4)]
        pred = votes(items)[115,4]
        self.assertEqual((pred["voteA"],pred["firstA"]),(1,2))
        payloads = list(paired_batches(items,"TA"))
        self.assertEqual(len(payloads),2)
        self.assertEqual(payloads[0][job("T",(115,4))],payloads[1][job("A",(115,4))])
        user = json.loads(next(iter(payloads[0].values()))["messages"][1]["content"])
        self.assertEqual(user["query"],[["supporter","prior"]])
        self.assertEqual(set(user),{"query","examples"})
        self.assertEqual(inputs([(115,4,h,1),(114,4,h,2)]),
                         [((114,3),"prior"),((115,3),"prior")])

    def test_incomplete(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("create table charges(job,status,prediction)")
        db.execute("insert into charges values(?,?,?)",(job("A",(1010,5)),"pending",None))
        with self.assertRaises(ValueError):
            results(db,"A",[(1010,5)])
        db.execute("update charges set status='invalid'")
        self.assertEqual(results(db,"A",[(1010,5)]),{(1010,5):None})
