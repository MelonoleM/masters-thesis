import json
import unittest

from src.contextual_tags import contexts, payload
from src.contextual_cv import source, batches
from src.history_tags import request
from src.paired_baselines import prepare


class ContextualTests(unittest.TestCase):
    def test_context(self):
        dialog = [{"speaker":role,"content":str(i),"annotation":{"strategy":"secret"}}
                  for i,role in enumerate(["supporter","seeker","supporter","seeker",
                                           "seeker","supporter","supporter","supporter"])]
        def row(i):
            return 0,i,[(m["speaker"],m["content"]) for m in dialog[max(0,i-4):i]],5
        entries = list(contexts([{"dialog":dialog}],[row(1),row(6),row(7)]))
        self.assertEqual([k for k,h,s in entries],[(0,2),(0,5),(0,6)])
        for (_,focus),h,s in entries:
            self.assertEqual([int(v) for r,v in h],list(range(max(0,focus-4),focus)))
            self.assertEqual(int(s),focus)
            req = payload(h,s)
            obj = json.loads(req["messages"][1]["content"])
            self.assertEqual(set(obj),{"preceding_dialogue","supporter_message"})
            self.assertNotIn("secret",str(obj))
            self.assertEqual(obj["supporter_message"],s)
            self.assertEqual(req["messages"][0],request(s)["messages"][0])
        with self.assertRaises(ValueError):
            payload([],"x")

    def test_reuse(self):
        self.assertEqual(source([1,2],[1,2],[1,2]),"P")
        self.assertEqual(source([2,1],[1,2],[1,2]),"T")
        self.assertEqual(source([2,1],[2,1],[1,2]),"new")

    def test_prediction_payload(self):
        h = [("supporter","previous")]
        ex = [([("supporter","prior")],v) for v in range(1,6)]
        batch, = batches([((9,8),h,ex)],"A")
        self.assertEqual(batch["S026-A-0009-008"],prepare("R",h,h,{"E5":ex}))
