import json
import sqlite3
import unittest
from unittest.mock import patch
from datetime import date

from src import deepseek_smoke as smoke
from src.strategy_pilot import cases, parse, metrics, price


class Pilot(unittest.TestCase):
    def test_leakage(self):
        row = {"dialog": [{"speaker": "seeker", "content": "query", "feedback": "hidden"},
                          {"speaker": "supporter", "content": "target",
                           "annotation": {"strategy": "Question"}},
                          {"speaker": "seeker", "content": "future"}]}
        self.assertEqual(list(cases([row])), [(0, 1, [("seeker", "query")], 5)])

    def test_groups(self):
        a, b, c = [json.loads(v[1]["content"]) for v in smoke.fixtures().values()]
        self.assertEqual(a["query"], b["query"])
        self.assertEqual(a["query"], c["query"])
        self.assertEqual([len(t["examples"]) for t in (a, b, c)], [0, 5, 5])
        self.assertNotEqual(b["examples"], c["examples"])
        self.assertEqual(c["examples"][0]["label"], 6)

    def test_parse(self):
        self.assertEqual(parse(" 3\n"), 3)
        for x in ("11", "8.", "", None, "0", "label 1"):
            self.assertIsNone(parse(x))
        result = metrics([(i, i) for i in range(1, 9)]+[(1, None)])
        self.assertEqual(result["accuracy"], 8/9)
        self.assertEqual(result["invalid"], 1/9)
        self.assertAlmostEqual(result["macro_f1"], (7+2/3)/8)

    def test_price(self):
        self.assertEqual(price("deepseek-v4-pro", 4096, 32), 37728)
        with self.assertRaises(ValueError):
            price(smoke.MODEL, -1, 1)

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        dt = patch.object(smoke, "RATE_DATE", date.today())
        dt.start()
        self.addCleanup(dt.stop)

    @patch("src.deepseek_smoke.send")
    def test_timeout_blocks_rerun(self, send):
        send.side_effect = TimeoutError()
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                smoke.run(self.db, "fake")
        self.assertEqual(send.call_count, 1)

    @patch("src.deepseek_smoke.send")
    def test_live_simulation(self, send):
        send.return_value = {"choices": [{"message": {"content": "6"}, "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 200, "completion_tokens": 1,
                                       "total_tokens": 201}}
        self.assertEqual(len(smoke.run(self.db, "fake")), 3)
        self.assertEqual(sum(r[2] for r in smoke.run(self.db, "fake")), 1224)
        self.assertEqual(send.call_count, 3)

    @patch("src.deepseek_smoke.send")
    @patch("src.deepseek_smoke.CAP", 50_000_000)
    def test_cap(self, send):
        smoke.reserve(self.db, "earlier")
        self.db.execute("UPDATE charges SET status='ok',micro=?",
                        (smoke.CAP-smoke.RESERVE+1,))
        self.db.commit()
        with self.assertRaises(RuntimeError):
            smoke.run(self.db, "fake")
        send.assert_not_called()

    @patch("src.deepseek_smoke.send")
    def test_no_usage(self, send):
        send.return_value = {}
        with self.assertRaises(RuntimeError):
            smoke.run(self.db, "fake")
        self.assertEqual(self.db.execute("SELECT micro FROM charges").fetchone()[0],
                         smoke.RESERVE)
