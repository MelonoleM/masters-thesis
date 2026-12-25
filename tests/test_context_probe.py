import unittest
from src.context_probe import api, messages, frozen, NAMES


class ContextTest(unittest.TestCase):
    def test_history_unchanged(self):
        h=[("seeker"," Original text! ")]
        m=messages(h)
        self.assertEqual(m[1],frozen(h,True)[1])
        for name in NAMES:
            self.assertIn(name+":",m[0]["content"])

    def test_reserve_and_truncation(self):
        db=api.sqlite3.connect(":memory:")
        self.assertTrue(api.reserve(db,"test",limit=2048))
        self.assertEqual(db.execute("select micro from charges").fetchone()[0],api.price(api.MODEL,2**20,2048))
        reply=dict(usage=dict(prompt_tokens=80,completion_tokens=2048,total_tokens=2128),
                   choices=[dict(finish_reason="length",message=dict(content="1"))])
        api.settle(db,"test",reply,100,limit=2048)
        self.assertEqual(db.execute("select status,prediction from charges").fetchone(),("invalid",None))
