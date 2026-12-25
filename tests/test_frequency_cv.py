import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S033 scientific stack")
class FrequencyTests(unittest.TestCase):
    def test_pin_and_zero(self):
        from src.frequency_cv import rank, np
        p = np.array([[.4,.08,.25,.2,.01,.01,.03,.02]])
        prior = np.array([.3,.01,.2,.2,.1,.05,.09,.05])
        original = p.copy()
        self.assertEqual(rank(p,prior,0).tolist(),[[0,2,3]])
        self.assertEqual(rank(p,prior,1).tolist(),[[0,1,2]])
        self.assertEqual(rank(p,prior,1,False).tolist(),[[1,0,2]])
        np.testing.assert_array_equal(p,original)

    def test_inner_budget_and_tie_break(self):
        from src.frequency_cv import choose, hits, np
        p = np.tile([.4,.08,.25,.2,.01,.01,.03,.02],(3,1))
        prior = np.array([.3,.01,.2,.2,.1,.05,.09,.05])
        y = np.array([1,3,3])
        self.assertEqual(choose(p,prior,y,budget=0),0)
        beta = choose(p,prior,y,budget=.34)
        self.assertAlmostEqual(beta,.35)
        self.assertEqual(hits(p,prior,y,beta)[:,2].tolist(),[1,0,0])
        self.assertEqual(choose(p,prior,np.array([1,1,3]),budget=0),beta)
