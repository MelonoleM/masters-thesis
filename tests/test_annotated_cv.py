import unittest
from src.annotated_cv import paths, measure, LABELS


class AnnotatedTests(unittest.TestCase):
    def setUp(self):
        self.h = [("supporter","one"),("seeker","two"),("supporter","three"),("supporter","four")]
        self.prefix = [dict(speaker=r, content=s, annotation={"strategy":LABELS[i]})
                       for i,(r,s) in enumerate([("supporter","zero")]+self.h)]
        self.tags = {(9,1):7,(9,3):8,(9,4):1}

    def test_source_switches(self):
        self.assertEqual(paths(9,5,self.h,self.prefix,self.tags),
                         {"P":(7,8,1),"G":(2,4,5),"last":(7,8,5),"earlier":(2,4,1)})

    def test_reject_target_and_misalignment(self):
        with self.assertRaises(ValueError):
            paths(9,5,self.h,self.prefix+[self.prefix[0]],self.tags)
        with self.assertRaises(ValueError):
            paths(9,5,self.h[1:],self.prefix,self.tags)
        with self.assertRaises(ValueError):
            paths(9,5,self.h[::-1],self.prefix,self.tags)

    def test_target_only_affects_ranking_metric(self):
        group = [(self.h,k) for k in [7,3,7,3,8]]
        self.assertEqual(measure(group,3),(3,7,2))
        self.assertEqual(measure(group,2),(3,7,0))
