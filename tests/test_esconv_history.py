import unittest
from src.esconv_history import history


class HistoryTest(unittest.TestCase):
    def test_window(self):
        u, s = "seeker", "supporter"
        self.assertEqual(history([s,u,s,u]), ("short", 0))
        self.assertEqual(history([s,u,s,u,u]), ("support_only", 0))
        self.assertEqual(history([u,u,s,u,u]), ("older", 0))
        self.assertEqual(history([u,u,s,u,s,u]), ("older", 1))
        self.assertEqual(history([u,s,u,s,u,s,u]), ("older", 2))
