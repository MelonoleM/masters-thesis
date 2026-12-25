import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S039 scientific stack")
class AuditTests(unittest.TestCase):
    def test_set_order_ignored(self):
        from src.retrieval_audit import mask,np
        np.testing.assert_array_equal(mask(np.array([[0,1,3]])),mask(np.array([[1,0,3]])))

    def test_steps(self):
        from src.retrieval_audit import steps,np
        a = [[10,2,1,0],[10,2,0,1]]
        b = [[30,12,3,0],[10,2,0,2]]
        np.testing.assert_allclose(steps(a,b),[0,5,12.5,2.5],atol=1e-9)
        with self.assertRaises(ValueError):
            steps([[10,0,0,0],[10,2,0,1]],b)

    def test_prior_control(self):
        from src.retrieval_audit import generate,np
        b = np.full((3,8),1/8)
        x = dict(c=np.tile(np.arange(8)/28,(3,1)),b=b,k=b,a=np.full(3,.15))
        m = generate(x)
        for arm in ("M","MB","F","FB"):
            np.testing.assert_array_equal(m[arm],m["C"])

    def test_replay_partition(self):
        from src.retrieval_replay import replay,np
        from unittest.mock import patch
        from src.retrieval_audit import mask
        before = mask(np.array([[0,4,3],[2,4,3],[0,2,3]]))
        after = mask(np.array([[0,1,3],[2,1,3],[0,2,6]]))
        with patch("src.retrieval_replay.generate",return_value={
                "C":before,"M":before,"CB":after,"MB":after}):
            result,t = replay({"d":np.array([0,1,1]),"y":np.array([4,1,3])})
        self.assertEqual(result["question"]["net"],0)
        self.assertEqual(result["question"]["rare"],1)
        self.assertEqual(result["rest"]["net"],-1)
        np.testing.assert_array_equal(t[:,1],t[:,2]+t[:,3])
