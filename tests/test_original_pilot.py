import json
import unittest
from src.original_pilot import exact, verify


class OriginalTest(unittest.TestCase):
    def test_roundtrip(self):
        h = [("seeker","  My name is Alex.\nI’m 29.  ")]
        payload = json.loads(exact(h,[(h,1)])[1]["content"])
        self.assertEqual(payload["query"][0][1], h[0][1])
        self.assertEqual(payload["examples"][0]["history"],payload["query"])
        self.assertNotIn("label",payload)

    def test_mismatch(self):
        with self.assertRaises(ValueError):
            verify({"dialog":[{"speaker":"seeker","content":"original"}]},
                   (0,1,[("seeker","modified")],1))
