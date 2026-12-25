import json
import unittest
from src.history_choice import choices, windows


class SelectionTest(unittest.TestCase):
    def test_order_and_bounds(self):
        h=[("seeker",x) for x in "rent car bus train boat bike park sale rent desk loan rent".split()]
        p=choices(7,h)
        self.assertEqual(p["K"],0)
        self.assertEqual(p,choices(7,h))
        for b in windows([(7,(0,1,h[-4:],h))],"KUO"):
            for job,request in b.items():
                i=p[job.split("-")[1]]
                self.assertLessEqual(i+4,len(h)-4)
                q=json.loads(request["messages"][1]["content"])
                self.assertEqual(q["query"],[list(x) for x in h[i:i+4]+h[-4:]])
                self.assertEqual(q["examples"],[])

    def test_short_history(self):
        with self.assertRaises(ValueError):
            choices(0,[("seeker","message")]*8)
