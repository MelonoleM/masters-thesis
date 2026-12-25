import json
import unittest
from unittest.mock import patch
from src.frozen_format import frozen, fresh, interval


class FrozenTest(unittest.TestCase):
    def test_same_input(self):
        h=[("seeker","  Original words!?  ")]
        a,b=[frozen(h,n) for n in (True,False)]
        self.assertEqual(a[1],b[1])
        self.assertEqual(json.loads(a[1]["content"]),dict(query=[list(h[0])],examples=[]))
        self.assertNotEqual(a[0],b[0])

    def test_disjoint(self):
        pool=[(i%61,i,[],1) for i in range(650)]+[(62,0,[],2)]
        with patch("src.frozen_format.data",return_value=([],pool,[])):
            result=fresh([(0,62,[],2)])
            self.assertEqual(result,fresh([(0,62,[],2)]))
            self.assertEqual({v[1] for v in result},set(range(61)))

    def test_sign(self):
        self.assertEqual(interval([(0,1,1,2),(1,2,2,1)]),(1,1))
