import csv
import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from tools import papers as p


class LiteratureWorkflow(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)

    def test_merge_enriches_only_same_doi(self):
        one = p.crossref({"DOI": "10.1111/AbC", "title": ["中文题目"], "type": "journal-article"})
        other = p.openalex({"doi": "https://doi.org/10.1111/abc", "publication_year": 2022,
                            "best_oa_location": {"pdf_url": "https://example.org/manuscript"}})
        missing = p.semantic({"title": "中文题目", "year": 2022, "externalIds": None})
        merged = list(p.unique([one, other, missing]))
        self.assertEqual(len(merged), 2)
        self.assertEqual(one.year, "2022")
        self.assertEqual(one.source, "Crossref + OpenAlex")
        self.assertEqual(one.oa, "https://example.org/manuscript")

    def test_fallback_and_html_escaping(self):
        def mock(name, query, limit):
            if name != "openalex":
                raise HTTPError("", 429, "retry later", {}, None)
            return [p.openalex({"title": "<script>test()", "primary_location": {"landing_page_url": "file:///test"},
                                "best_oa_location": {"pdf_url": "javascript:alert(1)"}})]

        with patch.object(p, "fetch", side_effect=mock):
            csvfile = p.find(self.root, "<img>", 1, "all")
        view = csvfile.with_suffix(".html").read_text(encoding="utf-8")
        self.assertIn("失败 HTTP 429", view)
        self.assertIn("&lt;img&gt;", view)
        self.assertNotIn("<script>test()", view)
        self.assertNotIn("file://", view)
        self.assertNotIn("javascript:", view)

    def test_ris_roundtrip_and_offline_merge(self):
        f = self.root / "中文.ris"
        f.write_text("TY  - JOUR\nTI  - 试验\nAU  - 张三\nAU  - 李四\nPY  - 2020\nDO  - 10.1234/a\nER  - \n",
                     encoding="utf-8-sig")
        with patch.object(p, "urlopen", side_effect=AssertionError("offline only")):
            out = p.combine(self.root, [f, f])
        results = list(p.read_ris(out.with_suffix(".ris")))
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].authors, ["张三", "李四"])
        with out.open(encoding="utf-8-sig", newline="") as handle:
            self.assertEqual(next(csv.DictReader(handle))["题名"], "试验")

    def test_partial_ris_fails(self):
        f = self.root / "a.ris"
        f.write_text("TY  - JOUR\nTI  - Broken", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ER"):
            p.combine(self.root, [f])

    def test_endnote_chinese(self):
        text = "%0 Journal Article\n%A 甲\n%A 乙\n%T 中文文献\n%J 刊物\n%D 2023\n%R 10.1111/TEST\n"
        articles = list(p.read_endnote((text + "\n%0 Thesis\n%T 题目").splitlines(), "example.enw"))
        self.assertEqual([a.kind for a in articles], ["JOUR", "THES"])
        self.assertEqual(articles[0].authors, ["甲", "乙"])
        self.assertEqual(articles[0].doi, "10.1111/test")
        self.assertEqual(articles[1].title, "题目")

    def test_all_fail_no_output(self):
        with patch.object(p, "fetch", side_effect=TimeoutError), self.assertRaises(ValueError):
            p.find(self.root, "test", 1, "all")
        self.assertFalse((self.root / "outputs").exists())

    def test_semantic_prioritizes_title(self):
        raw = {"data": [{"title": "unrelated"}, {"title": "Information Retrieval", "year": 2010}]}
        with patch.object(p, "urlopen", return_value=BytesIO(json.dumps(raw).encode())):
            results = p.fetch("semantic", "information retrieval", 1)
        self.assertEqual([r.year for r in results], ["2010"])

    def test_preprint_keeps_version_separate(self):
        feed = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <id>http://arxiv.org/abs/2612.99999v2</id><title>Example</title>
        <author><name>A</name></author><published>2026-12-10</published>
        <doi>10.1000/example</doi></entry></feed>"""
        paper = next(p.arxiv(feed))
        self.assertEqual(paper.doi, "")
        self.assertEqual(paper.oa, "https://arxiv.org/pdf/2612.99999v2")
        self.assertEqual(paper.authors, ["A"])
