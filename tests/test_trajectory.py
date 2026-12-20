import unittest
from src.trajectory import trajectory, similarity, score, ranks


class TrajectoryTests(unittest.TestCase):
    def test_missing_and_constant(self):
        self.assertIsNone(trajectory([(1,1),None,(2,2)],3))
        self.assertIsNone(trajectory([(1,1),(1,2),(1,3)],3))
        self.assertEqual(ranks([1,1,2])[0],ranks([1,1,2])[1])

    def test_reverse(self):
        points = [(1,1),(2,2),(3,3)]
        a = trajectory(points,3)
        b = trajectory(points[::-1],3)
        self.assertEqual(similarity(a,b),((1,1,-1),True))
        self.assertEqual(similarity(a,a),((1,1,1),False))

    def test_short(self):
        self.assertEqual(score('ABC',{'abc':(1,2)}),(1,2))
        self.assertIsNone(score('no match',{}))
