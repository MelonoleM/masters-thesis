import unittest
from src.window_pilot import docs, prefix, vote


class WindowPilotTest(unittest.TestCase):
    def test_window(self):
        data = [{"dialog": [dict(speaker="seeker", content=x)
                            for x in "abcdefghijk"]}]
        case = (0, 9, [], 5)
        self.assertEqual(prefix(data, case, 4)[-1][1], "i")
        self.assertEqual(list(docs(data, [case], 8)), ["b c d e f g h i"])
        self.assertEqual(list(docs(data, [case], 8, True)), ["b c d e"])
        self.assertEqual(list(docs(data, [(0, 3, [], 2)], 8, True)), [""])

    def test_vote(self):
        self.assertEqual(vote([5, 1, 1, 5, 3]), 5)
        self.assertEqual(vote([5, 1, 1, 5, 1]), 1)


    def test_shuffle(self):
        from src.window_shuffle import shuffle_plan
        import random
        group = [(i, n, [], 1) for i, n in enumerate([4, 5, 5, 9, 8, 6])]
        p = shuffle_plan(group, [1]*6, random.Random(230))
        self.assertEqual(p, [0, 2, 1, 4, 3, 5])
        same = [(1, 8, [], 1)] * 2
        self.assertEqual(shuffle_plan(same, [1, 1], random.Random(23)), [0, 1])
