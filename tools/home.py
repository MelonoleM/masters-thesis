"""Build a self-contained, read-only local index of approved Markdown paths."""
import html
import json
import re
from collections import Counter
from datetime import datetime


def render(root, docs, kinds):
    try:
        from markdown_it import MarkdownIt
        md = MarkdownIt("commonmark", {"html": False}).enable("table")
        md.disable("image")
        convert = md.render
    except ImportError:
        def convert(text):
            return "<pre>" + html.escape(text) + "</pre>"

    status = docs[0][2]
    step = re.search(r"(?m)^下一步：(.+)", status)
    records = [{"path": path, "group": group, "title": body.split("\n")[0].removeprefix("# "),
                "html": convert(body)} for path, group, body in docs]
    counts = Counter(r["group"] for r in records)
    menu = "".join(f'<button data-group="{label}">{label}<b>{counts[label]}</b></button>'
                   for label in ("指南", *(v[2] for v in kinds.values())))
    fields = {
        "date": datetime.now().strftime("%Y.%m.%d  %H:%M"),
        "phase": html.escape(records[0]["title"]),
        "step": html.escape(step[1] if step else "请更新 STATUS.md"),
        "menu": menu,
        "docs": json.dumps(records, ensure_ascii=False).replace("<", r"\u003c"),
    }
    template = (root / "tools/home.html").read_text(encoding="utf-8")
    page = re.sub(r"{{(\w+)}}", lambda m: fields[m[1]], template)
    dest = root / "index.html"
    tmp = dest.with_suffix(".html.tmp")
    tmp.write_text(page, encoding="utf-8")
    tmp.replace(dest)
    return dest
