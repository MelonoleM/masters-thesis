import unittest
from collections import Counter
from itertools import combinations
from src.cpsdd_near import audit, clean, grams, prefix


def row(greeting, user):
    return {"dialog": [{"speaker": role, "content": text} for role, text in
                       [("系统", greeting), ("用户", user), ("系统", "unused")]]}


class NearTests(unittest.TestCase):
    def test_normalization_and_boundary(self):
        self.assertEqual(clean("Ａ， b！"), "Ab")
        self.assertNotEqual(grams(["ab", "c"]), grams(["a", "bc"]))
        self.assertEqual(grams([""]), {(0, "")})

    def test_bands_and_unpaired(self):
        train = [row("甲", "abcdefghij"), row("乙", "xy")]
        dev = [row("甲", s) for s in ("abcdefghij", "abcdefghij！",
               "abcdefghi", "abcdefgh", "xy")]
        result = audit(dev, train)
        self.assertEqual(result["first"], Counter(range(5)))
        self.assertEqual(result["opening_user_pair"][True, True, False], 1)

    def test_prefix_recall(self):
        sets = [set(x) for n in range(1, 8) for x in combinations(range(7), n)]
        freq = Counter({i: i % 3 for i in range(7)})
        for a, b in combinations(sets, 2):
            if 5 * len(a & b) >= 4 * len(a | b):
                self.assertTrue(set(prefix(a, freq)) & set(prefix(b, freq)))

    def test_against_exhaustive_matching(self):
        import random
        rng = random.Random(42)
        def sample():
            return "".join(rng.sample("abcdefgh", rng.randint(5, 8)))
        train = [sample() for _ in range(120)]
        dev = [s[:-1] for s in train] + [sample() for _ in range(60)] + train[:10]
        def band(s, t):
            if s == t:
                return 4
            a, b = (grams(["固定开场问候", x]) for x in (s, t))
            ratio = len(a & b) / len(a | b)
            return 2 if ratio >= .9 else int(ratio >= .8)
        expected = Counter(max(band(s, t) for t in train) for s in dev)
        observed = audit([row("固定开场问候", s) for s in dev],
                         [row("固定开场问候", s) for s in train])
        self.assertEqual(observed["first"], expected)
