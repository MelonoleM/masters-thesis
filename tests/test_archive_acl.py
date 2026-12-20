import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter
from tools import archive_acl


class ArchiveTests(unittest.TestCase):
    def test_offline_verification_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp), patch(
            "sys.argv", ["archive_acl.py", "Q001"]
        ), contextlib.redirect_stdout(io.StringIO()):
            root = Path("literature")
            (root / "searches").mkdir(parents=True)
            (root / "fulltext").mkdir()
            source = root / "searches/Q001.csv"
            source.write_text("ACL Anthology ID\n2026.test.1\n")
            pdf = root / "fulltext/2026.test.1.pdf"
            with self.assertRaises(SystemExit):
                archive_acl.main()
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            writer.write(str(pdf))
            archive_acl.main()
            manifest = root / "searches/Q001-files.csv"
            saved = manifest.read_bytes()
            pdf.write_bytes(pdf.read_bytes() + b"\n")
            with self.assertRaises(SystemExit):
                archive_acl.main()
            self.assertEqual(saved, manifest.read_bytes())
            source.write_text("ACL Anthology ID\n../outside\n")
            with self.assertRaises(ValueError):
                archive_acl.main()
