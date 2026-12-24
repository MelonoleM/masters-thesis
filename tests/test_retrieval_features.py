import unittest
from src.retrieval_features import splits, frequencies


class RetrievalFeaturesTest(unittest.TestCase):
    def test_no_sibling_leakage(self):
        ids = [0, 0, 1, 2, 3, 4, 5, 5, 6, 7, 8, 9]
        folds = list(splits(ids, 3))
        self.assertEqual(len(folds), 6)
        checked = []
        for bank, query in folds[:-1]:
            self.assertFalse({ids[k] for k in bank} & {ids[k] for k in query})
            self.assertEqual(sorted(bank+query), list(range(len(ids))))
            checked.extend(query)
        self.assertEqual(sorted(checked), list(range(len(ids))))
        self.assertEqual(folds[-1], (list(range(12)), [12, 13, 14]))

    def test_votes(self):
        self.assertEqual(frequencies([0, 7, 7, 3, 7]), [.2, 0, 0, .2, 0, 0, 0, .6])
        for invalid in [[1]*4, [8]*5, [-1]*5]:
            with self.assertRaises(ValueError):
                frequencies(invalid)
