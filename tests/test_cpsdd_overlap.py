import io
import unittest
from src.cpsdd_overlap import audit, records


def example(first, label):
    roles = ["系统", "用户", "系统", "用户", "系统", "用户", "系统", "系统"]
    dialog = [dict(speaker=r, content=first if i == 0 else str(i),
                   annotation={"strategy": label}) for i, r in enumerate(roles)]
    return dict(id=first, dialog=dialog, group=1, problem_type=2, problem_cause=3,
                problem_focus=4, situation=5, dialog_path=6)


class OverlapTests(unittest.TestCase):
    def test_window_is_not_full_history(self):
        stats = audit([example("a", "A")], [example("b", "B")])
        self.assertEqual(stats["prefix"], (3, 3, 3, 0, 0, 0))
        self.assertEqual(stats["window"], (3, 3, 3, 1, 1, 1))
        self.assertEqual(stats["long_window"], (1, 1, 1, 1, 1, 1))
        self.assertEqual(stats["dialog"][4], 0)
        self.assertEqual(stats["path"][4], 1)

    def test_repeated_keys_and_multiple_labels(self):
        stats = audit([example("a", "A")] * 2,
                      [example("a", "B"), example("a", "A")])
        self.assertEqual(stats["prefix"], (6, 6, 3, 3, 6, 0))

    def test_stream(self):
        obj = '{"a":"' + "x" * (1024 * 1024) + '"}'
        self.assertEqual(len(list(records(io.StringIO("[" + obj + ", {}]")))), 2)
        for value in ("[{}", "[{},]", "[]x", "[{}{}]"):
            with self.assertRaises(ValueError):
                list(records(io.StringIO(value)))
