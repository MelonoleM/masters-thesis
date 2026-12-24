"""S005. Default mode writes only local indices. Never redirect review output."""
import argparse
from collections import Counter, defaultdict
import json

import random
import re
import sys

from src.cpsdd_overlap import ROOT, read_split
from src.first_pass import samples
from src.esconv_history import history

BASE = ROOT / "private" / "S005"


def draw(pools):
    rng = random.Random(23)
    chosen = {}
    for key, n in (("older", 20), ("short", 5)):
        pool = pools[key]
        available = sorted(set(pool) - chosen.keys())
        for j in rng.sample(available, min(n, len(available))):
            chosen[j] = rng.choice(pool[j])
    order = list(chosen.items())
    random.Random(24).shuffle(order)
    return order


def frame():
    rows = list(read_split("D001"))
    if len(rows) != 1300:
        raise ValueError("D001 size")
    random.Random(42).shuffle(rows)
    dev = rows[1040:1170]
    seen = {x for x, _ in samples(rows[:1040])}
    pools = defaultdict(lambda: defaultdict(list))
    keys = {}
    for j, row in enumerate(dev):
        d = row["dialog"]
        for i in range(1, len(d)):
            if (d[i-1]["speaker"], d[i]["speaker"]) != ("seeker", "supporter"):
                continue
            text = " ".join(m["content"] for m in d[max(0, i-4):i])
            x = tuple(re.findall("[a-z]+", text.lower()))
            if x and x not in seen and d[i]["annotation"].get("strategy"):
                key, _ = history([m["speaker"] for m in d[:i]])
                pools[key][j].append(i)
                keys[j, i] = x
    if list(keys.values()) != [x for x, _ in samples(dev) if x not in seen]:
        raise ValueError("query mismatch")
    counts = {k: sum(map(len, v.values())) for k, v in pools.items()}
    if counts != dict(short=187, older=1243, support_only=15):
        raise ValueError("frame changed")
    order = draw(pools)
    if len(order) != 25 or len(dict(order)) != 25:
        raise ValueError("insufficient distinct dialogues")
    return dev, order, len(order) - len({keys[t] for t in order})


def view(dialog, stop, short=False, omit=()):
    start = max(0, stop-4) if short else 0
    return [(k+1-start, dialog[k]["speaker"], dialog[k]["content"])
            for k in range(start, stop) if k+1 not in omit]


def save_once(path, obj):
    data = json.dumps(obj, sort_keys=True)
    if path.exists():
        if path.read_text(encoding="utf8") != data:
            raise ValueError("existing record differs")
    else:
        with path.open("x", encoding="utf8") as f:
            f.write(data)


def ask(prompt, options):
    while True:
        answer = input(prompt).strip()
        if len(answer) == 1 and answer in options:
            return answer


def review(dev, order, who):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise RuntimeError("local interactive terminal required")
    folder = BASE / who
    folder.mkdir(exist_ok=True)
    for phase in ("short", "full", "omit"):
        for n, (j, i) in enumerate(order, 1):
            dest = folder / f"{phase}-{n:02}.json"
            if dest.exists():
                continue
            omit = []
            if phase == "omit":
                omit = json.loads((folder / f"full-{n:02}.json").read_text())["evidence"]
                if not omit:
                    continue
            print(phase, n)
            for line, role, text in view(dev[j]["dialog"], i, phase == "short", omit):
                print(line, role, ascii(text))
            rec = dict(request=ask("请求 0无 1事实 2建议 3情感 4其他 5不明 ", "012345"),
                       constraint=ask("行动约束 0无 1已知 2拒绝 3已完成 4其他 5不明 ", "012345"),
                       unclear=ask("未决 0无 1意图 2事实 3两者 4其他 ", "01234"))
            if phase == "full":
                key = ask("历史 0无新增 1单点 2跨时点 3中间过程 4不足 ", "01234")
                evidence = []
                if key in ("1", "2", "3"):
                    if i <= 4:
                        raise ValueError("control changed: review process")
                    while not evidence:
                        parts = input("旧证据行号，空格分隔 ").split()
                        if all(p.isdecimal() and 1 <= int(p) <= i-4 for p in parts):
                            evidence = sorted(set(map(int, parts)))
                rec.update(kind=key, evidence=evidence)
            if phase == "omit":
                rec["effect"] = ask("去除后 0不变 1改变 2无法判断 ", "012")
            save_once(dest, rec)
            if phase == "full" and i <= 4:
                prior = json.loads((folder / f"short-{n:02}.json").read_text())
                if any(rec[k] != v for k, v in prior.items()):
                    raise ValueError("control mismatch: inspect before resuming")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--review", choices=["A", "B"])
    args = parser.parse_args()
    dev, order, repeats = frame()
    BASE.mkdir(parents=True, exist_ok=True)
    save_once(BASE / "indices.json", order)
    if args.review:
        review(dev, order, args.review)
        return
    groups = Counter()
    for j, i in order:
        d = dev[j]["dialog"]
        a, b = view(d, i, True), view(d, i)
        if [r[1:] for r in a] != [r[1:] for r in b[-4:]]:
            raise ValueError("window mismatch")
        key, ends = history([r[1] for r in b])
        groups[key, min(ends, 2)] += 1
    print("dialogs", len(order), "duplicate queries", repeats, groups)


if __name__ == "__main__":
    main()
