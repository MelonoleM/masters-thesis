import importlib.util
import json
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S034 scientific stack")
class TransferChecks(unittest.TestCase):
    def test_partition(self):
        from src.frequency_transfer import partition
        data = [dict(dialog=[dict(speaker="seeker",content=str(i))]) for i in range(1170)]
        partition(data)
        with self.assertRaises(ValueError):
            partition(data+[data[0]])
        data[-1] = data[0]
        with self.assertRaises(ValueError):
            partition(data)

    def test_no_dialogue_overlap(self):
        from src.candidate_cv import fit_split
        with self.assertRaisesRegex(ValueError,"overlap"):
            fit_split([(3,1),(3,2)],[],[0],[1])

    def test_frozen_settings(self):
        from src.frequency_dev import LOCK
        params = json.loads(LOCK.read_text())
        self.assertEqual(params["C"],.15)
        self.assertEqual(params["M"],.15)
        self.assertAlmostEqual(params["seeker"][1],.154932763)
        self.assertAlmostEqual(params["supporter"][1],.128603870)
