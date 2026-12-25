import unittest

from src.strategy_ambiguity import normalize, repeat_stats, tokens


class TestStrategyAmbiguity(unittest.TestCase):
    def test_only_between_dialogues(self):
        self.assertEqual(repeat_stats([("a", 1, 1), ("a", 1, 2)]), {})
        r = repeat_stats([("a", 1, 1), ("a", 1, 2), ("a", 2, 1),
                          ("b", 3, 1), ("b", 4, 2)])
        self.assertEqual((r["pairs"], r["different"], r["errors"]), (3, 2, 2))
        self.assertEqual(r["macro"], .75)

    def test_visible_features(self):
        h = normalize([("a", "  A   B! "), ("b", "A")])
        self.assertEqual(h, (("a", "a b!"), ("b", "a")))
        self.assertEqual(list(tokens(h)), ["0:b:a", "1:a:a", "1:a:b", "1:a:a b"])
