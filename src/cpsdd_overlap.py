"""Exact CPsDD overlap audit. Print aggregates only, never access the test split."""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("group", "problem_type", "problem_cause", "problem_focus")


def records(stream):
    """Decode an array of objects in bounded chunks, rejecting malformed tails."""
    decoder = json.JSONDecoder()
    buf = ""
    state = "start"
    while True:
        chunk = stream.read(1024 * 1024)
        buf += chunk
        pos = 0
        while pos < len(buf):
            ch = buf[pos]
            if ch in " \t\r\n":
                pos += 1
                continue
            if state == "start" and ch == "[":
                state = "first"
            elif state in ("first", "after") and ch == "]":
                state = "end"
            elif state == "after" and ch == ",":
                state = "item"
            elif state in ("first", "item") and ch == "{":
                try:
                    row, pos = decoder.raw_decode(buf, pos)
                except json.JSONDecodeError:
                    if not chunk:
                        raise
                    break
                yield row
                state = "after"
                continue
            else:
                raise ValueError("invalid array structure")
            pos += 1
        buf = buf[pos:]
        if not chunk:
            if state != "end":
                raise ValueError("incomplete array")
            return


def read_split(code):
    with (ROOT / "data/catalog.csv").open(encoding="utf-8-sig") as catalog:
        entry, = [r for r in csv.reader(catalog) if r and r[0] == code]
    path = ROOT / "data/raw" / entry[5]
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != entry[6]:
            raise ValueError(f"{code} hash mismatch")
    with path.open(encoding="utf-8-sig") as f:
        yield from records(f)


def keys(row):
    messages = row["dialog"]
    seq = tuple((m["speaker"], m["content"]) for m in messages)
    yield "id", row["id"], None
    yield "dialog", seq, None
    yield "scenario", tuple(row[k] for k in FIELDS), None
    yield "situation", row["situation"], None
    yield "path", row["dialog_path"], None
    yield "situation_path", (row["situation"], row["dialog_path"]), None
    for i in range(1, len(seq)):
        if seq[i-1][0] == "用户" and seq[i][0] == "系统":
            label = messages[i]["annotation"]["strategy"]
            if not label:
                raise ValueError("empty target")
            yield "prefix", seq[:i], label
            yield "window", seq[max(0, i-4):i], label
            if i > 4:
                yield "long_window", seq[i-4:i], label


def audit(dev, train):
    # Keep only development keys. Train labels are read for conflict counts only.
    index = defaultdict(dict)
    counts = Counter()
    for row in dev:
        for name, key, label in keys(row):
            index[name].setdefault(key, Counter())[label] += 1
    hits = defaultdict(lambda: defaultdict(set))
    for row in train:
        for name, key, label in keys(row):
            counts[name] += 1
            if key in index[name]:
                hits[name][key].add(label)
    result = {}
    for name, groups in index.items():
        matched = hits[name]
        total = sum(c.total() for c in groups.values())
        overlap = sum(groups[k].total() for k in matched)
        conflict = sum(n for k, labels in matched.items()
                       for y, n in groups[k].items() if y not in labels)
        result[name] = (counts[name], total, len(groups), len(matched), overlap, conflict)
    return result


if __name__ == "__main__":
    print("unit train_n dev_n dev_unique shared_unique dev_hits label_absent")
    for unit, stats in audit(read_split("D002"), read_split("D012")).items():
        print(unit, *stats)
