import json
import unittest
from src.history_tags import inputs, request, history_keys
from src.strategy_suffix import suffix, vote, Pool, trajectory, batches
from src.strategy_pilot import LABELS, Examples, words


class SuffixTests(unittest.TestCase):
    def test_suffix(self):
        self.assertEqual(suffix([2,3,1],[4,3,1]),2)
        self.assertEqual(suffix([2,None,1],[2,None,1]),1)
        self.assertEqual(suffix([2,1],[1,2]),0)
        self.assertEqual(vote([4,4,2,2,1]),2)

    def test_visibility(self):
        row = (0,7,[("supporter","a"),("seeker","b"),("supporter","c")],8)
        self.assertEqual(history_keys(row),[(0,4),(0,6)])
        self.assertEqual(trajectory(row,{(0,4):2,(0,6):3}), (2,3))
        self.assertEqual(inputs([row,row]),[((0,4),"a"),((0,6),"c")])
        self.assertEqual(json.loads(request("abc")["messages"][1]["content"]),{"supporter_message":"abc"})

    def test_same_pool(self):
        train = [{"dialog":[{"speaker":"supporter","content":v,"annotation":{"strategy":LABELS[i]}},
                            {"speaker":"supporter","content":"end","annotation":{"strategy":LABELS[i]}}]}
                 for i,v in enumerate("abcdefg")]
        pool = Pool(train)
        h = [("supporter","a")]
        picks = pool.select(h,(7,))
        self.assertEqual(picks["T"],Examples(pool.docs).groups(h,excluded={0})["E5"])
        self.assertEqual(picks["A"][0][1],7)
        for group in picks.values():
            self.assertEqual(len(group),5)
            self.assertTrue(all(words(x)!=words(h) for x,y in group))
        req = list(batches([(h,picks)],"TA"))
        self.assertEqual(list(req[1]),["S023-A-0000"])
        self.assertEqual(json.loads(req[1]["S023-A-0000"]["messages"][1]["content"])["query"],[["supporter","a"]])
