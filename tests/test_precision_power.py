import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S038 scientific stack")
class PrecisionTests(unittest.TestCase):
    def test_ratio_and_tilt(self):
        from src.precision_power import population, TARGETS
        from src.precision_pairs import histogram,np
        hist = histogram(np.array([[10,4,-1,1],[20,5,1,1],[20,5,1,1]]))
        self.assertEqual(len(hist),2)
        self.assertAlmostEqual(population(hist,None)[2],2.)
        for target in TARGETS[1:]:
            _,p,true,sd = population(hist,target)
            self.assertAlmostEqual(true,target)
            self.assertAlmostEqual(p.sum(),1)
            self.assertGreater(sd,0)

    def test_boundary_is_not_a_pass(self):
        from src.precision_power import classify,np
        lo,hi = np.array([-.5,-.4,-.8,-1]),np.array([.1,.1,-.5,-.6])
        self.assertEqual(classify(lo,hi),(.25,.25,.5))

    def test_width_is_not_power(self):
        from src.precision_power import planning
        self.assertEqual(planning(2.5,.5),[197,263])
        self.assertGreater(planning(2.5,.25)[0],3*planning(2.5,.5)[0])
