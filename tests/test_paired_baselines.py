import json
import sqlite3
import unittest
from unittest.mock import patch
from src.paired_baselines import prepare, book, api, ARMS, NAMES, PRO
from src.context_probe import messages


class BaselineTest(unittest.TestCase):
    def test_payloads(self):
        full=[("seeker",str(i)) for i in range(10)]
        h=full[-4:]
        bank={"E4":[(h,1)]*5,"E5":[(h,8)]*5}
        for k in ARMS:
            v=prepare(k,h,full,bank)
            self.assertEqual(v["model"],PRO if k=="P" else api.MODEL)
            self.assertEqual(v["thinking"]["type"]=="enabled",k=="T")
            if k=="B":
                self.assertEqual(v["messages"],messages(h))
            obj=json.loads(v["messages"][1]["content"])
            self.assertEqual(set(obj),{"query","examples"})
            n={"L":1,"H":8}.get(k,4)
            self.assertEqual(obj["query"],[list(x) for x in full[-n:]])
            self.assertEqual([x["label"] for x in obj["examples"]],
                             {"F":[NAMES[0]]*5,"R":[NAMES[7]]*5}.get(k,[]))

    def test_booking(self):
        db=sqlite3.connect(":memory:")
        api.reserve(db,"prior")
        db.execute("update charges set micro=51000000,status='ok'")
        db.commit()
        batch={str(i):dict(model=api.MODEL,max_tokens=8192) for i in range(6)}
        with patch.object(api,"CAP",50000000):
            with self.assertRaises(RuntimeError):
                book(db,batch)
        self.assertEqual(book(db,batch),batch)
        with self.assertRaises(RuntimeError):
            book(db,batch)
        db.execute("update charges set status='ok'")
        db.commit()
        self.assertEqual(book(db,batch),{})
        db.close()

    def test_matched(self):
        import random
        from src.paired_baselines import matched
        h=[("seeker","query")]
        pool={k:[h]+[[("seeker",str((k,i)))] for i in range(5)] for k in (3,5)}
        retrieved=[(h,k) for k in [5,3,3,5,3]]
        m=matched(pool,retrieved,random.Random(1801))
        self.assertEqual([y for x,y in m],[5,3,3,5,3])
        self.assertEqual(len({tuple(x) for x,y in m}),5)
        self.assertTrue(all(x!=h for x,y in m))
        bank={"E5":retrieved,"M":m}
        def labels(k):
            msg=prepare(k,h,h,bank)["messages"][1]["content"]
            return [e["label"] for e in json.loads(msg)["examples"]]
        self.assertEqual(labels("M"),labels("R"))
