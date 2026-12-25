import json
import unittest
from src.ranked_probe import decode, parse, structured, LABELS, prompt


class RankedProbeTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(parse(" 518 "), "518")
        for s in ("118", "8", "9,2,3", "018", "5184"):
            self.assertFalse(parse(s))

    def test_structured(self):
        def check(xs):
            return decode(json.dumps(dict(ranked=xs)))
        self.assertEqual(check(LABELS[:3]), ("123", "ok"))
        self.assertEqual(check([LABELS[2]]*3), ("", "duplicate"))
        self.assertEqual(check(LABELS[:2]), ("", "length"))
        self.assertEqual(check([1,2,3]), ("", "unknown"))
        self.assertEqual(decode(""), ("", "schema"))

    def test_observed_labels(self):
        payload = structured(dict(messages=prompt([], [([], 8)])))
        obj = json.loads(payload["messages"][1]["content"])
        self.assertEqual(obj, {"examples":[{"history":[], "observed_strategy":LABELS[7]}],"query":[]})
