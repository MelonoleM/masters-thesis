import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S036 scientific stack")
class RobustTests(unittest.TestCase):
    def test_worst_rare_and_aggregate(self):
        from src.robust_cv import np,select
        def st(h,r):
            return np.column_stack(([400]*4,[100]*4,h,r))
        table = {0:st([0]*4,[0]*4),1:st([-1]*4,[2]*4),
                 2:st([-2,0,0,0],[1,4,4,4]),
                 3:st([-3,1,1,1],[8]*4),4:st([-2]*4,[9]*4)}
        self.assertEqual(select(table,table),1)
        self.assertEqual(select(table,table,False),2)
        self.assertEqual(select(table,[0,3,4]),0)
        self.assertEqual(select({**table,5:table[1]},[5,1]),1)

    def test_guard_only_swaps_close_common_third(self):
        from src.robust_cv import np,guard
        p = np.array([[.32,.125,.24,.13,.08,.04,.04,.025],
                      [.32,.09,.24,.165,.08,.04,.04,.025],
                      [.32,.13,.24,.125,.08,.04,.04,.025]])
        self.assertEqual(guard(p,.01).tolist(),[[0,2,1],[0,2,3],[0,2,1]])
        self.assertEqual(guard(p,0)[0].tolist(),[0,2,3])

    def test_no_positive_change_falls_back(self):
        from src.robust_cv import np,settings
        p = np.tile([.32,.125,.24,.13,.08,.04,.04,.025],(8,1))
        params = settings(p,np.full_like(p,1/8),np.tile([3,5],4),np.repeat(np.arange(4),2))
        for key in ("L","H","F","G"):
            self.assertEqual(params[key],0)
