"""Search public Crossref metadata. Never send cookies or local document contents."""
import csv
import json
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


def rows(items):
    seen = set()
    for item in items:
        doi = item.get("DOI", "").strip().lower()
        if doi in seen or not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
            continue
        seen.add(doi)
        authors = [" ".join(str(a.get(k, "")) for k in ("given", "family", "name")).strip()
                   for a in item.get("author", [])]
        year = ""
        for field in ("published", "issued"):
            dates = (item.get(field) or {}).get("date-parts") or [[]]
            if dates[0] and dates[0][0]:
                year = str(dates[0][0])
                break
        yield [(item.get("title") or [""])[0], " / ".join(authors),
               year, (item.get("container-title") or [""])[0],
               doi, "https://doi.org/" + quote(doi, safe="/"), "题录待核实"]


def cell(value):
    text = " ".join(value.split())
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def find(root, query, limit):
    if not query.strip():
        raise ValueError("请填写公开检索词")
    params = urlencode({"query.bibliographic": query, "rows": limit,
                        "select": "DOI,title,author,published,issued,container-title"})
    req = Request("https://api.crossref.org/works?" + params,
                  headers={"User-Agent": "ThesisWorkspace/0.2", "Accept": "application/json"})
    with urlopen(req, timeout=20) as response:
        result = json.load(response)
    items = list(rows(result["message"]["items"]))
    now = datetime.now(timezone.utc)
    dest = root / "outputs" / "search" / now.strftime("%Y%m%dT%H%M%S%fZ.csv")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["题名", "作者", "年份", "来源", "DOI", "入口", "状态", "检索词", "检索时间UTC"])
        for record in items:
            writer.writerow([cell(field) for field in record + [query, now.isoformat()]])
            print(record[2] or "年份待核实", cell(record[0]), record[5])
    print(f"Crossref 候选 {len(items)} 条，仅含题录，未核实全文")
    return dest
