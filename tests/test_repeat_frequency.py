import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","scipy","sklearn")),
                     "S035 scientific stack")
class RepeatTests(unittest.TestCase):
    def test_folds(self):
        from src.repeat_frequency import assign, np, SEEDS
        self.assertEqual(len({assign(s).tobytes() for s in SEEDS}),len(SEEDS))
        for s in SEEDS:
            np.testing.assert_array_equal(np.bincount(assign(s)),[208]*5)
        np.testing.assert_array_equal(assign(0),np.arange(1040)%5)

    def test_development_totals_and_standardization(self):
        from src.repeat_frequency import DEV, NET, np, decompose, RARE
        self.assertEqual(DEV.sum(),1779)
        self.assertEqual(DEV[RARE].sum(),501)
        for key,total,rare in (("C",-18,19),("M",-8,17)):
            net = np.array(NET[key])
            self.assertEqual(net.sum(),total)
            self.assertEqual(net[RARE].sum(),rare)
            levels = decompose(np.arange(8),net/DEV,net)
            self.assertAlmostEqual(levels[1],levels[2])
            self.assertNotAlmostEqual(levels[0],levels[1])

    def test_no_outer_label_in_selection(self):
        from src.repeat_frequency import prepare,np
        rng = np.random.default_rng(421)
        bank = {}
        for role in range(2):
            for g in range(5):
                for f in (None,0):
                    if f==g:
                        continue
                    bank[f,g,role] = (np.full(40,g),rng.integers(8,size=40),
                        rng.dirichlet(np.ones(8),40),rng.dirichlet(np.ones(8),40),
                        np.tile(np.arange(1,9)/36,(40,1)))
        first = prepare(bank,0)[0]
        for role in range(2):
            bank[None,0,role][1][:] = 0
        self.assertEqual(prepare(bank,0)[0],first)
