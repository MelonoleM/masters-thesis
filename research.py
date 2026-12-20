"""Local research workspace. Run python research.py --help."""
import argparse
import hashlib
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import unquote

from tools import demo, home, papers

ROOT = Path(__file__).resolve().parent
KINDS = {
    "topic": ("topics", "T", "候选题"),
    "search": ("literature/searches", "Q", "检索记录"),
    "paper": ("literature/notes", "P", "阅读卡"),
    "study": ("studies", "S", "研究方案"),
    "meeting": ("journal", "M", "组会"),
    "log": ("journal", "L", "研究日志"),
}
LOCAL = ("data/raw", "data/interim", "data/processed", "private",
         "literature/fulltext", "literature/extracted", "outputs")
KEY = r"[A-Za-z][A-Za-z0-9_.:-]*"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def init(root):
    for folder in (*LOCAL, *(spec[0] for spec in KINDS.values())):
        (root / folder).mkdir(exist_ok=True, parents=True)


def records(root, kind):
    folder, prefix, _ = KINDS[kind]
    return sorted(p for p in (root / folder).glob(f"{prefix}*.md")
                  if re.fullmatch(prefix + r"\d{3,}", p.stem))


def new(root, kind, title, key=None):
    title = title.strip()
    if not title or not title.isprintable():
        raise ValueError("标题必须是单行可打印文字")
    if key is not None and (kind != "paper" or not re.fullmatch(KEY, key)):
        raise ValueError("--key 仅用于阅读卡，格式见 literature/README.md")
    folder, prefix, _ = KINDS[kind]
    number = max((int(p.stem[1:]) for p in records(root, kind)), default=0) + 1
    target = root / folder / f"{prefix}{number:03}.md"
    template = read(root / "templates" / f"{kind}.md")
    fields = dict(title=title, id=target.stem, date=date.today().isoformat(), key=key or "")
    body = re.sub(r"\{\{(\w+)\}\}", lambda m: fields[m[1]], template)
    with target.open("x", encoding="utf-8", newline="\n") as out:
        out.write(body)
    return target


def pages(root):
    docs = ["STATUS.md", "HANDOFF.md", "DECISIONS.md", "ROADMAP.md", "SYNC.md",
            "topics/intake.md", "topics/compare.md", "literature/access.md",
            "literature/README.md", "studies/README.md", "data/README.md",
            "writing/claims.md", "writing/outline.md", "journal/README.md",
            "src/README.md", "README.md", "DESIGN.md", "AGENTS.md"]
    docs.extend(f"literature/{s}.md" for s in ("survey", "reading") if (root / "literature" / f"{s}.md").is_file())
    for name in docs:
        yield root / name, "指南"
    for kind, (_, _, label) in KINDS.items():
        for path in records(root, kind):
            yield path, label


def build(root):
    init(root)
    docs = [(p.relative_to(root).as_posix(), label, read(p)) for p, label in pages(root)]
    return home.render(root, docs, KINDS)


# Only the reviewed blank forms may be shared. Check the index, not the working copy.
BLANK_FORMS = {
    "writing/templates/开题报告模板.docx": "705d6613b4097cdba45fdadf7c944f2aa066f8a4637263ff6c521437ee05624d",
    "writing/templates/文献综述模板.docx": "9a56156923c44bf6d5dba135b56cf9f1d5f4fa40fc5cf13732448d7ce96d1b7f",
}


def check_index(root):
    if not (root / ".git").exists():
        print("无 .git，跳过已跟踪文件检查")
        return []
    result = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tracked = result.stdout.decode("utf-8").split("\0")
    errors = []
    for name in tracked:
        if name in BLANK_FORMS:
            blob = subprocess.run(["git", "show", ":" + name], cwd=root, capture_output=True)
            if blob.returncode == 0 and hashlib.sha256(blob.stdout).hexdigest() == BLANK_FORMS[name]:
                continue
        path = Path(name.lower())
        if (name.lower().startswith(tuple(f + "/" for f in (*LOCAL, ".venv", "tmp")))
                or (name.lower().startswith("data/") and name not in
                    {"data/README.md", "data/catalog.csv", "data/dictionary.csv"})
                or path.name in (".env", "secrets.json", "index.html")
                or (path.name.startswith(".env.") and path.name != ".env.example")
                or path.suffix in {".pdf", ".docx", ".xlsx", ".pptx", ".pem", ".key", ".pfx"}):
            errors.append(f"请复核不宜跟踪的文件 {name}")
    return errors


def check(root):
    errors = check_index(root)
    bib = read(root / "literature/references.bib")
    keys = Counter(re.findall(r"(?im)^\s*@(?!comment\b|string\b|preamble\b)\w+\s*[{(]\s*("
                              + KEY + r")\s*,", bib))
    errors.extend(f"题录键重复 {k}" for k, n in keys.items() if n > 1)
    docs = dict(pages(root))
    for folder in ("writing", "topics", "studies", "journal", "literature"):
        for path in (root / folder).rglob("*.md"):
            if not any(f in path.parts for f in ("fulltext", "extracted")):
                docs.setdefault(path, "其他")
    for path, label in docs.items():
        name = path.relative_to(root)
        if not path.is_file():
            errors.append(f"缺少 {name}")
            continue
        body = read(path)
        if not body.startswith("# "):
            errors.append(f"{name} 缺少一级标题")
        if path.name == "STATUS.md" and not re.search(r"(?m)^下一步：\S", body):
            errors.append("STATUS.md 缺少下一步")
        prose = re.sub(r"```.*?```|`[^`\n]+`", "", body, flags=re.S)
        for link in re.findall(r"\]\(([^)\n]+)\)", prose):
            target = link.split("#")[0]
            if not target or re.match(r"^\w+:", target):
                continue
            actual = (path.parent / unquote(target)).resolve()
            if not actual.is_relative_to(root) or not actual.exists():
                errors.append(f"{name} 本地链接无效 {link}")
        cites = re.findall(r"\[@([^\]\s]+)\]", prose)
        if label == "阅读卡":
            match = re.search(r"(?m)^- 题录键：[ \t]*(\S+)", body)
            if match:
                cites.append(match[1])
            else:
                print(f"待核实 {name} 尚未填写题录键")
        for key in set(cites) - keys.keys():
            errors.append(f"{name} 找不到题录键 {key}")
    for kind in KINDS:
        if not (root / "templates" / f"{kind}.md").is_file():
            errors.append(f"缺少 {kind} 模板")
    for error in errors:
        print("检查失败", error)
    if not errors:
        print(f"检查通过，{len(docs)} 篇 Markdown，{len(keys)} 个题录键")
    return int(bool(errors))


def fingerprint(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def extract(root, path):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError as exc:
        raise ValueError("请在项目环境安装 requirements.txt 中的 pypdf") from exc
    try:
        digest = fingerprint(path)
        dest = root / "literature/extracted" / f"{path.stem}-{digest[:12]}.txt"
        if dest.exists():
            return dest
        with path.open("rb") as source:
            pdf = PdfReader(source)
            if pdf.is_encrypted:
                raise ValueError("请提供获准使用的未加密文件")
            content = [(p.extract_text() or "").strip() for p in pdf.pages]
        if not any(content):
            raise ValueError("没有提取到文字，扫描版可能需要 OCR")
        with dest.open("x", encoding="utf-8") as out:
            out.write(f"SHA256 {digest}\n")
            for n, text in enumerate(content, 1):
                out.write(f"\n--- PDF 第 {n} 页 ---\n{text or '（未提取到文字）'}\n")
        return dest
    except PyPdfError as exc:
        raise ValueError(f"PDF 解析失败 {exc}") from exc


def main():
    parser = argparse.ArgumentParser(description="硕士课题工作区")
    sub = parser.add_subparsers(dest="action", required=True)
    lookup = sub.add_parser("find", help="公开检索，输出 CSV、RIS 与本地阅读页")
    lookup.add_argument("query", nargs="?")
    lookup.add_argument("--source", choices=["crossref", "openalex", "semantic", "arxiv", "all"],
                        default="crossref", help="all 会把检索词发给四个公开数据库")
    lookup.add_argument("--open", action="store_true", help="在浏览器中打开本地结果页")
    combine = sub.add_parser("merge-ris", help="离线合并 RIS 或 EndNote 标记文本，按 DOI 去重")
    combine.add_argument("files", type=Path, nargs="+")
    lookup.add_argument("--limit", type=int, default=8, choices=range(1, 21))
    for name, help_text in [("build", "生成本地首页并补齐目录"), ("check", "检查链接、题录键和已跟踪文件"),
                            ("demo", "单独运行合成示例"), ("hash", "计算 SHA-256"), ("extract", "按页提取 PDF")]:
        cmd = sub.add_parser(name, help=help_text)
        if name in ("hash", "extract"):
            cmd.add_argument("path", type=Path)
    cmd = sub.add_parser("new", help="新建记录并更新首页")
    cmd.add_argument("kind", choices=KINDS)
    cmd.add_argument("title")
    cmd.add_argument("--key", help="阅读卡对应的题录键")
    args = parser.parse_args()
    if args.action == "find":
        query = args.query or input(f"仅限公开关键词（{args.source}）：")
        dest = papers.find(ROOT, query, args.limit, args.source)
        print("本地候选清单", dest)
        if args.open:
            import webbrowser
            webbrowser.open(dest.with_suffix(".html").as_uri())
        return 0
    if args.action == "merge-ris":
        print("合并清单", papers.combine(ROOT, args.files))
        return 0
    if args.action == "check":
        return check(ROOT)
    if args.action == "hash":
        print(fingerprint(args.path))
        return 0
    init(ROOT)
    if args.action == "demo":
        print("合成示例", demo.run(ROOT))
    elif args.action == "extract":
        print(extract(ROOT, args.path))
    else:
        if args.action == "new":
            print("已创建", new(ROOT, args.kind, args.title, args.key))
        print("首页", build(ROOT))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"操作失败 {exc}")
