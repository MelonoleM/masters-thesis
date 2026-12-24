import importlib.util
import unittest
from src.layered_retrieval import bm25, pooled, segments, scale


class LayerTest(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(segments("abcdefgh", "old"), "abcd")
        self.assertEqual(segments("abcdefgh", "near"), "efgh")
        self.assertEqual(segments("abc", "old"), "")
        self.assertEqual(segments("abc", "all"), "abc")

    @unittest.skipUnless(importlib.util.find_spec("sklearn"), "requires S009 environment")
    def test_scores(self):
        import numpy as np
        m = bm25(["x y", "y z", "", "x x", "x", "unseen"], 3)
        np.testing.assert_allclose(m[0], m[1])
        np.testing.assert_array_equal(scale(m)[2], [0, 0, 0])
        self.assertEqual(scale(m)[0, 0], 1)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "requires S009 environment")
    def test_aggregation(self):
        import numpy as np
        lookup = dict(zip("ab", np.eye(2, 384)))
        h = [[("seeker", x) for x in "abbbb"], [("seeker", "b")]]
        a, b = [pooled(h, lookup, k) for k in ["old", "near"]]
        np.testing.assert_allclose(a[0], lookup["a"])
        np.testing.assert_allclose(a[1], 0)
        np.testing.assert_allclose(b[0], b[1])
        np.testing.assert_allclose(pooled(h, lookup, "all")[0, :2],
                                   np.array([1, 4])/np.sqrt(17))

    def test_one_per_dialogue(self):
        from src.layered_retrieval import distinct
        self.assertEqual(distinct([2, 0, 1, 3], [4, 5, 4, 6], 3), [2, 1, 3])
        with self.assertRaises(ValueError):
            distinct([0, 1], [1, 1], 2)
