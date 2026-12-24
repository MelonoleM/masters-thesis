import unittest
from src.ea_audit import swapped


class SwapTest(unittest.TestCase):
    def test_candidate_identity(self):
        self.assertEqual(swapped("A>>B", "B>A"), "ref")
        self.assertEqual(swapped("B>A", "A>B"), "other")

    def test_abstention(self):
        self.assertEqual(swapped("A>B", "A>>B"), "first")
        self.assertEqual(swapped("B>>A", "B>A"), "second")
        self.assertEqual(swapped("A=B", "B>A"), "tie")
        with self.assertRaises(KeyError):
            swapped("?", "A>B")
