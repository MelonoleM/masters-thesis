import unittest
from src.cue_pilot import encode


class CueTest(unittest.TestCase):
    def test_closed(self):
        self.assertEqual(encode([("seeker","Hello Xyz987@example.net?")]), [("seeker","brief question greeting")])
        with self.assertRaises(ValueError):
            encode([("unknown","hi")])
