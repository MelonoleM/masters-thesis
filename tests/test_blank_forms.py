import hashlib
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import research


class BlankFormsTest(unittest.TestCase):
    def test_only_reviewed_staged_bytes_at_exact_path(self):
        name = "writing/templates/开题报告模板.docx"
        with patch.dict(research.BLANK_FORMS, {name: hashlib.sha256(b"blank").hexdigest()}):
            for filename, content, allowed in [(name, b"blank", True), (name, b"filled", False),
                                                ("other.docx", b"blank", False)]:
                with self.subTest(filename=filename, content=content), patch("research.subprocess.run") as run:
                    run.side_effect = [CompletedProcess([], 0, filename.encode() + b"\0"),
                                       CompletedProcess([], 0, content)]
                    with patch.object(Path, "exists", return_value=True):
                        self.assertEqual(not research.check_index(Path(".")), allowed)
