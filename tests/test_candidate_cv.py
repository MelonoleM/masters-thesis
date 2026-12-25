import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S032 scientific stack")
class CandidateTests(unittest.TestCase):
    def test_neighbor_prior_and_cap(self):
        from src.candidate_cv import neighbors, np
        from scipy.sparse import csr_matrix
        x = csr_matrix(np.ones((31,1)))
        q = csr_matrix([[1.],[0.]])
        y = np.array([0]*30+[1])
        prior = np.full(8,1/8)
        a,b = neighbors(x,q,y,prior)
        np.testing.assert_allclose(b,prior)
        np.testing.assert_allclose(a,(np.eye(8)[0]*30+prior)/31)

    def test_ranking_and_calibration(self):
        from src.candidate_cv import scores, np, calibrate
        p = np.tile(np.array([.5,.2,.1,.05,.05,.04,.04,.02]),(2,1))
        v,e = scores(p,np.array([0,2]))
        np.testing.assert_allclose(v[:,:3],[[100,100,100],[0,0,100]])
        self.assertAlmostEqual(e,0)
        self.assertAlmostEqual(v[0,3],1)
        np.testing.assert_array_equal(p.argsort(),calibrate(p,2).argsort())

    def test_reject_bad_neighbors(self):
        from src.candidate_cv import np, tune
        p = np.full((8,8),1/8)
        k = np.roll(np.eye(8),1,axis=1)*.9+.1*p
        self.assertEqual(tune(p,k,np.arange(8))[1],0)
