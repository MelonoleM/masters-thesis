"""S008. Local only, aggregate output. Python with scikit-learn 1.6.1."""
from collections import Counter
import random

from src.cpsdd_overlap import read_split
from src.esconv_history import history
from src.strategy_pilot import Examples, cases, words


def prefix(rows, case, width):
    j, i, _, _ = case
    return [(x["speaker"], x["content"]) for x in rows[j]["dialog"][max(0, i-width):i]]


def docs(rows, group, width, old=False):
    for case in group:
        h = prefix(rows, case, width)
        yield " ".join(words(h[:-4] if old else h))


def vote(labels):
    return Counter(labels).most_common(1)[0][0]


def scores(cm):
    import numpy as np
    tp = np.diagonal(cm, axis1=-2, axis2=-1)
    den = cm.sum(-1) + cm.sum(-2)
    return (2 * tp / np.maximum(den, 1)).mean(-1)


def main():
    import numpy as np
    from scipy.sparse import hstack
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits

    rows = list(read_split("D001"))
    if len(rows) != 1300:
        raise ValueError("D001 changed")
    random.Random(42).shuffle(rows)
    tr, dv = rows[:1040], rows[1040:1170]
    a, raw = list(cases(tr)), list(cases(dv))
    seen = {words(x) for _, _, x, _ in a}
    b = [r for r in raw if words(r[2]) not in seen]
    if (len(a), len(raw), len(b)) != (11714, 1482, 1445):
        raise ValueError("split mismatch")
    old = np.array([history([m["speaker"] for m in dv[j]["dialog"][:i]])[0] == "older"
                    for j, i, _, _ in b])
    if old.sum() != 1243:
        raise ValueError("subgroup mismatch")
    y = np.array([r[3]-1 for r in b])
    ids = np.array([r[0] for r in b])
    train_y = [r[3]-1 for r in a]

    def vectors(width, older=False):
        vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None,
                              min_df=2, sublinear_tf=True)
        return (vec.fit_transform(docs(tr, a, width, older)),
                vec.transform(docs(dv, b, width, older)))

    def classify(matrices):
        with threadpool_limits(limits=1):
            clf = LogisticRegression(class_weight="balanced", max_iter=500)
            clf.fit(matrices[0], train_y)
            if max(clf.n_iter_) >= 500:
                raise RuntimeError("check convergence")
            return clf.predict_proba(matrices[1])

    four = vectors(4)
    c = classify(four)
    split = [hstack(parts, format="csr") for parts in zip(four, vectors(8, True))]
    predictions = {"C4": c.argmax(1), "C8": classify(vectors(8)).argmax(1),
                   "C4+4": classify(split).argmax(1)}
    for width in (4, 8):
        bank = Examples([(prefix(tr, r, width), r[3]) for r in a])
        votes = [[label-1 for _, label in bank.groups(prefix(dv, r, width))["E5"]] for r in b]
        predictions[f"R{width}"] = np.array([vote(seq) for seq in votes])
        if width == 4:
            freq = np.array([np.bincount(v, minlength=8) for v in votes])/5
            predictions["F4"] = (c + freq).argmax(1)
    draws = np.random.default_rng(23).integers(0, len(dv), size=(2000, len(dv)))
    boots, point = {}, {}
    for name, pred in predictions.items():
        mats = np.zeros((len(dv), 8, 8), dtype=int)
        np.add.at(mats, (ids, y, pred), 1)
        cm = mats.sum(0)
        sub = np.zeros((8, 8), dtype=int)
        np.add.at(sub, (y[old], pred[old]), 1)
        point[name] = scores(cm)
        boots[name] = scores(mats[draws].sum(1))
        print(name, "Acc F1 oldF1", np.round([(pred == y).mean(), point[name], scores(sub)], 5),
              "recall", np.round(cm.diagonal()/cm.sum(1), 3))
        if name == "R4" and (round(point[name], 5) != .19662 or round((pred == y).mean(), 5) != .22837):
            raise ValueError("S001 reference mismatch")
    for name in ("C8", "C4+4", "R4", "F4", "R8"):
        ref = "R4" if name == "R8" else "C4"
        print(name, ref, "F1 pp", round(100*(point[name]-point[ref]), 3),
              np.round(100*np.quantile(boots[name]-boots[ref], [.025, .975]), 3))


if __name__ == "__main__":
    main()
