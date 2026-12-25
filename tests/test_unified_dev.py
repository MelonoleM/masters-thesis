import unittest
from src.unified_dev import positions, additional, LABELS


class UnifiedTest(unittest.TestCase):
    def test_targets_and_short_history(self):
        def msg(role, i):
            return dict(speaker=role, content=str(i), annotation={"strategy": LABELS[i]})
        dialog = [msg(role,i) for i,role in enumerate(
            ["supporter","supporter","seeker","seeker","supporter","supporter"])]
        rows = list(positions([{"dialog": dialog}]))
        self.assertEqual([r[1] for r in rows], [1,4,5])
        self.assertEqual([r[3] for r in rows], [2,5,6])
        self.assertEqual([r[2][-1][0] for r in rows], ["supporter","seeker","supporter"])
        self.assertEqual([t for _,t in rows[-1][2]], ["1","2","3","4"])
        with self.assertRaises(ValueError):
            next(additional(rows, "BR"))
