import unittest
from src.cpsdd_stages import summarize, targets
from src.esconv_stages import tagged


def make(roles):
    return {"dialog": [{"speaker": r, "content": "message",
                        "annotation": {"strategy": "安慰鼓励"}} for r in roles]}


class StageTests(unittest.TestCase):
    def test_first_overrides_history(self):
        row = make(["系统"] * 4 + ["用户", "系统", "系统"])
        self.assertEqual(list(targets(row)), [(True, False, "安慰鼓励")])

    def test_dialog_count_and_thresholds(self):
        row = make(["系统", "用户"] * 4 + ["系统"])
        rows = summarize([row], [(True, True, 4), (False, True, 1),
                                 (False, False, 2), (False, False, 0)])
        counts = {(stage, band): (n, m) for stage, band, n, m, *_ in rows}
        self.assertEqual(counts["首次", "80同文"], (1, 1))
        self.assertEqual(counts["其余早期", "80近似"], (1, 1))
        self.assertEqual(counts["其余早期", "90其余"], (1, 1))
        self.assertEqual(counts["后续", "全部"], (1, 2))
        self.assertEqual(sum(m for (s, b), (n, m) in counts.items() if b=="全部"), 4)

    def test_english_boundaries(self):
        row = make(["seeker", "supporter", "supporter", "seeker", "supporter",
                    "seeker", "supporter"])
        self.assertEqual([s for s, _, _ in tagged([row])], ["首次", "其余早期", "后续"])
