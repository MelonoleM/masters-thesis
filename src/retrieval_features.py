"""S010 out-of-fold training features, aggregate local evaluation."""
import random
from src.window_vectors import data, vectors
from src.layered_retrieval import segments, pooled, bm25, scores, words


def splits(dialogs, ndev):
    for fold in range(5):
        bank = [i for i, j in enumerate(dialogs) if j % 5 != fold]
        query = [i for i, j in enumerate(dialogs) if j % 5 == fold]
        yield bank, query
    n = len(dialogs)
    yield list(range(n)), list(range(n, n+ndev))


def frequencies(labels):
    if len(labels) != 5 or any(y not in range(8) for y in labels):
        raise ValueError("invalid neighbors")
    return [labels.count(k)/5 for k in range(8)]


def main():
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.feature_extraction.text import TfidfVectorizer
    from scipy.sparse import hstack
    from threadpoolctl import threadpool_limits

    train, dev, windows = data()
    n, total = len(train), len(windows)
    dialogs = [r[0] for r in train]
    y = [r[3]-1 for r in train]
    gold = np.array([r[3]-1 for r in dev])
    ids = np.array([r[0] for r in dev])
    lookup = vectors(windows)
    recent = pooled(windows, lookup, "near")
    both = np.hstack([recent, pooled(windows, lookup, "old")])
    parts = []
    for mode in ("near", "old"):
        texts = [" ".join(words(segments(h, mode))) for h in windows]
        if mode == "near":
            near_texts = texts
        vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None,
                              min_df=2, sublinear_tf=True)
        vec.fit(texts[:n])
        parts.append(vec.transform(texts))
    base = hstack(parts, format="csr")
    rngs = {"E"+str(k): random.Random(k) for k in range(23, 28)}
    extra = {key: np.zeros((total, 8)) for key in ["B", "C", "D", *rngs]}
    seen = np.zeros(total, dtype=int)
    for bank, query in splits(dialogs, len(dev)):
        if {dialogs[k] for k in bank} & {dialogs[k] for k in query if k < n}:
            raise ValueError("dialogue overlap")
        seen[query] += 1
        for k in query:
            for name, rng in rngs.items():
                extra[name][k] = frequencies([y[j] for j in rng.sample(bank, 5)])
        for name, mat in (("B", None), ("C", recent), ("D", both)):
            sim = (bm25([near_texts[k] for k in bank+query], len(bank)) if mat is None
                   else mat[query] @ mat[bank].T)
            for k, row in zip(query, sim, strict=True):
                top = np.argsort(-row, kind="stable")[:5]
                extra[name][k] = frequencies([y[bank[j]] for j in top])
            del sim
    if not np.all(seen == 1):
        raise ValueError("query coverage")
    draws = np.random.default_rng(23).integers(0, 130, size=(2000, 130))
    point, boots = {}, {}
    for name in ["A", *extra]:
        x, hit = base, None
        if name != "A":
            f = extra[name]
            if not np.allclose(f.sum(axis=1), 1):
                raise ValueError("missing features")
            x = hstack([base, f], format="csr")
            hit = round(100*np.mean(f[n+np.arange(len(dev)), gold] > 0), 3)
            if name in "BCD" and hit != {"B":59.862, "C":61.246, "D":60.138}[name]:
                raise ValueError("S009 hit mismatch")
        with threadpool_limits(limits=1):
            clf = LogisticRegression(class_weight="balanced", max_iter=500).fit(x[:n], y)
            if max(clf.n_iter_) >= 500:
                raise RuntimeError("convergence")
            pred = clf.predict(x[n:])
        mats = np.zeros((130, 8, 8), dtype=int)
        np.add.at(mats, (ids, gold, pred), 1)
        cm = mats.sum(axis=0)
        point[name] = 100*scores(cm)
        boots[name] = 100*scores(mats[draws].sum(axis=1))
        if name == "A" and round(point[name], 3) != 23.986:
            raise ValueError("baseline mismatch")
        print(name, round(100*(gold==pred).mean(), 3), round(point[name], 3),
              hit, np.round(100*cm.diagonal()/cm.sum(1), 1))
    for a, b in [(k,"A") for k in ("B","C","D","E23")]+[(k,"E23") for k in "BCD"]+[("D","C")]:
        print(a, b, round(point[a]-point[b], 3),
              np.round(np.quantile(boots[a]-boots[b], [.025, .975]), 3))


if __name__ == "__main__":
    main()
