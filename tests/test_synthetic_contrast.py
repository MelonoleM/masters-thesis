import json
import sqlite3
from contextlib import closing
import unittest
from datetime import date
from unittest.mock import patch
from src import synthetic_contrast as sc


class SyntheticTest(unittest.TestCase):
    def test_separation(self):
        jobs = sc.jobs()
        self.assertEqual(len(jobs), 96)
        for i in range(16):
            q = []
            for k in range(3, 9):
                model, msg, _ = jobs[f"S011-E{k}-{i:02}"]
                p = json.loads(msg[1]["content"])
                self.assertEqual(set(p), {"query", "examples"})
                self.assertEqual(len(p["examples"]), 0 if k in (3,6) else 5)
                self.assertNotIn(sc.PAIRS[i//2][1+i%2][2], msg[1]["content"])
                q.append(p["query"])
            self.assertTrue(all(x == q[0] for x in q))

    @patch("src.deepseek_smoke.CAP", 50_000_000)
    def test_pro_cap(self):
        with closing(sqlite3.connect(":memory:")) as db:
            sc.reserve(db, "old")
            db.execute("UPDATE charges SET micro=41000000,status='ok'")
            db.commit()
            with self.assertRaises(RuntimeError):
                sc.reserve(db, "new", sc.PRO)

    @patch.object(sc, "RATE_DATE", date.today())
    @patch.object(sc, "send")
    def test_accounting(self, send):
        send.return_value = {"choices":[{"message":{"content":"5"},"finish_reason":"stop"}],
                             "usage":{"prompt_tokens":100,"completion_tokens":1,"total_tokens":101}}
        with closing(sqlite3.connect(":memory:")) as db:
            sc.run(db, "fake")
            sc.run(db, "fake")
            self.assertEqual(send.call_count, 96)
            self.assertEqual(db.execute("SELECT sum(micro) FROM charges").fetchone()[0],
                             48*208+48*927)
