import unittest
from src.soft_cv import Calibration, training_keys, scoring, rank, Pool, ARMS
from src.strategy_pilot import LABELS


class SoftTests(unittest.TestCase):
    def test_calibration_uses_other_dialogues(self):
        tags = {(0,2):1,(0,3):2,(1,3):2,(2,4):1}
        keys = training_keys(tags,0)
        self.assertEqual(set(keys),{(1,3),(2,4)})
        train = {(1,3):3,(2,4):5}
        cal = Calibration(keys+keys,tags,tags,train)
        self.assertAlmostEqual(cal.distribution(2,2)[2],(1+16*2/9)/17)
        self.assertAlmostEqual(cal.distribution(1,2)[2],2/9)
        self.assertEqual(cal.distribution(8,8),(.125,)*8)
        self.assertAlmostEqual(sum(cal.distribution(2,2)),1)

    def test_recency_and_confidence(self):
        q1 = (1.,0,0,0,0,0,0,0)
        q2 = (0,1.,0,0,0,0,0,0)
        fn,a = scoring((1,2),(1,2),[q1,q2])
        self.assertAlmostEqual(a,1)
        self.assertEqual(fn((1,2)),(2,2,1.,1.))
        self.assertAlmostEqual(fn((2,))[-1],2/3)
        self.assertAlmostEqual(fn((1,3))[-1],1/3)
        fn,a = scoring((1,),(2,),[(.125,)*8])
        self.assertAlmostEqual(a,0)
        self.assertEqual(fn((8,))[-1],1)

    def test_rank_excludes_matching_history(self):
        train = [{"dialog":[{"speaker":"supporter","content":v,"annotation":{"strategy":LABELS[i]}},
                            {"speaker":"supporter","content":"end","annotation":{"strategy":LABELS[i]}}]}
                 for i,v in enumerate("abcdefg")]
        pool = Pool(train)
        h = [("supporter","a")]
        out,a = rank(pool,h,(7,),(3,),[(.125,)*8])
        self.assertEqual(out["D"],out["T"])
        self.assertEqual(out["H"][0],2)
        self.assertEqual(out["P"][0],6)
        self.assertEqual(set(out),set(ARMS))
        for v in out.values():
            self.assertEqual(len(set(v)),5)
            self.assertNotIn(0,v)
        pool.docs = [(history,8) for history,y in pool.docs]
        self.assertEqual(rank(pool,h,(7,),(3,),[(.125,)*8])[0],out)
