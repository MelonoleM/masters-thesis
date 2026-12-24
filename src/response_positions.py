"""Aggregate response positions and joint strategy prefixes; no dialogue text output."""
import csv
import random
import sys
from collections import Counter
from src.cpsdd_overlap import read_split
from src.cpsdd_stages import targets
from src.first_pass import samples


def english(row):
    d = row["dialog"]
    labels = tuple(m["annotation"]["strategy"] for i, m in enumerate(d)
                   if i and d[i-1]["speaker"] == "seeker" and m["speaker"] == "supporter")
    if labels != tuple(y for _, y in samples([row])):
        raise ValueError("S001 filtering changes positions")
    return labels


def profile(paths, minimum=1, limit=None):
    eligible = [p for p in paths if len(p) >= minimum]
    k = 1
    while eligible and (limit is None or k <= limit):
        labels = Counter(p[k-1] for p in eligible)
        prefixes = Counter(p[:k] for p in eligible)
        mode, count = labels.most_common(1)[0]
        top, support = prefixes.most_common(1)[0]
        yield (k, len(eligible), mode, count, round(100*count/len(eligible), 2),
               len(prefixes), support, round(100*support/len(eligible), 2),
               " → ".join(top) if k <= 6 else "",
               " | ".join(f"{s}={n}" for s, n in labels.most_common()))
        eligible = [p for p in eligible if len(p) > k]
        k += 1


def datasets():
    for name, code in [("训练", "D012"), ("开发", "D002")]:
        yield "CPsDD", name, [tuple(y for _, _, y in targets(r)) for r in read_split(code)]
    rows = list(read_split("D001"))
    random.Random(42).shuffle(rows)
    for name, subset in [("训练", rows[:1040]), ("开发", rows[1040:1170])]:
        yield "ESConv", name, [english(r) for r in subset]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["语料", "集合", "范围", "序号", "到达数", "最多类", "次数", "占比%",
                     "前缀种数", "最多前缀次数", "最多前缀占比%", "最多前缀前六次内", "策略频数"])
    for corpus, split, paths in datasets():
        for group, stats in [("全部", profile(paths)), ("至少六次", profile(paths, 6, 6))]:
            for row in stats:
                writer.writerow([corpus, split, group, *row])
