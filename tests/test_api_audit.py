import unittest
from src.api_audit import jobs, score, NAMES
from src.strategy_pilot import prompt, LABELS


class AuditTest(unittest.TestCase):
    def test_scoring(self):
        self.assertEqual(score([(k,k) for k in range(1,9)]),(1,1))
        self.assertEqual(score([(1,None),(2,2)]),(0.5,0.125))
        self.assertEqual(tuple(NAMES),LABELS)

    def test_forecast(self):
        h=[("seeker","A question?")]
        tasks=list(jobs([((),1,h,3),((),2,h,8)]))
        self.assertEqual(len(tasks),20)
        self.assertEqual([t[0] for t in tasks[16:]],list("FPPF"))
        for t in tasks[16:]:
            self.assertEqual(t[-1],prompt(h,[]))

    def test_name_arm(self):
        from src.name_probe import names
        h=[("seeker","Hello!")]
        m=names(prompt(h,[]))
        self.assertEqual(m[1],prompt(h,[])[1])
        self.assertNotIn("digit",m[0]["content"])
        for label in NAMES:
            self.assertIn(label+":",m[0]["content"])
