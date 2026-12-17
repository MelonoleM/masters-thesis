import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import work
from tools import papers


class SyncTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.a = base / "单位"
        self.b = base / "家里"
        work.git(base, "init", "--bare", "-b", "main", "remote.git")
        work.git(base, "clone", "remote.git", self.a.name)
        self.commit(self.a, "before")
        work.git(self.a, "push", "-u", "origin", "main")
        work.git(base, "clone", "remote.git", self.b.name)

    @staticmethod
    def commit(root, text):
        (root / "HANDOFF.md").write_text(text, encoding="utf-8")
        work.git(root, "add", "HANDOFF.md")
        work.git(root, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "-c", "commit.gpgsign=false", "commit", "-m", "handoff")

    def test_fast_forward(self):
        self.commit(self.a, "next")
        work.git(self.a, "push")
        with self.assertRaisesRegex(ValueError, "新提交"):
            work.sync(self.b, False)
        work.sync(self.b, True)
        self.assertEqual((self.b / "HANDOFF.md").read_text(), "next")
        work.sync(self.b, False)

    def test_local_edits(self):
        draft = self.b / "草稿.md"
        draft.write_text("draft")
        with self.assertRaisesRegex(ValueError, "未提交"):
            work.sync(self.b, True)
        self.assertEqual(draft.read_text(), "draft")
        with self.assertRaisesRegex(ValueError, "HANDOFF"):
            work.review(self.b)

    def test_divergence(self):
        self.commit(self.a, "other")
        work.git(self.a, "push")
        self.commit(self.b, "local")
        with self.assertRaisesRegex(ValueError, "分叉"):
            work.sync(self.b, True)
        self.assertEqual((self.b / "HANDOFF.md").read_text(), "local")

    def test_staged_secret(self):
        p = self.b / "HANDOFF.md"
        p.write_text("password" + "=fake-test-value")
        work.git(self.b, "add", "HANDOFF.md")
        p.write_text("clean")
        with self.assertRaisesRegex(ValueError, "暂存区"):
            work.review(self.b)


class LiteratureTests(unittest.TestCase):
    def test_missing_year(self):
        item = {"DOI": "10.1000/abc", "issued": {"date-parts": [[None]]}}
        self.assertEqual(next(papers.rows([item]))[2], "")

    def test_find(self):
        items = [{"DOI": "10.1000/ABC", "title": ["=test"], "issued": {"date-parts": [[2020]]}},
                 {"DOI": "10.1000/abc"}, {"title": ["no DOI"]}]
        response = json.dumps({"message": {"items": items}}).encode()
        with TemporaryDirectory() as tmp, patch.object(papers, "urlopen", return_value=io.BytesIO(response)):
            dest = papers.find(Path(tmp), "test", 3)
            with dest.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1][:3], ["'=test", "", "2020"])
            self.assertEqual(rows[1][5], "https://doi.org/10.1000/abc")
