import unittest
from src.response_positions import profile, english


class PositionTests(unittest.TestCase):
    def test_joint_mode_not_marginal_product(self):
        paths = ["AX", "AY", "BZ", "BZ", "AW", "A"]
        first, second = profile(paths)
        self.assertEqual(first[:4], (1, 6, "A", 4))
        self.assertEqual(second[:4], (2, 5, "Z", 2))
        self.assertEqual(second[5:9], (4, 2, 40.0, "B → Z"))

    def test_fixed_cohort(self):
        result = list(profile(["AB", "A", "ABC"], 2, 2))
        self.assertEqual([r[1] for r in result], [2, 2])

    def test_supporter_blocks(self):
        roles = ["supporter", "seeker", "supporter", "supporter", "seeker", "supporter"]
        row = {"dialog": [dict(speaker=s, content="word", annotation={"strategy": str(i)})
                          for i, s in enumerate(roles)]}
        self.assertEqual(english(row), ("2", "5"))
