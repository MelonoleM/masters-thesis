import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from src import esconv_review as r


class ReviewTest(unittest.TestCase):
    def test_disjoint(self):
        pool = {i:[6, 7] for i in range(30)}
        pools = dict(older=pool, short={i:[2] for i in pool})
        picks = r.draw(pools)
        self.assertEqual(picks, r.draw(pools))
        self.assertEqual(len(dict(picks)), 25)
        self.assertEqual(sum(i == 2 for _, i in picks), 5)

    def test_views(self):
        d = [dict(speaker="seeker", content=str(i)) for i in range(8)]
        self.assertEqual([x[2] for x in r.view(d, 6, True)], list("2345"))
        self.assertEqual([x[2] for x in r.view(d, 6, omit=[1, 2])], list("2345"))
        self.assertEqual(r.view(d, 4, True), r.view(d, 4))

    def test_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lock"
            r.save_once(path, [1])
            r.save_once(path, [1])
            with self.assertRaises(ValueError):
                r.save_once(path, [2])

    def test_phases(self):
        dev = [dict(dialog=[dict(speaker="seeker", content=str(i)) for i in range(8)])]
        with tempfile.TemporaryDirectory() as tmp, patch.object(r, "BASE", Path(tmp)),                 patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True),                 patch("builtins.print") as out, patch("builtins.input", side_effect=list("000000111111")):
            r.review(dev, [(0, 6)], "A")
            self.assertEqual([a.args[0] for a in out.call_args_list if len(a.args)==2],
                             ["short", "full", "omit"])
            self.assertTrue((Path(tmp)/"A"/"omit-01.json").exists())
            self.assertFalse((Path(tmp)/"B").exists())
