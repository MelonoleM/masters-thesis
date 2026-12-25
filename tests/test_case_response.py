import unittest
from src.case_response import majority, random_hits, tally


class CaseResponseTests(unittest.TestCase):
    def test_majority(self):
        self.assertIsNone(majority([1,2,3,2,1]))
        self.assertEqual(majority([1,2,2,2,5]),2)

    def test_random(self):
        self.assertAlmostEqual(random_hits(10,1),.5)
        self.assertEqual(random_hits(7,3),1)
        self.assertEqual(random_hits(8,0),0)

    def test_direction(self):
        self.assertEqual(tally([(1,1,1,2),(1,2,2,3),(2,3,1,3),(3,1,3,2)]),
                         (4,1,2,2,1))
