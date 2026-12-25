import unittest
from src.transfer_check import ARMS, batches, consensus


class TransferTest(unittest.TestCase):
    def test_vote(self):
        for labels,vote,accept in [([3,2,1,2,3],3,False),([1,2,2,2,3],2,True),([5]*5,5,True)]:
            self.assertEqual(consensus([([],i) for i in labels]),(vote,accept))

    def test_no_gold_dependency(self):
        h=[("seeker","Could we talk?")]
        g={k:[([("seeker","hello")],5)]*5 for k in "RMN"}
        def jobs(y):
            return {j:v for b in batches([(d,y,h,g) for d in range(13)],ARMS) for j,v in b.items()}
        a=jobs(1)
        self.assertEqual(len(a),65)
        self.assertEqual(a,jobs(7))
        self.assertEqual(a["S020-B-000"],a["S020-Z-000"])

    def test_exact(self):
        from src.transfer_diagnostics import exact
        self.assertEqual(exact(0,0),1)
        self.assertEqual(exact(5,0),0.0625)
        self.assertEqual(exact(4,7),exact(7,4))
