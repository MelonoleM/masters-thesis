"""S031 descriptive audit. Only aggregate counts leave memory."""
from collections import defaultdict, Counter
from bisect import bisect_right
import re


def normalize(history):
    return tuple((role, " ".join(s.casefold().split())) for role, s in history)


def repeat_stats(records):
    groups = defaultdict(list)
    for key, d, y in records:
        groups[key].append((d, y))
    counts = Counter()
    for values in groups.values():
        docs = Counter(d for d, _ in values)
        if len(docs) < 2:
            continue
        labels, both = Counter(y for _, y in values), Counter(values)
        n = len(values)
        pairs = sum(n - docs[d] for d, y in values) // 2
        same = sum(labels[y] - both[d, y] for d, y in values) // 2
        counts.update(groups=1, windows=n, conflicts=int(len(labels) > 1),
                      pairs=pairs, different=pairs-same, macro=(pairs-same)/pairs,
                      errors=n-max(labels.values()))
        counts["largest"] = max(counts["largest"], pairs)
    if counts:
        counts["macro"] = round(counts["macro"]/counts["groups"], 5)
    return dict(counts)


def tokens(h):
    for i, (role, s) in enumerate(reversed(h)):
        words = re.findall(r"\w+", s)
        for w in words:
            yield f"{i}:{role}:{w}"
        for a, b in zip(words, words[1:]):
            yield f"{i}:{role}:{a} {b}"


def nearest(rows):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    histories = [normalize(h) for d, i, h, y in rows]
    mat = TfidfVectorizer(analyzer=tokens).fit_transform(histories)
    pool = defaultdict(list)
    codes = {}
    for j, (d, i, h, y) in enumerate(rows):
        pool[bisect_right((4, 8, 16, 32), i), tuple(r for r, _ in h)].append(j)
        codes.setdefault(histories[j], j)
    stats = defaultdict(list)
    for ids in pool.values():
        x = mat[ids]
        docs, labels, keys = np.array([(rows[j][0], rows[j][3], codes[histories[j]])
                                        for j in ids]).T
        for start in range(0, len(ids), 128):
            scores = (x[start:start+128] @ x.T).toarray()
            for k, score in enumerate(scores, start):
                valid = (docs != docs[k]) & (keys != keys[k])
                if not valid.any():
                    continue
                score[~valid] = -1
                best = score.max()
                match = labels == labels[k]
                obs = match[score == best].mean()
                ref = match[valid].mean()
                for b in ("all", bisect_right((.3, .5, .7), best),
                          "early" if rows[ids[k]][1] < 4 else "later"):
                    stats[b].append((obs, ref, best))
                if rows[ids[k]][1] >= 4 and best >= .3:
                    stats["later >=.3"].append((obs, ref, best))
                if best >= .7 and rows[ids[k]][1] >= 4:
                    stats["later >=.7"].append((obs, ref, best))
    for b, a in stats.items():
        print(b, len(a), np.mean(a, axis=0).round(5))
    print("no pool", len(rows)-len(stats["all"]))
    print("later >=.7 count", len(stats["later >=.7"]))


def main():
    from src.group_cv import train_rows
    from src.unified_dev import positions
    data, _ = train_rows()
    rows = list(positions(data))
    assert len(rows) == 14190
    for n in (1, 2, 3):
        print("length", n, repeat_stats((tuple(h), d, y) for d, i, h, y in rows if i == n))
    keys = {
        "full": lambda d, i, h: tuple((v["speaker"], v["content"])
                                       for v in data[d]["dialog"][:i]),
        "four": lambda d, i, h: tuple(h),
        "normalized": lambda d, i, h: normalize(h),
        "two": lambda d, i, h: tuple(h[-2:]),
        "one": lambda d, i, h: tuple(h[-1:]),
        "reply": lambda d, i, h: data[d]["dialog"][i]["content"],
    }
    if all(v.get("situation") for v in data):
        keys["scenario"] = lambda d, i, h: (data[d]["situation"], keys["full"](d, i, h))
    for name, fn in keys.items():
        for cut in (0, 4):
            sample = [(fn(d, i, h), d, y) for d, i, h, y in rows if i >= cut]
            print(name, cut, len(sample), repeat_stats(sample))
    nearest(rows)


if __name__ == "__main__":
    main()
