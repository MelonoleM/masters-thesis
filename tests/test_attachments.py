import hashlib
import tempfile
import unittest
from pathlib import Path

from tools import attachments as a


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.drive = base / "私人目录"
        self.home, self.office = base / "home", base / "office"
        self.pdf = b"%PDF-1.7 test"
        self.sha = hashlib.sha256(self.pdf).hexdigest()
        self.item = Path("literature/fulltext/example.pdf")
        for root in (self.home, self.office):
            (root / a.MANIFEST).parent.mkdir(parents=True)
            (root / a.MANIFEST).write_text("filename,sha256\nexample.pdf," + self.sha)
            a.configure(root, str(self.drive))
        (self.home / self.item).parent.mkdir()
        (self.home / self.item).write_bytes(self.pdf)

    def test_round_trip(self):
        (self.home / self.item).with_name("private.pdf").write_bytes(self.pdf)
        a.transfer(self.home, "send")
        self.assertEqual(len(list(self.drive.iterdir())), 1)
        a.transfer(self.office, "receive")
        a.transfer(self.office, "check")
        self.assertEqual((self.office / self.item).read_bytes(), self.pdf)
        (self.office / self.item).write_bytes(b"%PDF-other")
        for mode in ("receive", "send"):
            with self.assertRaisesRegex(ValueError, "冲突"):
                a.transfer(self.office, mode)
        self.assertEqual((self.office / self.item).read_bytes(), b"%PDF-other")
        a.transfer(self.home, "check")

    def test_missing_and_corrupt(self):
        with self.assertRaisesRegex(ValueError, "缺件"):
            a.transfer(self.office, "receive")
        (self.drive / (self.sha + ".pdf")).write_bytes(b"%PDF-bad")
        with self.assertRaisesRegex(ValueError, "冲突"):
            a.transfer(self.office, "receive")
        self.assertFalse((self.office / self.item).exists())

    def test_guard(self):
        with self.assertRaises(ValueError):
            a.configure(self.office, str(self.office / "drive"))
        (self.office / a.MANIFEST).write_text("filename,sha256\n../escape.pdf," + self.sha)
        with self.assertRaises(ValueError):
            a.transfer(self.office, "send")
        a.configure(self.office, "off")
        a.transfer(self.office, "send")
        self.assertFalse(list(self.drive.iterdir()))
