import importlib.util
import json
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S037 scientific stack")
class RobustTransferTests(unittest.TestCase):
    def test_frozen(self):
        from src.robust_freeze import PARAMS
        p = json.loads(PARAMS.read_text())
        self.assertEqual((p["C"]["gap"],p["M"]["gap"],p["beta"]),(.005,.01,.05))

    def test_pair_by_dialogue(self):
        from src.robust_transfer import compare,np
        result = compare(np.array([0,0,1,1]),np.array([1,0,2,5]),
                         np.array([1,0,1,1]),np.array([0,1,1,1]),np.array([[1,1],[1,1]]))
        self.assertEqual(result["delta"],[0,50])
        self.assertEqual(result["ci"],[[0,50],[0,50]])
        self.assertEqual(result["gain_loss"],[1,1])
        self.assertEqual(result["rare_dialogues"],[1,0])

    def test_five_folds_and_no_gain(self):
        from src.robust_cv import np,settings
        p = np.tile([.32,.125,.24,.13,.08,.04,.04,.025],(10,1))
        rules = settings(p,np.full_like(p,.125),np.tile([3,5],5),
                         np.repeat(np.arange(5),2),expected_folds=5)
        self.assertEqual(rules["G"],0)
