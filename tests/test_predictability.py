import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "optional S030 scientific stack")
class ProbeTests(unittest.TestCase):
    def test_features(self):
        from src.predictability import features
        def msg(s,text,t):
            return dict(speaker=s,content=text,annotation={"strategy":t})
        prefix=[msg("supporter","hidden","Question")]+[msg("seeker","ok",None)]*4
        r,l,x,diagnostic=features(prefix)
        self.assertEqual(r,{"roles":"UUUU","stage":"1"})
        self.assertEqual(l,["0s:ok"])
        self.assertEqual(len(x),4)
        self.assertEqual(features(prefix,role_terms=True)[1],["0seeker:ok"])
        self.assertEqual(diagnostic,{"prior":"Question"})
        prefix[0]["annotation"]["strategy"]="Others"
        self.assertEqual(features(prefix)[:3],(r,l,x))

    def test_totals(self):
        from src.predictability import np, totals, metrics
        p=np.array([.5,.25,.125,.05,.03,.02,.015,.01])
        out=[(1,1,0,False,{"X":p}),(1,2,1,False,{"X":p})]
        t=totals(out,"X")
        self.assertEqual(t.shape,(1,27))
        np.testing.assert_allclose(metrics(t.sum(axis=0)),[50,100/12,100,1.5])
