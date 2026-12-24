"""Run from repository root: python -m src.cpsdd_near"""
from collections import Counter, defaultdict
from unicodedata import category, normalize
from src.cpsdd_overlap import read_split


def clean(text):
    return "".join(c for c in normalize("NFKC", text)
                   if not c.isspace() and not category(c).startswith("P"))


def grams(texts):
    return {(i, t[j:j+2]) for i, t in enumerate(texts)
            for j in range(max(1, len(t)-1))}


def windows(rows):
    for row in rows:
        seq = []
        first = True
        for m in row["dialog"]:
            role, text = m["speaker"], m["content"]
            if role == "系统" and seq and seq[-1][0] == "用户":
                yield first, len(seq) <= 4, tuple(seq[-4:])
                first = False
            seq.append((role, text, clean(text)))


def prefix(tokens, freq):
    # A pair with J >= 4/5 must share its first common token in both
    # prefixes: at most floor(n/5) tokens per set can be unmatched.
    return sorted(tokens, key=lambda t: (freq[t], t))[:len(tokens)//5 + 1]


def audit(dev, train, *, on_level=None):
    rows = list(windows(dev))
    raw = {w for _, _, w in rows}
    norm = {(tuple(r for r, _, _ in w), tuple(c for _, _, c in w)) for w in raw}
    freq = Counter(g for _, texts in norm for g in grams(texts))
    index = defaultdict(list)
    cached = {}
    for key in norm:
        roles, texts = key
        tokens = grams(texts)
        cached[key] = tokens
        for pos, g in enumerate(prefix(tokens, freq)):
            index[roles, g].append((key, len(tokens), pos))
    levels = Counter()
    exact, openings, users, pairs = set(), set(), set(), set()
    for first, _, w in windows(train):
        if first and len(w) == 2:
            openings.add(w[0][1])
            users.add(w[1][1])
            pairs.add((w[0][1], w[1][1]))
        if w in raw:
            exact.add(w)
        roles = tuple(r for r, _, _ in w)
        texts = tuple(c for _, _, c in w)
        if (roles, texts) in norm:
            levels[roles, texts] = 3
        tokens = grams(texts)
        candidates = set()
        a = len(tokens)
        for pos, g in enumerate(prefix(tokens, freq)):
            for key, b, j in index.get((roles, g), ()):
                # At the first shared token, intersection cannot exceed either suffix.
                if 9 * min(a - pos, b - j) >= 4 * (a + b):
                    candidates.add(key)
        for key in candidates:
            if levels[key] >= 2:
                continue
            other = cached[key]
            a, b = len(tokens), len(other)
            if 5 * min(a, b) < 4 * max(a, b):
                continue
            common = len(tokens & other)
            union = a + b - common
            if 5 * common >= 4 * union:
                levels[key] = 2 if 10 * common >= 9 * union else 1
    result = defaultdict(Counter)
    for first, early, w in rows:
        key = tuple(r for r, _, _ in w), tuple(c for _, _, c in w)
        level = 4 if w in exact else levels[key]
        if on_level is not None:
            on_level(first, early, level)
        result["early" if early else "late"][level] += 1
        if first:
            result["first"][level] += 1
            if len(w) == 2:
                x, y = w[0][1], w[1][1]
                result["opening_user_pair"][x in openings, y in users, (x, y) in pairs] += 1
    return dict(result)


if __name__ == "__main__":
    print(audit(read_split("D002"), read_split("D012")))
