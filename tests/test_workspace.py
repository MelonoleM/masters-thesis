import io
import json
import shutil
import unittest
from contextlib import redirect_stdout
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

import research as r


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "中文 测试"
        r.init(self.root)
        for path, _ in r.pages(self.root):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# 测试\n下一步：检验\n", encoding="utf-8")
        (self.root / "literature/references.bib").touch()
        for path in [*r.ROOT.glob("templates/*.md"), r.ROOT / "tools/home.html"]:
            target = self.root / path.relative_to(r.ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)

    def verify(self, expected):
        out = io.StringIO()
        with redirect_stdout(out):
            code = r.check(self.root)
        self.assertEqual(expected, code, out.getvalue())
        return out.getvalue()

    def test_workflow(self):
        for kind in r.KINDS:
            path = r.new(self.root, kind, "测试问题")
            self.assertIn(path.stem, r.read(path))
        self.assertIn("尚未填写题录键", self.verify(0))
        first = self.root / "topics/T001.md"
        original = first.read_bytes()
        self.assertEqual(r.new(self.root, "topic", "另一个问题").name, "T002.md")
        self.assertEqual(original, first.read_bytes())
        self.assertIn("另一个问题", r.read(r.build(self.root)))

    def test_references(self):
        r.new(self.root, "paper", "临时测试", "Test2026")
        self.assertIn("找不到题录键 Test2026", self.verify(1))
        bib = self.root / "literature/references.bib"
        entry = "@misc{Test2026,\n title={Synthetic test only}}\n"
        bib.write_text(entry, encoding="utf-8")
        self.verify(0)
        bib.write_text(entry * 2, encoding="utf-8")
        self.assertIn("题录键重复 Test2026", self.verify(1))

    def test_bad_links(self):
        chapter = self.root / "writing/test.md"
        chapter.write_text("# 章节\n[断链](missing.md) [@Missing]\n", encoding="utf-8")
        report = self.verify(1)
        self.assertIn("missing.md", report)
        self.assertIn("找不到题录键 Missing", report)

    def test_local_only(self):
        for folder in r.LOCAL:
            (self.root / folder / "secret.md").write_text("PRIVATE-MARKER", encoding="utf-8")
        r.new(self.root, "topic", "</script><script>alert(42)</script>")
        page = r.read(r.build(self.root))
        self.assertNotIn("PRIVATE-MARKER", page)
        self.assertNotIn("<script>alert(42)", page)
        self.assertNotIn("{{docs}}", page)

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            r.new(self.root, "paper", "标题", "../key")
        with self.assertRaises(ValueError):
            r.new(self.root, "log", " \n")

    def test_reproducible_demo(self):
        a, b = r.demo.run(self.root), r.demo.run(self.root)
        self.assertNotEqual(a, b)
        for folder in (a, b):
            report = json.loads(r.read(folder / "run.json"))
            self.assertEqual(report["input_sha256"], r.fingerprint(folder / "synthetic.csv"))
        self.assertEqual((a / "synthetic.csv").read_bytes(), (b / "synthetic.csv").read_bytes())

    @unittest.skipUnless(find_spec("pypdf"), "可选 PDF 依赖未安装")
    def test_pdf(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject as Name
        writer = PdfWriter()
        page = writer.add_blank_page(300, 300)
        font = DictionaryObject({Name("/Type"): Name("/Font"), Name("/Subtype"): Name("/Type1"),
                                 Name("/BaseFont"): Name("/Helvetica")})
        page[Name("/Resources")] = DictionaryObject({
            Name("/Font"): DictionaryObject({Name("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 40 200 Td (Page test) Tj ET")
        page[Name("/Contents")] = stream
        writer.add_blank_page(300, 300)
        path = self.root / "literature/fulltext/test.pdf"
        writer.write(path)
        before = r.fingerprint(path)
        result = r.extract(self.root, path)
        self.assertEqual(before, r.fingerprint(path))
        self.assertIn("Page test", r.read(result))
        self.assertIn("第 2 页", r.read(result))
        self.assertEqual(result, r.extract(self.root, path))
