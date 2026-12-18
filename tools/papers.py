"""Public metadata discovery and offline RIS consolidation. No subscription sessions."""
import csv
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET


@dataclass
class Paper:
    title: str
    authors: list
    year: str
    venue: str
    doi: str
    url: str
    source: str
    oa: str = ""
    kind: str = "GEN"


def clean(value):
    return " ".join(str(value or "").split())


def doi_of(value):
    doi = re.sub(r"^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)", "", clean(value), flags=re.I)
    return doi.lower() if re.fullmatch(r"10\.\d{4,9}/\S+", doi) else ""


def link(value):
    url = clean(value)
    try:
        parts = urlsplit(url)
        if parts.scheme in ("https", "http") and parts.hostname and not parts.username:
            return url
    except ValueError:
        pass
    return ""


def publication(title, authors, year, venue, doi, url, source, oa="", kind="GEN"):
    doi = doi_of(doi)
    landing = "https://doi.org/" + quote(doi, safe="/") if doi else link(url)
    return Paper(clean(title), [clean(a) for a in authors if clean(a)], clean(year),
                 clean(venue), doi, landing, source, link(oa), kind)


def crossref(item):
    year = ""
    for field in ("published", "issued", "published-print", "published-online"):
        dates = (item.get(field) or {}).get("date-parts") or [[]]
        if dates[0] and dates[0][0]:
            year = dates[0][0]
            break
    names = [a.get("name") or ", ".join(a[k] for k in ("family", "given") if a.get(k))
             for a in item.get("author", [])]
    kind = {"journal-article": "JOUR", "proceedings-article": "CPAPER",
            "book": "BOOK", "book-chapter": "CHAP"}.get(item.get("type"), "GEN")
    return publication((item.get("title") or [""])[0], names, year,
                       (item.get("container-title") or [""])[0], item.get("DOI"),
                       item.get("URL"), "Crossref", kind=kind)


def rows(items):
    """Original seven-column export for callers using Crossref directly."""
    for p in unique(crossref(item) for item in items if doi_of(item.get("DOI"))):
        yield [p.title, " / ".join(p.authors), p.year, p.venue, p.doi, p.url, "题录待核实"]


def openalex(item):
    primary = item.get("primary_location") or {}
    oa = item.get("best_oa_location") or {}
    authors = [(a.get("author") or {}).get("display_name") for a in item.get("authorships", [])]
    return publication(item.get("title"), authors, item.get("publication_year"),
                       (primary.get("source") or {}).get("display_name"), item.get("doi"),
                       primary.get("landing_page_url") or item.get("id"), "OpenAlex",
                       oa.get("pdf_url") or oa.get("landing_page_url"))


def semantic(item):
    return publication(item.get("title"), [a.get("name") for a in item.get("authors", [])],
                       item.get("year"), item.get("venue"), (item.get("externalIds") or {}).get("DOI"),
                       item.get("url"), "Semantic Scholar", (item.get("openAccessPdf") or {}).get("url"))


def arxiv(feed):
    for entry in ET.fromstring(feed).findall("{*}entry"):
        url = entry.findtext("{*}id", "").replace("http://arxiv.org/", "https://arxiv.org/")
        if not url.startswith("https://arxiv.org/abs/"):
            raise ValueError("arXiv 未返回有效记录")
        authors = [a.text for a in entry.findall("{*}author/{*}name")]
        # The DOI in this feed may identify a later publication. Keep versions separate.
        yield publication(entry.findtext("{*}title"), authors, entry.findtext("{*}published", "")[:4],
                          "arXiv 预印本", "", url, "arXiv", url.replace("/abs/", "/pdf/"))


def fetch(source, query, limit):
    if source == "crossref":
        url = "https://api.crossref.org/works?"
        params = {"query.bibliographic": query, "rows": limit,
                  "select": "DOI,title,author,published,issued,published-print,published-online,container-title,type,URL"}
    elif source == "openalex":
        url = "https://api.openalex.org/works?"
        params = {"search": query, "per_page": limit,
                  "select": "title,doi,publication_year,authorships,primary_location,best_oa_location,id"}
    elif source == "arxiv":
        url = "https://export.arxiv.org/api/query?"
        params = {"search_query": 'all:"' + query.replace('"', '') + '"',
                  "start": 0, "max_results": limit}
        with urlopen(Request(url + urlencode(params), headers={"User-Agent": "ThesisWorkspace/0.3"}),
                     timeout=18) as response:
            return list(arxiv(response.read()))
    else:
        url = "https://api.semanticscholar.org/graph/v1/paper/search/bulk?"
        params = {"query": query, "sort": "citationCount:desc",
                  "fields": "title,year,authors,venue,url,openAccessPdf,externalIds"}
    req = Request(url + urlencode(params), headers={"User-Agent": "ThesisWorkspace/0.3",
                                                    "Accept": "application/json"})
    with urlopen(req, timeout=18) as response:
        data = json.load(response)
    if source == "crossref":
        return [crossref(x) for x in data["message"]["items"] if doi_of(x.get("DOI")) or link(x.get("URL"))]
    if source == "openalex":
        return [openalex(x) for x in data["results"]]
    # Keep the service's citation ordering within each title-match group.
    terms = query.casefold().strip('"').split()
    hits = sorted(data["data"], key=lambda item: -sum(
        term in clean(item.get("title")).casefold() for term in terms))
    return [semantic(x) for x in hits[:limit]]


def unique(records):
    by_doi = {}
    for p in records:
        key = p.doi.casefold()
        if not key or key not in by_doi:
            if key:
                by_doi[key] = p
            yield p
            continue
        first = by_doi[key]
        if p.source not in first.source.split(" + "):
            first.source += " + " + p.source
        for field in ("title", "authors", "year", "venue", "oa"):
            if not getattr(first, field):
                setattr(first, field, getattr(p, field))
        if first.kind == "GEN":
            first.kind = p.kind


def cell(value):
    text = clean(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def write_ris(records, path):
    with path.open("x", encoding="utf-8") as out:
        for p in records:
            fields = [("TY", p.kind), ("TI", p.title)] + [("AU", a) for a in p.authors]
            fields += [("PY", p.year), ("T2", p.venue), ("DO", p.doi), ("UR", p.url)]
            for tag, value in fields:
                if value:
                    out.write(f"{tag}  - {clean(value)}\n")
            out.write("ER  - \n\n")


def read_ris(path):
    fields = {}
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if any(line.startswith("%0 ") for line in lines):
        yield from read_endnote(lines, path.name)
        return
    for line in lines:
        match = re.match(r"^([A-Z0-9]{2})\s+-\s*(.*)", line)
        if not match:
            continue
        tag, value = match.groups()
        if tag == "TY":
            if fields:
                raise ValueError(f"{path.name} 记录缺少 ER")
            fields["TY"] = value if re.fullmatch("[A-Z0-9]+", value) else "GEN"
        elif tag == "ER" and fields:
            yield publication(fields.get("TI") or fields.get("T1"), fields.get("AU", []),
                              (fields.get("PY") or fields.get("Y1") or "")[:4],
                              fields.get("JO") or fields.get("JF") or fields.get("T2"),
                              fields.get("DO"), fields.get("UR"), path.name, kind=fields["TY"])
            fields = {}
        elif fields and tag in ("AU", "A1"):
            fields.setdefault("AU", []).append(value)
        elif fields:
            fields[tag] = value
    if fields:
        raise ValueError(f"{path.name} 记录缺少 ER")


def read_endnote(lines, name):
    """Read the common %0/%A/%T EndNote tagged export, not binary .enl libraries."""
    fields = {}
    kinds = {"journal article": "JOUR", "conference paper": "CPAPER", "book": "BOOK",
             "thesis": "THES", "book section": "CHAP", "期刊文章": "JOUR"}
    for line in [*lines, "%0 end"]:
        tag, _, value = line.partition(" ")
        if tag == "%0":
            if fields:
                if not fields.get("%T"):
                    raise ValueError(f"{name} 记录缺少 %T 题名")
                yield publication(fields["%T"], fields["authors"], fields.get("%D"),
                                  fields.get("%J") or fields.get("%B"), fields.get("%R"),
                                  fields.get("%U"), name, kind=fields["kind"])
            fields = {"kind": kinds.get(value.strip().casefold(), "GEN"), "authors": []}
        elif fields and tag == "%A":
            fields["authors"].append(value)
        elif fields and tag in ("%T", "%D", "%J", "%B", "%R", "%U"):
            fields[tag] = value.strip()


def combine(root, paths):
    records, notes = [], []
    for path in paths:
        batch = list(read_ris(path))
        if not batch:
            raise ValueError(f"{path.name} 没有有效的 RIS 或 EndNote 文本记录，请检查 UTF-8 编码与格式")
        records.extend(batch)
        notes.append(f"{path.name} · {len(batch)} 条")
    return save(root, "本地题录合并", records, notes)


def find(root, query, limit, source="crossref"):
    if not query.strip():
        raise ValueError("请填写公开检索词")
    sources = ["crossref", "openalex", "semantic", "arxiv"] if source == "all" else [source]
    records, notes = [], []
    success = 0
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        jobs = {name: pool.submit(fetch, name, query, limit) for name in sources}
        for name, job in jobs.items():
            try:
                batch = job.result()
                records.extend(batch)
                success += 1
                notes.append(f"{name} · 返回 {len(batch)} 条")
            except HTTPError as exc:
                notes.append(f"{name} · 失败 HTTP {exc.code}" + (" 限流，请稍后再试" if exc.code == 429 else ""))
            except (OSError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError) as exc:
                notes.append(f"{name} · 未完成 {type(exc).__name__}")
    if not success:
        raise ValueError("，".join(notes))
    if "semantic" in sources:
        notes.append("Semantic 按被引数取首批，优先题名命中")
    return save(root, query, records, notes + [f"每库保留上限 {limit}"])


def save(root, query, records, notes):
    now = datetime.now(timezone.utc)
    dest = root / "outputs" / "search" / now.strftime("%Y%m%dT%H%M%S%fZ.csv")
    dest.parent.mkdir(parents=True, exist_ok=True)
    records = list(unique(records))
    summary = "　".join(notes)
    print(summary)
    with dest.open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["题名", "作者", "年份", "来源", "DOI", "入口", "状态", "检索词", "检索时间UTC",
                         "题录来源", "可能的开放全文", "筛选决定", "理由", "检索概况"])
        for p in records:
            writer.writerow([cell(x) for x in [p.title, " / ".join(p.authors), p.year, p.venue, p.doi,
                             p.url, "题录待核实", query, now.isoformat(), p.source, p.oa, "", "", summary]])
            print(p.year or "年份待核实", cell(p.title), p.url)
    write_ris(records, dest.with_suffix(".ris"))
    from tools.search_view import render
    render(dest, query, records, summary)
    print(f"合并后 {len(records)} 条，未核实全文", dest.with_suffix(".html"))
    return dest
