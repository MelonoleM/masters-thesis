"""Archive public ACL papers from a verified Q CSV. Run from repository root."""
import argparse, csv, hashlib, io, re, time, urllib.request
import tempfile
from pathlib import Path
from pypdf import PdfReader

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", type=lambda s: s if re.fullmatch(r"Q[0-9]+", s) else parser.error("Expected Q number"))
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    root = Path("literature")
    folder = root / "fulltext"
    folder.mkdir(exist_ok=True)
    index = root / "searches" / (args.query + "-files.csv")
    old = {}
    if index.exists():
        with index.open(encoding="utf-8-sig") as f:
            old = {r["ACL Anthology ID"]: r for r in csv.DictReader(f)}
    with (index.parent / (args.query+".csv")).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    output = []
    failures = 0
    keys = [r["ACL Anthology ID"] for r in rows]
    if not keys or len(set(keys)) != len(keys) or old.keys() - set(keys):
        raise ValueError("Empty, duplicate or removed IDs. Review the manifest first.")
    for row in rows:
        key = row["ACL Anthology ID"]
        if not re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*", key):
            raise ValueError(key)
        url = "https://aclanthology.org/" + key + ".pdf"
        path = folder / (key+".pdf")
        prev = old.get(key, {})
        digest, pages = prev.get("SHA256",""), prev.get("pages","")
        try:
            if path.exists():
                data = path.read_bytes()
            elif args.download:
                time.sleep(1)
                with urllib.request.urlopen(url, timeout=180) as response:
                    data = response.read(60000001)
            else:
                raise FileNotFoundError()
            if len(data)>60000000 or not data.startswith(b"%PDF-"):
                raise ValueError("invalid PDF or too large")
            sha = hashlib.sha256(data).hexdigest()
            if digest and sha != digest:
                raise ValueError("version conflict")
            count = len(PdfReader(io.BytesIO(data)).pages)
            if not count:
                raise ValueError("empty PDF")
            if not path.exists():
                with tempfile.TemporaryDirectory(dir=folder) as tmp:
                    temp = Path(tmp) / "verified.pdf"
                    temp.write_bytes(data)
                    path.hardlink_to(temp)
            digest, pages = sha, count
            print(key, count, flush=True)
        except Exception as exc:
            failures += 1
            print(key, type(exc).__name__, str(exc)[:100], flush=True)
        output.append([key,url,path.as_posix(),pages,digest,prev.get("P","")])
    with index.with_suffix(".tmp").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["ACL Anthology ID","URL","path","pages","SHA256","P"])
        writer.writerows(output)
    index.with_suffix(".tmp").replace(index)
    print(f"{len(rows)-failures}/{len(rows)} verified")
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
