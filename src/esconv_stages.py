"""Descriptive cross-check using the S001 English split and sample filter."""
from collections import Counter
import random
import re
from src.cpsdd_overlap import read_split
from src.cpsdd_stages import STAGES
from src.first_pass import samples


def by_stage(rows):
    for row in rows:
        d = row["dialog"]
        first = True
        for i in range(1, len(d)):
            if d[i-1]["speaker"] == "seeker" and d[i]["speaker"] == "supporter":
                stage = STAGES[0 if first else 1 if i <= 4 else 2]
                first = False
                context = " ".join(m["content"] for m in d[max(0, i-4):i])
                if re.search("[a-z]", context.lower()) and d[i]["annotation"].get("strategy"):
                    yield stage


def tagged(rows):
    return [(s, x, y) for s, (x, y) in zip(by_stage(rows), samples(rows), strict=True)]


if __name__ == "__main__":
    data = list(read_split("D001"))
    random.Random(42).shuffle(data)
    train, dev = tagged(data[:1040]), tagged(data[1040:1170])
    seen = {x for _, x, _ in train}
    for name, group in [("train", train), ("dev", dev),
                        ("filtered", [r for r in dev if r[1] not in seen])]:
        for stage in STAGES:
            c = Counter(y for s, _, y in group if s == stage)
            print(name, stage, c.total(), len(c), c.most_common(1),
                  round(100 * max(c.values()) / c.total(), 2))
